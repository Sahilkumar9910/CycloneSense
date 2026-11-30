"""Tests for Phase 3B.1 controlled download queue and validator raw-dir isolation."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.data.validate_mosdac_batch import DEFAULT_RAW_DIR, run_batch_validation

QUEUE_CSV = Path("reports/mosdac/phase3b1_download_queue.csv")
PHASE3B1_MANIFEST_CSV = Path("data/interim/mosdac_phase3b1_manifest.csv")
FULL_MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")


class TestPhase3B1DownloadQueue(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.queue_df = pd.read_csv(QUEUE_CSV)
        cls.p3b_manifest_df = pd.read_csv(PHASE3B1_MANIFEST_CSV)
        cls.full_manifest_df = pd.read_csv(FULL_MANIFEST_CSV)

    def test_queue_size_policy_c_and_exclusions(self) -> None:
        self.assertEqual(len(self.queue_df), 12)
        self.assertEqual(self.queue_df["catalog_filename"].nunique(), 12)

        insat3d = self.queue_df[self.queue_df["candidate_satellite"] == "INSAT-3D"]
        insat3dr = self.queue_df[self.queue_df["candidate_satellite"] == "INSAT-3DR"]
        self.assertEqual(len(insat3d), 4)
        self.assertEqual(len(insat3dr), 8)
        self.assertTrue((insat3d["signed_offset_minutes"] == 0.0).all())

        # Each of the 4 INSAT-3DR targets must preserve both -15.0 and +15.0 granules
        for rec_id, grp in insat3dr.groupby("imd_source_record_id"):
            self.assertEqual(len(grp), 2, msg=f"INSAT-3DR target {rec_id} missing pair")
            self.assertEqual(set(grp["signed_offset_minutes"]), {-15.0, 15.0})
            self.assertEqual(set(grp["granule_role"]), {"earlier_minus15", "later_plus15"})

        # Strict exclusions: no MICHAUNG, no existing 8 pilot files
        self.assertFalse((self.queue_df["cyclone_id"] == "2023_09").any())
        pilot_filenames = set(
            self.full_manifest_df.loc[
                self.full_manifest_df["satellite_filename"].notna(), "satellite_filename"
            ].astype(str)
        )
        self.assertTrue(set(self.queue_df["catalog_filename"]).isdisjoint(pilot_filenames))
        self.assertTrue(set(self.queue_df["expected_b346_filename"]).isdisjoint(pilot_filenames))

    def test_catalog_fields_and_manifest_alignment(self) -> None:
        required_cols = {
            "queue_id",
            "imd_source_record_id",
            "cyclone_id",
            "catalog_filename",
            "catalog_timestamp_utc",
            "signed_offset_minutes",
            "product_identifier",
            "mosdac_metaid",
            "uops_url",
        }
        self.assertTrue(required_cols.issubset(set(self.queue_df.columns)))
        self.assertFalse(self.queue_df[list(required_cols)].isna().any().any())
        self.assertEqual(len(self.p3b_manifest_df), 12)
        # Reconcile actual local files against download_log.csv (queue CSV stays pre-download snapshot if viewed)
        raw_dir = Path("data/raw/mosdac/phase3b_pilot")
        actual_h5 = list(raw_dir.glob("*.h5")) if raw_dir.exists() else []
        log_path = Path("reports/mosdac/phase3b1_download_log.csv")
        if log_path.exists():
            log_df = pd.read_csv(log_path)
            self.assertEqual(int(log_df["local_file_exists"].sum()), len(actual_h5))

    def test_validate_mosdac_batch_supports_separate_raw_dir_without_altering_default(self) -> None:
        self.assertEqual(DEFAULT_RAW_DIR, Path("data/raw/mosdac"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            empty_raw = tmp_path / "empty_phase3b_pilot"
            empty_raw.mkdir(parents=True, exist_ok=True)
            summary = run_batch_validation(
                raw_dir=empty_raw,
                manifest_csv=PHASE3B1_MANIFEST_CSV,
                out_json=tmp_path / "summary.json",
                out_md=tmp_path / "report.md",
                inventory_csv=tmp_path / "inv.csv",
            )
            self.assertEqual(summary["discovered_hdf5_count"], 0)
            self.assertEqual(summary["pilot_total_targets"], 8)
            self.assertEqual(summary["pilot_validated_targets"], 0)
            self.assertEqual(summary["pilot_missing_targets"], 8)
            self.assertFalse(summary["pilot_complete"])

    def test_phase3b1_bundle_and_kelvin_crops_reconciled_with_disk(self) -> None:
        import json
        import zipfile

        import numpy as np

        stats_path = Path("reports/mosdac/phase3b1_acquisition_statistics.json")
        zip_path = Path("reports/mosdac/cycloneai_phase3b1_review_bundle.zip")
        raw_dir = Path("data/raw/mosdac/phase3b_pilot")
        crops_meta = Path("data/processed/mosdac_phase3b_pilot/pilot_crops_metadata.csv")
        if not stats_path.exists() or not zip_path.exists():
            self.skipTest("Phase 3B.1 status bundle not generated yet.")

        actual_h5_count = len(list(raw_dir.glob("*.h5"))) if raw_dir.exists() else 0
        stats = json.loads(stats_path.read_text(encoding="utf-8"))
        self.assertEqual(stats["queued_granules_total"], 12)
        self.assertEqual(stats["downloaded_files"], actual_h5_count)
        self.assertFalse(stats["michaung_included"])
        self.assertFalse(stats["remaining_815_targets_downloaded"])

        if actual_h5_count == 12:
            self.assertEqual(stats["validated_files"], 12)
            self.assertEqual(stats["cropped_files"], 12)
            meta_df = pd.read_csv(crops_meta)
            self.assertEqual(len(meta_df), 12)
            for p_str in meta_df["crop_npz_path"]:
                npz = np.load(p_str)
                for ch in ("TIR1_BT", "TIR2_BT", "WV_BT"):
                    arr = npz[ch][npz["valid_mask"]]
                    self.assertGreater(arr.size, 0)
                    # Kelvin BT physical bounds (never raw 10-bit 0..1023 digital counts)
                    self.assertGreaterEqual(float(arr.min()), 160.0)
                    self.assertLessEqual(float(arr.max()), 340.0)

        with zipfile.ZipFile(zip_path, "r") as zf:
            names = set(zf.namelist())
        expected = {
            "reports/mosdac/phase3b1_download_queue.csv",
            "reports/mosdac/phase3b1_download_log.csv",
            "reports/mosdac/phase3b1_validation_report.md",
            "reports/mosdac/phase3b1_temporal_comparison.md",
            "reports/mosdac/phase3b1_crop_quality_report.md",
            "reports/mosdac/phase3b1_acquisition_statistics.json",
        }
        self.assertTrue(expected.issubset(names))

    def test_phase3b1_calibration_no_double_cal_geolocation_and_temporal_separation(self) -> None:
        import json

        import h5py
        import numpy as np

        from src.preprocessing.geolocation import inspect_and_build_geolocation

        crops_meta = Path("data/processed/mosdac_phase3b_pilot/pilot_crops_metadata.csv")
        viz_index = Path("reports/mosdac/phase3b1_visualizations/pilot_visualizations_index.json")
        if not crops_meta.exists() or not viz_index.exists():
            self.skipTest("Phase 3B.1 crops or QC plots not generated yet.")

        meta_df = pd.read_csv(crops_meta)
        viz_crops = [
            v
            for v in json.loads(viz_index.read_text(encoding="utf-8"))
            if v.get("type") == "combined_3ch_20x20_crop_mercator"
        ]

        # 2. Temporal separation: all 4 INSAT-3DR cyclones retain 2 distinct crops/files (-15m and +15m)
        insat3dr_meta = meta_df[meta_df["satellite"] == "INSAT-3DR"]
        self.assertEqual(len(insat3dr_meta), 8)
        for cid, grp in insat3dr_meta.groupby("cyclone_id"):
            self.assertEqual(len(grp), 2, msg=f"INSAT-3DR {cid} did not retain both candidates")
            self.assertEqual(grp["crop_npz_path"].nunique(), 2)
            self.assertEqual(grp["actual_satellite_timestamp_utc"].nunique(), 2)

        # 1. Exact LUT calibration (no double calibration) & 3. Geolocation / QC marker alignment
        max_lut_err = 0.0
        max_proj_err_km = 0.0
        for _, row in meta_df.iterrows():
            h5p = Path("data/raw/mosdac/phase3b_pilot") / str(row["original_hdf5_filename"])
            npz = np.load(str(row["crop_npz_path"]))
            y0, y1 = int(row["pixel_y_start"]), int(row["pixel_y_stop"])
            x0, x1 = int(row["pixel_x_start"]), int(row["pixel_x_stop"])
            with h5py.File(h5p, "r") as f:
                for ch_bt, ch_raw in (("TIR1_BT", "IMG_TIR1"), ("TIR2_BT", "IMG_TIR2"), ("WV_BT", "IMG_WV")):
                    raw_slice = f[ch_raw][0, y0:y1, x0:x1]
                    lut = f[f"{ch_raw}_TEMP"][:]
                    expected = np.where(raw_slice == 1023, np.nan, lut[np.where(raw_slice == 1023, 0, raw_slice)])
                    diff = float(np.nanmax(np.abs(npz[ch_bt] - expected)))
                    max_lut_err = max(max_lut_err, diff)

                geo = inspect_and_build_geolocation(f)
                grid = geo["grid"]
                self.assertLess(float(geo["max_corner_discrepancy_deg"]), 0.01)
                cx_m, cy_m = grid.latlon_to_xy(float(row["imd_latitude"]), float(row["imd_longitude"]))
                cx_km, cy_km = float(cx_m) * 1e-3, float(cy_m) * 1e-3

            lat_v, lon_v = npz["lat_1d"], npz["lon_1d"]
            self.assertLessEqual(float(lat_v.min()), float(row["imd_latitude"]))
            self.assertLessEqual(float(row["imd_latitude"]), float(lat_v.max()))
            self.assertLessEqual(float(lon_v.min()), float(row["imd_longitude"]))
            self.assertLessEqual(float(row["imd_longitude"]), float(lon_v.max()))

            obs_ts = str(row["actual_satellite_timestamp_utc"])
            v_hits = [v for v in viz_crops if v["cyclone_id"] == row["cyclone_id"] and v["timestamp_utc"] == obs_ts]
            self.assertEqual(len(v_hits), 1)
            max_proj_err_km = max(
                max_proj_err_km,
                abs(float(v_hits[0]["center_projected_km"][0]) - cx_km),
                abs(float(v_hits[0]["center_projected_km"][1]) - cy_km),
            )

        self.assertEqual(max_lut_err, 0.0)
        self.assertLess(max_proj_err_km, 0.002)


if __name__ == "__main__":
    unittest.main()
