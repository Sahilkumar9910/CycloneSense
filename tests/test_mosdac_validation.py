"""Comprehensive unit tests for MOSDAC inspection, validation, geolocation, and batch cropping."""

from __future__ import annotations

import datetime as dt
import json
import math
import tempfile
import unittest
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

from src.data.inspect_mosdac import inspect_mosdac_file
from src.data.mosdac_reader import open_mosdac_hdf5
from src.data.validate_mosdac import (
    INVENTORY_COLUMNS,
    extract_scan_timing,
    identify_cyclone_from_manifest,
    load_unique_manifest_targets,
    upsert_inventory_rows,
    validate_mosdac_file,
)
from src.data.validate_mosdac_batch import run_batch_validation
from src.preprocessing.crop_mosdac_pilot import run_pilot_batch_cropping
from src.preprocessing.geolocation import inspect_and_build_geolocation
from src.preprocessing.storm_cropping import (
    evaluate_storm_crop_readiness,
    extract_storm_crop_arrays,
    find_nearest_imd_observation,
)

PILOT_MANIFEST = Path("data/interim/mosdac_pilot_manifest.csv")
BEST_TRACK = Path("data/processed/best_track.csv")
RAW_3D_SAMPLE = Path("data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5")
RAW_3DR_SAMPLE = Path("data/raw/mosdac/3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5")


def _forward_wgs84_mercator(
    lat_deg: np.ndarray, lon_deg: np.ndarray, lon0_deg: float = 75.0
) -> tuple[np.ndarray, np.ndarray]:
    """Forward ellipsoidal Mercator (WGS84) for synthetic test grid construction."""
    a = 6378137.0
    b = 6356752.3142
    e = math.sqrt(1.0 - (b / a) ** 2)
    x = a * np.deg2rad(lon_deg - lon0_deg)
    phi = np.deg2rad(lat_deg)
    e_sin = e * np.sin(phi)
    y = a * np.log(
        np.tan(np.pi / 4.0 + phi / 2.0) * ((1.0 - e_sin) / (1.0 + e_sin)) ** (e / 2.0)
    )
    return x, y


def _create_synthetic_mosdac_h5(
    path: Path,
    acq_date_str: str,
    acq_time_str: str,
    start_str: str,
    end_str: str,
    obs_dt_utc: dt.datetime,
    satellite_name: str = "INSAT-3D",
    channels_to_write: tuple[str, ...] = ("TIR1_BT", "TIR2_BT", "WV_BT"),
) -> None:
    """Create a tiny CF-1.6 Mercator HDF5 file strictly inside a temp directory for unit tests."""
    lat_1d = np.linspace(50.0, -50.0, 51)
    lon_1d = np.linspace(20.0, 130.0, 56)
    _, y_m = _forward_wgs84_mercator(lat_1d, np.full_like(lat_1d, 75.0))
    x_m, _ = _forward_wgs84_mercator(np.full_like(lon_1d, 0.0), lon_1d)

    origin = dt.datetime(2000, 1, 1, 0, 0, 0, tzinfo=dt.timezone.utc)
    mins_since_2000 = (obs_dt_utc - origin).total_seconds() / 60.0

    with h5py.File(path, "w") as f:
        f.attrs["Satellite_Name"] = satellite_name.encode("ascii")
        f.attrs["Sensor_Name"] = b"IMAGER"
        f.attrs["Sensor_Id"] = b"IMG"
        f.attrs["Processing_Level"] = b"L1C"
        f.attrs["Product_Type"] = b"SECTOR"
        f.attrs["Acquisition_Date"] = acq_date_str.encode("ascii")
        f.attrs["Acquisition_Time_in_GMT"] = acq_time_str.encode("ascii")
        f.attrs["Acquisition_Start_Time"] = start_str.encode("ascii")
        f.attrs["Acquisition_End_Time"] = end_str.encode("ascii")
        f.attrs["Radiometric_Calibration_Type"] = b"LAB CALIBRATED"
        f.attrs["Ellipsoid"] = b"WGS84"
        f.attrs["Datum"] = b"WGS84"

        proj = f.create_dataset("Projection_Information", data=np.array([1], dtype=np.int32))
        proj.attrs["grid_mapping_name"] = b"mercator"
        proj.attrs["longitude_of_projection_origin"] = np.array([75.0])
        proj.attrs["standard_parallel"] = np.array([0.0])
        proj.attrs["semi_major_axis"] = np.array([6378137.0])
        proj.attrs["semi_minor_axis"] = np.array([6356752.3142])
        proj.attrs["false_easting"] = np.array([0.0])
        proj.attrs["false_northing"] = np.array([0.0])
        proj.attrs["upper_left_lat_lon(degrees)"] = np.array([50.0, 20.0])
        proj.attrs["upper_right_lat_lon(degrees)"] = np.array([50.0, 130.0])
        proj.attrs["lower_left_lat_lon(degrees)"] = np.array([-50.0, 20.0])
        proj.attrs["lower_right_lat_lon(degrees)"] = np.array([-50.0, 130.0])

        f.create_dataset("X", data=x_m)
        f.create_dataset("Y", data=y_m)
        t_ds = f.create_dataset("time", data=np.array([mins_since_2000], dtype=np.float64))
        t_ds.attrs["units"] = b"minutes since 2000-01-01 00:00:00"

        shape = (1, len(y_m), len(x_m))
        channel_specs = {
            "TIR1_BT": (10.83, 275.0),
            "TIR2_BT": (11.96, 273.0),
            "WV_BT": (6.88, 240.0),
        }
        for name in channels_to_write:
            wl, base_k = channel_specs[name]
            ds = f.create_dataset(
                name,
                data=np.full(shape, base_k, dtype=np.float32),
                chunks=(1, 25, 28),
                compression="gzip",
            )
            ds.attrs["_FillValue"] = np.float32(-999.0)
            ds.attrs["units"] = "K"
            ds.attrs["long_name"] = f"{name} Brightness Temperature"
            ds.attrs["central_wavelength"] = wl
            ds.attrs["wavelength_unit"] = b"micron"


