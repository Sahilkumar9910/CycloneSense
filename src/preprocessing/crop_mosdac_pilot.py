"""Step 3 CLI: Batch storm-centred cropping for validated MOSDAC pilot HDF5 observations."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.mosdac_metadata import (
    collect_structure,
    extract_verified_metadata,
    identify_spectral_channels,
)
from src.data.mosdac_reader import open_mosdac_hdf5
from src.data.validate_mosdac import DEFAULT_BEST_TRACK, DEFAULT_PILOT_MANIFEST
from src.data.validate_mosdac_batch import DEFAULT_BATCH_JSON
from src.preprocessing.geolocation import inspect_and_build_geolocation
from src.preprocessing.satellite_calibration import inspect_calibration_status
from src.preprocessing.storm_cropping import (
    extract_storm_crop_arrays,
    find_nearest_imd_observation,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("crop_mosdac_pilot")

DEFAULT_OUT_DIR = Path("data/processed/mosdac_pilot")
DEFAULT_RAW_DIR = Path("data/raw/mosdac")
REQUIRED_CHANNELS = ["TIR1_BT", "TIR2_BT", "WV_BT"]


def run_pilot_batch_cropping(
    batch_summary_json: Path = DEFAULT_BATCH_JSON,
    raw_dir: Path = DEFAULT_RAW_DIR,
    best_track_csv: Path = DEFAULT_BEST_TRACK,
    out_dir: Path = DEFAULT_OUT_DIR,
    window_deg: float = 20.0,
) -> pd.DataFrame:
    """Extract 20x20 deg storm-centred NPZ crops and metadata for all validated pilot files."""
    if not batch_summary_json.exists():
        raise FileNotFoundError(
            f"Batch validation summary not found: {batch_summary_json}. Run validate_mosdac_batch first."
        )

    with open(batch_summary_json, "r", encoding="utf-8") as f:
        batch_summary = json.load(f)

    bt_df = pd.read_csv(best_track_csv)
    crops_dir = out_dir / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)

    metadata_rows: list[dict[str, Any]] = []

    for file_res in batch_summary.get("per_file_results", []):
        fname = file_res["file_info"]["filename"]
        val_status = file_res["overall_status"]
        m_match = file_res.get("manifest_match", {})
        crop_ready = file_res.get("crop_readiness", {}).get("crop_feasible", False)

        if val_status not in {"PASS", "WARNING"}:
            logger.warning("Skipping %s: validation status is %s", fname, val_status)
            continue
        if m_match.get("match_status") != "MATCHED" or not m_match.get("matched_target"):
            logger.warning("Skipping %s: manifest match status is %s", fname, m_match.get("match_status"))
            continue
        if not crop_ready:
            logger.warning("Skipping %s: crop_feasible is False", fname)
            continue

        h5_path = raw_dir / fname
        if not h5_path.exists():
            h5_path = Path(file_res["file_info"]["path"])

        matched_target = m_match["matched_target"]
        cyclone_id = matched_target["cyclone_id"]
        tol_mins = int(matched_target.get("tolerance_minutes", 30))

        with open_mosdac_hdf5(h5_path) as h5_file:
            meta = extract_verified_metadata(h5_file, h5_path)
            vm = meta["verified_metadata"]
            structure = collect_structure(h5_file)
            channels = identify_spectral_channels(structure["datasets"])
            ch_names = [c["dataset_name"] for c in channels]

            raw_alias = {"TIR1_BT": "IMG_TIR1", "TIR2_BT": "IMG_TIR2", "WV_BT": "IMG_WV"}
            direct_ok = all(c in ch_names for c in REQUIRED_CHANNELS)
            lut_ok = all(raw_alias[c] in ch_names for c in REQUIRED_CHANNELS)
            if not direct_ok and not lut_ok:
                logger.error("Skipping %s: missing required TIR1/TIR2/WV channels (found %s)", fname, ch_names)
                continue

            check_names = REQUIRED_CHANNELS if direct_ok else [raw_alias[c] for c in REQUIRED_CHANNELS]
            cal_status = inspect_calibration_status(h5_file, check_names)
            for req_ch, ds_ch in zip(REQUIRED_CHANNELS, check_names):
                info = cal_status["channels"][ds_ch]
                if not info["already_calibrated_brightness_temperature_k"] and not info.get("calibratable_via_lut_k"):
                    raise ValueError(f"Channel {ds_ch} (for {req_ch}) in {fname} is not verified Kelvin BT or LUT-calibratable.")

            geo = inspect_and_build_geolocation(h5_file)
            grid = geo.get("grid")
            if grid is None:
                raise ValueError(f"No valid geolocation grid in {fname}")

            actual_sat_ts = f"{vm['observation_date_utc']} {vm['observation_time_utc']}"
            imd_match = find_nearest_imd_observation(
                best_track_csv=best_track_csv,
                cyclone_id=cyclone_id,
                target_timestamp_utc=actual_sat_ts,
                tolerance_minutes=tol_mins,
            )

            # Verify basin and authoritative cyclone name directly from best_track
            bt_c = bt_df[bt_df["cyclone_id"] == cyclone_id]
            basin = str(bt_c["basin"].iloc[0]) if not bt_c.empty else "UNKNOWN"
            verified_name = str(imd_match["name"])

            extracted = extract_storm_crop_arrays(
                h5_file=h5_file,
                grid=grid,
                imd_match=imd_match,
                channel_names=REQUIRED_CHANNELS,
                window_deg=window_deg,
            )
            readiness = extracted["readiness"]
            arrays = extracted["arrays"]

            sat_tag = str(vm["satellite_name"]).replace("-", "")
            ts_tag = actual_sat_ts.replace("-", "").replace(":", "").replace(" ", "_")
            npz_name = f"{cyclone_id}_{ts_tag}_{sat_tag}_20x20.npz"
            npz_path = crops_dir / npz_name
            np.savez_compressed(npz_path, **arrays)

            ps = readiness["pixel_slices"]
            req_bb = readiness["requested_bbox_deg"]
            act_bb = readiness["actual_crop_bbox_deg"]
            valid_px = int(np.count_nonzero(arrays["valid_mask"]))
            total_px = int(arrays["valid_mask"].size)

            metadata_rows.append(
                {
                    "cyclone_id": cyclone_id,
                    "cyclone_name": verified_name,
                    "basin": basin,
                    "satellite": vm["satellite_name"],
                    "sensor": vm["sensor_name"],
                    "actual_satellite_timestamp_utc": f"{actual_sat_ts} UTC",
                    "target_imd_timestamp_utc": imd_match["imd_timestamp_utc"],
                    "timestamp_difference_minutes": imd_match["time_difference_minutes"],
                    "imd_latitude": imd_match["latitude"],
                    "imd_longitude": imd_match["longitude"],
                    "imd_stage": imd_match["imd_grade"],
                    "imd_wind_kmh": imd_match["wind_kmh"],
                    "imd_pressure_hpa": imd_match["pressure_hpa"],
                    "channel_names": ",".join(REQUIRED_CHANNELS),
                    "units": "K",
                    "requested_lat_min": round(req_bb["lat_min"], 4),
                    "requested_lat_max": round(req_bb["lat_max"], 4),
                    "requested_lon_min": round(req_bb["lon_min"], 4),
                    "requested_lon_max": round(req_bb["lon_max"], 4),
                    "actual_lat_min": act_bb["lat_min"],
                    "actual_lat_max": act_bb["lat_max"],
                    "actual_lon_min": act_bb["lon_min"],
                    "actual_lon_max": act_bb["lon_max"],
                    "pixel_y_start": ps["y_start"],
                    "pixel_y_stop": ps["y_stop"],
                    "pixel_x_start": ps["x_start"],
                    "pixel_x_stop": ps["x_stop"],
                    "crop_height_px": ps["height_px"],
                    "crop_width_px": ps["width_px"],
                    "valid_pixels": valid_px,
                    "total_pixels": total_px,
                    "valid_pct": round((valid_px / total_px) * 100.0, 4) if total_px else 0.0,
                    "tir1_min_k": readiness["channel_crop_checks"]["TIR1_BT"]["min_valid"],
                    "tir1_max_k": readiness["channel_crop_checks"]["TIR1_BT"]["max_valid"],
                    "tir2_min_k": readiness["channel_crop_checks"]["TIR2_BT"]["min_valid"],
                    "tir2_max_k": readiness["channel_crop_checks"]["TIR2_BT"]["max_valid"],
                    "wv_min_k": readiness["channel_crop_checks"]["WV_BT"]["min_valid"],
                    "wv_max_k": readiness["channel_crop_checks"]["WV_BT"]["max_valid"],
                    "original_hdf5_filename": fname,
                    "validation_status": val_status,
                    "crop_npz_path": str(npz_path.as_posix()),
                }
            )
            logger.info(
                "Saved %s (%dx%d px, %.2f%% valid)",
                npz_path,
                ps["height_px"],
                ps["width_px"],
                (valid_px / total_px) * 100.0,
            )

    meta_df = pd.DataFrame(metadata_rows).sort_values(
        ["cyclone_id", "actual_satellite_timestamp_utc"]
    ).reset_index(drop=True)

    out_dir.mkdir(parents=True, exist_ok=True)
    meta_csv = out_dir / "pilot_crops_metadata.csv"
    meta_json = out_dir / "pilot_crops_metadata.json"
    meta_df.to_csv(meta_csv, index=False)
    meta_df.to_json(meta_json, orient="records", indent=2)
    logger.info("Saved pilot crop metadata (%d rows) to %s", len(meta_df), meta_csv)
    return meta_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch crop validated MOSDAC pilot observations.")
    parser.add_argument("--batch-json", type=Path, default=DEFAULT_BATCH_JSON)
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--best-track", type=Path, default=DEFAULT_BEST_TRACK)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--window-deg", type=float, default=20.0)
    args = parser.parse_args()

    df = run_pilot_batch_cropping(
        batch_summary_json=args.batch_json,
        raw_dir=args.raw_dir,
        best_track_csv=args.best_track,
        out_dir=args.out_dir,
        window_deg=args.window_deg,
    )
    print(f"Extracted {len(df)} storm-centred crops to {args.out_dir}")


if __name__ == "__main__":
    main()