class TestMosdacValidationAndPilot(unittest.TestCase):
    def test_eight_file_manifest_targets_and_matching(self) -> None:
        targets = load_unique_manifest_targets(PILOT_MANIFEST)
        self.assertEqual(len(targets), 8)
        self.assertEqual(set(targets["cyclone_id"].unique()), {"2023_03", "2025_02"})

        expected_pairs = [
            ("2023-06-06 00:00:00", "2023_03", 0.0),
            ("2023-06-11 00:00:00", "2023_03", 0.0),
            ("2023-06-12 03:00:00", "2023_03", 0.0),
            ("2023-06-19 00:00:00", "2023_03", 0.0),
            ("2025-05-29 00:15:00", "2025_02", 15.0),
            ("2025-05-29 03:15:00", "2025_02", 15.0),
            ("2025-05-29 18:15:00", "2025_02", 15.0),
            ("2025-05-30 06:15:00", "2025_02", 15.0),
        ]
        for sat_ts, expected_cid, expected_diff in expected_pairs:
            res = identify_cyclone_from_manifest(sat_ts, PILOT_MANIFEST)
            self.assertEqual(res["match_status"], "MATCHED")
            self.assertEqual(res["matched_target"]["cyclone_id"], expected_cid)
            self.assertEqual(res["matched_target"]["time_difference_minutes"], expected_diff)

    def test_timestamp_tolerance_boundaries_and_ambiguity(self) -> None:
        # Exactly 30 min passes; 31 min fails
        m_ok = identify_cyclone_from_manifest("2025-05-29 03:30:00", PILOT_MANIFEST)
        self.assertEqual(m_ok["match_status"], "MATCHED")
        m_out = identify_cyclone_from_manifest("2025-05-29 03:31:00", PILOT_MANIFEST)
        self.assertEqual(m_out["match_status"], "UNMATCHED")
        self.assertIsNone(m_out["matched_target"])

        with tempfile.TemporaryDirectory() as tmp:
            ambig_manifest = Path(tmp) / "ambig_manifest.csv"
            pd.DataFrame(
                [
                    {
                        "cyclone_id": "2023_03",
                        "name": "BIPARJOY",
                        "imd_timestamp": "2023-06-06 00:00:00",
                        "latitude": 11.3,
                        "longitude": 66.0,
                        "stage": "D",
                        "time_offset_minutes": 30,
                    },
                    {
                        "cyclone_id": "2023_99",
                        "name": "TEST_STORM",
                        "imd_timestamp": "2023-06-06 00:20:00",
                        "latitude": 12.0,
                        "longitude": 85.0,
                        "stage": "DD",
                        "time_offset_minutes": 30,
                    },
                ]
            ).to_csv(ambig_manifest, index=False)
            res = identify_cyclone_from_manifest("2023-06-06 00:10:00", ambig_manifest)
            self.assertEqual(res["match_status"], "AMBIGUOUS")
            self.assertIsNone(res["matched_target"])

    def test_insat3d_and_insat3dr_real_hdf5_inspection_and_geolocation(self) -> None:
        self.assertTrue(RAW_3D_SAMPLE.exists(), f"Missing real INSAT-3D sample: {RAW_3D_SAMPLE}")
        self.assertTrue(RAW_3DR_SAMPLE.exists(), f"Missing real INSAT-3DR sample: {RAW_3DR_SAMPLE}")

        rep_3d = inspect_mosdac_file(RAW_3D_SAMPLE)
        self.assertEqual(rep_3d["verified_metadata"]["satellite_name"], "INSAT-3D")
        self.assertEqual(
            [c["dataset_name"] for c in rep_3d["spectral_channels"]["channels"]],
            ["TIR1_BT", "TIR2_BT", "WV_BT"],
        )
        self.assertEqual(rep_3d["geolocation"]["max_corner_discrepancy_deg"], 0.0)

        rep_3dr = inspect_mosdac_file(RAW_3DR_SAMPLE)
        self.assertEqual(rep_3dr["verified_metadata"]["satellite_name"], "INSAT-3DR")
        self.assertEqual(rep_3dr["verified_metadata"]["observation_time_utc"], "00:15:00")
        self.assertEqual(
            [c["dataset_name"] for c in rep_3dr["spectral_channels"]["channels"]],
            ["TIR1_BT", "TIR2_BT", "WV_BT"],
        )
        self.assertEqual(rep_3dr["geolocation"]["max_corner_discrepancy_deg"], 0.0)

    def test_geolocation_conversion_and_storm_crop_boundaries_and_completeness(self) -> None:
        with open_mosdac_hdf5(RAW_3DR_SAMPLE) as h5_file:
            geo = inspect_and_build_geolocation(h5_file)
            grid = geo["grid"]
            self.assertIsNotNone(grid)
            self.assertEqual(grid.shape, (3207, 3062))
            self.assertEqual(geo["lat_range_deg"], [-50.0, 50.0])
            self.assertEqual(geo["lon_range_deg"], [20.0, 130.0])

            imd_match = find_nearest_imd_observation(
                best_track_csv=BEST_TRACK,
                cyclone_id="2025_02",
                target_timestamp_utc="2025-05-29 00:15:00",
                tolerance_minutes=30,
            )
            self.assertEqual(imd_match["name"], "UNKNOWN")
            self.assertEqual(imd_match["time_difference_minutes"], 15.0)

            readiness = evaluate_storm_crop_readiness(
                h5_file=h5_file,
                grid=grid,
                imd_match=imd_match,
                channel_names=["TIR1_BT", "TIR2_BT", "WV_BT"],
                window_deg=20.0,
            )
            self.assertTrue(readiness["crop_feasible"])
            act = readiness["actual_crop_bbox_deg"]
            self.assertGreaterEqual(act["lat_min"], imd_match["latitude"] - 10.0)
            self.assertLessEqual(act["lat_max"], imd_match["latitude"] + 10.0)
            self.assertGreaterEqual(act["lon_min"], imd_match["longitude"] - 10.0)
            self.assertLessEqual(act["lon_max"], imd_match["longitude"] + 10.0)
            for ch in ("TIR1_BT", "TIR2_BT", "WV_BT"):
                self.assertEqual(readiness["channel_crop_checks"][ch]["valid_pct"], 100.0)

            extracted = extract_storm_crop_arrays(
                h5_file=h5_file,
                grid=grid,
                imd_match=imd_match,
                channel_names=["TIR1_BT", "TIR2_BT", "WV_BT"],
                window_deg=20.0,
            )
            self.assertTrue(bool(np.all(extracted["arrays"]["valid_mask"])))
            self.assertEqual(extracted["arrays"]["TIR1_BT"].dtype, np.float32)

    def test_missing_channels_and_corrupt_file_fail(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            missing_ch_h5 = tmp_path / "3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B3.h5"
            _create_synthetic_mosdac_h5(
                missing_ch_h5,
                "06JUN2023",
                "0000",
                "06-JUN-2023T00:00:07",
                "06-JUN-2023T00:26:58",
                dt.datetime(2023, 6, 6, 0, 0, tzinfo=dt.timezone.utc),
                channels_to_write=("TIR1_BT",),  # missing TIR2_BT & WV_BT
            )
            res_missing_ch = validate_mosdac_file(missing_ch_h5, BEST_TRACK, PILOT_MANIFEST)
            self.assertEqual(res_missing_ch["overall_status"], "FAIL")
            ch_chk = next(
                c for c in res_missing_ch["checks"] if "channel_availability" in c["check"]
            )
            self.assertEqual(ch_chk["status"], "FAIL")

            corrupt = tmp_path / "corrupt.h5"
            corrupt.write_bytes(b"BAD_HDF5_BYTES")
            res_corrupt = validate_mosdac_file(corrupt, BEST_TRACK, PILOT_MANIFEST)
            self.assertEqual(res_corrupt["overall_status"], "FAIL")

            missing_file = tmp_path / "does_not_exist.h5"
            res_absent = validate_mosdac_file(missing_file, BEST_TRACK, PILOT_MANIFEST)
            self.assertEqual(res_absent["overall_status"], "FAIL")

    def test_inventory_preservation_and_duplicate_filename_update(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            inv_csv = Path(tmp) / "mosdac_file_inventory.csv"
            row_a = {col: "" for col in INVENTORY_COLUMNS}
            row_a.update({"Filename": "file_a.h5", "Validation_status": "WARNING", "Notes": "init"})
            row_b = {col: "" for col in INVENTORY_COLUMNS}
            row_b.update({"Filename": "file_b.h5", "Validation_status": "PASS", "Notes": "keep"})

            upsert_inventory_rows([row_a], inv_csv)
            upsert_inventory_rows([row_b], inv_csv)
            row_a_upd = dict(row_a)
            row_a_upd.update({"Validation_status": "PASS", "Notes": "updated"})
            upsert_inventory_rows([row_a_upd], inv_csv)

            df = pd.read_csv(inv_csv)
            self.assertEqual(len(df), 2)
            self.assertEqual(list(df["Filename"]), ["file_a.h5", "file_b.h5"])
            self.assertEqual(df.loc[df["Filename"] == "file_a.h5", "Notes"].iloc[0], "updated")

    def test_scan_duration_documentation(self) -> None:
        timing = extract_scan_timing(
            {
                "observation_date_utc": "2025-05-29",
                "observation_time_utc": "00:15:00",
                "acquisition_start_time": "29-MAY-2025T00:15:35",
                "acquisition_end_time": "29-MAY-2025T00:42:29",
            }
        )
        self.assertEqual(timing["nominal_observation_utc"], "2025-05-29 00:15:00 UTC")
        self.assertEqual(timing["scan_duration_minutes"], 26.9)

    def test_batch_validation_and_cropping_reproducibility(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_dir = tmp_path / "raw_mosdac"
            raw_dir.mkdir()

            _create_synthetic_mosdac_h5(
                raw_dir / "3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5",
                "06JUN2023",
                "0000",
                "06-JUN-2023T00:00:07",
                "06-JUN-2023T00:26:58",
                dt.datetime(2023, 6, 6, 0, 0, tzinfo=dt.timezone.utc),
                satellite_name="INSAT-3D",
            )
            _create_synthetic_mosdac_h5(
                raw_dir / "3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5",
                "29MAY2025",
                "0315",
                "29-MAY-2025T03:15:35",
                "29-MAY-2025T03:42:28",
                dt.datetime(2025, 5, 29, 3, 15, tzinfo=dt.timezone.utc),
                satellite_name="INSAT-3DR",
            )

            batch_json = tmp_path / "batch_summary.json"
            batch_md = tmp_path / "batch_report.md"
            inv_csv = tmp_path / "inventory.csv"

            summary = run_batch_validation(
                raw_dir=raw_dir,
                manifest_csv=PILOT_MANIFEST,
                best_track_csv=BEST_TRACK,
                out_json=batch_json,
                out_md=batch_md,
                inventory_csv=inv_csv,
            )
            self.assertEqual(summary["pilot_validated_targets"], 2)
            self.assertEqual(summary["pilot_missing_targets"], 6)

            out_dir1 = tmp_path / "crops1"
            out_dir2 = tmp_path / "crops2"
            df1 = run_pilot_batch_cropping(batch_json, raw_dir, BEST_TRACK, out_dir1)
            df2 = run_pilot_batch_cropping(batch_json, raw_dir, BEST_TRACK, out_dir2)

            self.assertEqual(len(df1), 2)
            self.assertEqual(list(df1["cyclone_id"]), ["2023_03", "2025_02"])
            self.assertEqual(list(df1["valid_pct"]), [100.0, 100.0])

            # Verify identical array values on repeated extraction runs
            for p1, p2 in zip(df1["crop_npz_path"], df2["crop_npz_path"]):
                with np.load(p1) as a1, np.load(p2) as a2:
                    for key in ("TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask"):
                        np.testing.assert_array_equal(a1[key], a2[key])

    def test_geographic_to_projected_transform_and_marker_alignment(self) -> None:
        with open_mosdac_hdf5(RAW_3D_SAMPLE) as h5_file:
            grid = inspect_and_build_geolocation(h5_file)["grid"]
            self.assertIsNotNone(grid)

            # Round-trip lat/lon -> Mercator XY -> lat/lon
            test_lats = np.array([-40.0, 0.0, 11.3, 17.9, 26.3, 45.0])
            test_lons = np.array([25.0, 66.0, 67.4, 75.0, 88.3, 125.0])
            xm, ym = grid.latlon_to_xy(test_lats, test_lons)
            back_lat, back_lon = grid.xy_to_latlon(xm, ym)
            np.testing.assert_allclose(back_lat, test_lats, atol=1e-9)
            np.testing.assert_allclose(back_lon, test_lons, atol=1e-9)

            # Projected marker alignment against native pixel grid for BIPARJOY (11.3N, 66.0E)
            cx_m, cy_m = grid.latlon_to_xy(11.3, 66.0)
            col_idx = int(np.argmin(np.abs(grid.x_meters - float(cx_m))))
            row_idx = int(np.argmin(np.abs(grid.y_meters - float(cy_m))))
            self.assertLessEqual(abs(grid.x_meters[col_idx] - float(cx_m)), abs(grid.x_step_meters) / 2.0)
            self.assertLessEqual(abs(grid.y_meters[row_idx] - float(cy_m)), abs(grid.y_step_meters) / 2.0)

            # Native-grid plotting extent consistency
            y_sl, x_sl = grid.bbox_to_slices(1.3, 21.3, 56.0, 76.0)
            ext = grid.xy_extent_for_slices(y_slice=y_sl, x_slice=x_sl, unit_scale=1.0)
            self.assertLess(ext[0], float(grid.x_meters[x_sl].min()))
            self.assertGreater(ext[1], float(grid.x_meters[x_sl].max()))
            self.assertLess(ext[2], float(grid.y_meters[y_sl].min()))
            self.assertGreater(ext[3], float(grid.y_meters[y_sl].max()))
            self.assertGreater(float(cx_m), ext[0])
            self.assertLess(float(cx_m), ext[1])
            self.assertGreater(float(cy_m), ext[2])
            self.assertLess(float(cy_m), ext[3])

    def test_imd_matching_safeguards_and_pilot_regression(self) -> None:
        # 1. Existing pilot matching regression for all 8 observations
        pilot_cases = [
            ("2023_03", "2023-06-06 00:00:00", 0.0),
            ("2023_03", "2023-06-11 00:00:00", 0.0),
            ("2023_03", "2023-06-12 03:00:00", 0.0),
            ("2023_03", "2023-06-19 00:00:00", 0.0),
            ("2025_02", "2025-05-29 00:15:00", 15.0),
            ("2025_02", "2025-05-29 03:15:00", 15.0),
            ("2025_02", "2025-05-29 18:15:00", 15.0),
            ("2025_02", "2025-05-30 06:15:00", 15.0),
        ]
        for cid, ts, exp_diff in pilot_cases:
            res = find_nearest_imd_observation(BEST_TRACK, cid, ts, tolerance_minutes=30)
            self.assertEqual(res["match_status"], "MATCHED")
            self.assertTrue(res["within_tolerance"])
            self.assertEqual(res["time_difference_minutes"], exp_diff)

        # 2. Missing target timestamp & unknown cyclone & outside tolerance
        self.assertEqual(
            find_nearest_imd_observation(BEST_TRACK, "2023_03", None)["match_status"],
            "MISSING_TIMESTAMP",
        )
        self.assertEqual(
            find_nearest_imd_observation(BEST_TRACK, "9999_99", "2023-06-06 00:00:00")["match_status"],
            "NO_CYCLONE_RECORD",
        )
        out_res = find_nearest_imd_observation(BEST_TRACK, "2023_03", "2023-06-01 00:00:00", tolerance_minutes=30)
        self.assertEqual(out_res["match_status"], "OUTSIDE_TOLERANCE")
        self.assertFalse(out_res["within_tolerance"])

        # 3. Invalid coords, conflicting duplicate timestamps, identical duplicates, and tied ambiguity
        with tempfile.TemporaryDirectory() as tmp:
            bt_tmp = Path(tmp) / "bt.csv"
            pd.DataFrame(
                [
                    {
                        "cyclone_id": "C_BAD_COORD",
                        "name": "BAD",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 95.0,
                        "longitude": 65.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    {
                        "cyclone_id": "C_CONFLICT_DUP",
                        "name": "DUP1",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 12.0,
                        "longitude": 85.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    {
                        "cyclone_id": "C_CONFLICT_DUP",
                        "name": "DUP1",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 13.5,
                        "longitude": 86.0,
                        "imd_grade": "DD",
                        "wind_kmh": 55.0,
                        "pressure_hpa": 998.0,
                    },
                    {
                        "cyclone_id": "C_EXACT_DUP",
                        "name": "DUP2",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 14.0,
                        "longitude": 86.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_EXACT_DUP",
                        "name": "DUP2",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 14.0,
                        "longitude": 86.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_TIE",
                        "name": "TIE",
                        "timestamp_utc": "2024-01-01 00:00:00",
                        "latitude": 10.0,
                        "longitude": 85.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    {
                        "cyclone_id": "C_TIE",
                        "name": "TIE",
                        "timestamp_utc": "2024-01-01 00:30:00",
                        "latitude": 10.5,
                        "longitude": 85.2,
                        "imd_grade": "DD",
                        "wind_kmh": 55.0,
                        "pressure_hpa": 998.0,
                    },
                ]
            ).to_csv(bt_tmp, index=False)

            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_BAD_COORD", "2024-01-01 00:00:00")["match_status"],
                "INVALID_COORDINATES",
            )
            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_CONFLICT_DUP", "2024-01-01 00:00:00")["match_status"],
                "AMBIGUOUS",
            )
            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_EXACT_DUP", "2024-01-01 00:00:00")["match_status"],
                "MATCHED",
            )
            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_TIE", "2024-01-01 00:15:00", tolerance_minutes=30)["match_status"],
                "AMBIGUOUS",
            )

    def test_imd_duplicate_comparison_wind_pressure_name_and_missing_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bt_tmp = Path(tmp) / "bt_dups.csv"
            pd.DataFrame(
                [
                    # 1. Identical duplicates with both pressure_hpa missing (NaN == NaN -> no conflict)
                    {
                        "cyclone_id": "C_DUP_NAN",
                        "name": "STORM_A",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": np.nan,
                    },
                    {
                        "cyclone_id": "C_DUP_NAN",
                        "name": "STORM_A",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": np.nan,
                    },
                    # 2. Different wind_kmh -> AMBIGUOUS
                    {
                        "cyclone_id": "C_DIFF_WIND",
                        "name": "STORM_B",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_DIFF_WIND",
                        "name": "STORM_B",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 75.0,
                        "pressure_hpa": 996.0,
                    },
                    # 3. Different pressure_hpa -> AMBIGUOUS
                    {
                        "cyclone_id": "C_DIFF_PRES",
                        "name": "STORM_C",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_DIFF_PRES",
                        "name": "STORM_C",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 992.0,
                    },
                    # 4. Different cyclone name -> AMBIGUOUS
                    {
                        "cyclone_id": "C_DIFF_NAME",
                        "name": "STORM_X",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_DIFF_NAME",
                        "name": "STORM_Y",
                        "timestamp_utc": "2024-05-01 00:00:00",
                        "latitude": 15.0,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                ]
            ).to_csv(bt_tmp, index=False)

            res_nan = find_nearest_imd_observation(bt_tmp, "C_DUP_NAN", "2024-05-01 00:00:00")
            self.assertEqual(res_nan["match_status"], "MATCHED")
            self.assertIsNone(res_nan["pressure_hpa"])

            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_DIFF_WIND", "2024-05-01 00:00:00")["match_status"],
                "AMBIGUOUS",
            )
            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_DIFF_PRES", "2024-05-01 00:00:00")["match_status"],
                "AMBIGUOUS",
            )
            self.assertEqual(
                find_nearest_imd_observation(bt_tmp, "C_DIFF_NAME", "2024-05-01 00:00:00")["match_status"],
                "AMBIGUOUS",
            )

    def test_ambiguous_malformed_numeric_values_json_serializable(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bt_tmp = Path(tmp) / "bt_malformed.csv"
            pd.DataFrame(
                [
                    # 1. Conflicting duplicate records with invalid latitude
                    {
                        "cyclone_id": "C_MAL_LAT",
                        "name": "MAL_LAT",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": "invalid",
                        "longitude": 85.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    {
                        "cyclone_id": "C_MAL_LAT",
                        "name": "MAL_LAT",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 85.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    # 2. Conflicting duplicate records with invalid longitude
                    {
                        "cyclone_id": "C_MAL_LON",
                        "name": "MAL_LON",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": "invalid",
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    {
                        "cyclone_id": "C_MAL_LON",
                        "name": "MAL_LON",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 86.0,
                        "imd_grade": "D",
                        "wind_kmh": 45.0,
                        "pressure_hpa": 1000.0,
                    },
                    # 3. Conflicting duplicate records with non-numeric wind_kmh
                    {
                        "cyclone_id": "C_MAL_WIND",
                        "name": "MAL_WIND",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": "invalid",
                        "pressure_hpa": 996.0,
                    },
                    {
                        "cyclone_id": "C_MAL_WIND",
                        "name": "MAL_WIND",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                    # 4. Conflicting duplicate records with non-numeric pressure_hpa
                    {
                        "cyclone_id": "C_MAL_PRES",
                        "name": "MAL_PRES",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": "invalid",
                    },
                    {
                        "cyclone_id": "C_MAL_PRES",
                        "name": "MAL_PRES",
                        "timestamp_utc": "2024-06-01 00:00:00",
                        "latitude": 12.5,
                        "longitude": 85.0,
                        "imd_grade": "CS",
                        "wind_kmh": 65.0,
                        "pressure_hpa": 996.0,
                    },
                ]
            ).to_csv(bt_tmp, index=False)

            checks = [
                ("C_MAL_LAT", "latitude"),
                ("C_MAL_LON", "longitude"),
                ("C_MAL_WIND", "wind_kmh"),
                ("C_MAL_PRES", "pressure_hpa"),
            ]
            for cid, field_name in checks:
                res = find_nearest_imd_observation(bt_tmp, cid, "2024-06-01 00:00:00")
                self.assertEqual(res["match_status"], "AMBIGUOUS")
                self.assertEqual(len(res["candidate_matches"]), 2)
                self.assertIsNone(res["candidate_matches"][0][field_name])
                self.assertIsNotNone(res["candidate_matches"][1][field_name])
                # Must serialize strictly without NaN/Inf or TypeError
                serialized = json.dumps(res["candidate_matches"], allow_nan=False)
                self.assertIsInstance(serialized, str)


if __name__ == "__main__":
    unittest.main()
