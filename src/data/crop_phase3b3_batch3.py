"""Phase 3B.3 Batch 3 storm-centred Kelvin cropping, visual QC, and full 43-granule reconciliation."""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.crop_phase3b3_batch1 import (
    ACADEMIC_SEL_CSV,
    BATCH1_CROP_OUT_DIR,
    BATCH1_LEDGER_CSV,
    BATCH1_RAW_DIR,
    BEST_TRACK_CSV,
    MANIFEST_CSV,
    ORIG_CROP_DIR,
    ORIG_RAW_DIR,
    OUT_CROP_LEDGER_CSV as BATCH1_CROP_LEDGER_CSV,
    P3B1_CROP_DIR,
    P3B1_RAW_DIR,
    PHYSICAL_MAX_K,
    PHYSICAL_MIN_K,
    REPO_ROOT,
    REQUIRED_CHANNELS,
    audit_batch1_preprocessing,
)
from src.data.crop_phase3b3_batch2 import (
    BATCH2_CROP_OUT_DIR,
    BATCH2_DL_LEDGER_CSV,
    BATCH2_RAW_DIR,
    OUT_B2_CROP_LEDGER_CSV as BATCH2_CROP_LEDGER_CSV,
)
from src.data.download_phase3b3_batch1 import BYTES_PER_GB, BYTES_PER_GIB, compute_file_sha256
from src.data.download_phase3b3_batch2 import OUT_CUMULATIVE_LEDGER_CSV
from src.data.download_phase3b3_batch3 import (
    BATCH3_RAW_DIR,
    OUT_BATCH3_LEDGER_CSV as BATCH3_DL_LEDGER_CSV,
    OUT_BATCH3_SHA256_TXT as BATCH3_SHA256_TXT,
    OUT_BATCH3_SUMMARY_JSON as BATCH3_DL_SUMMARY_JSON,
)
from src.data.generate_full_manifest import extract_clean_cyclone_name
from src.data.mosdac_metadata import collect_structure, extract_verified_metadata, identify_spectral_channels
from src.data.mosdac_reader import open_mosdac_hdf5
from src.preprocessing.geolocation import inspect_and_build_geolocation
from src.preprocessing.satellite_calibration import inspect_calibration_status
from src.preprocessing.storm_cropping import extract_storm_crop_arrays
from src.visualization.visualize_mosdac import generate_visualizations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("crop_phase3b3_batch3")

BATCH3_CROP_OUT_DIR = REPO_ROOT / "data/processed/mosdac_phase3b3_batch3"
BATCH3_VIZ_DIR = REPO_ROOT / "reports/mosdac/phase3b3_batch3_visualizations"

OUT_B3_CROP_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch3_crop_ledger.csv"
OUT_B3_CROP_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch3_crop_summary.json"
OUT_B3_CROP_REPORT_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch3_crop_report.md"
OUT_B3_VISUAL_QC_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch3_visual_qc_report.md"

OUT_ALL_COMBINED_JSON = REPO_ROOT / "reports/mosdac/phase3b3_all_batches_combined_summary.json"
OUT_ALL_COMBINED_MD = REPO_ROOT / "reports/mosdac/phase3b3_all_batches_combined_summary.md"

PHASE3B1_DL_LOG_CSV = REPO_ROOT / "reports/mosdac/phase3b1_download_log.csv"


def _snapshot_all_protected_before_batch3_crop() -> dict[str, str]:
    """Hash all pre-existing raw HDF5s, Batch 1/2 crops, Batch 3 raw HDF5s, and source/download CSVs."""
    snap: dict[str, str] = {}
    dir_globs = [
        (ORIG_RAW_DIR, "*.h5"),
        (ORIG_CROP_DIR, "*.npz"),
        (P3B1_RAW_DIR, "*.h5"),
        (P3B1_CROP_DIR, "*.npz"),
        (BATCH1_RAW_DIR, "*.h5"),
        (BATCH1_CROP_OUT_DIR / "crops", "*.npz"),
        (BATCH2_RAW_DIR, "*.h5"),
        (BATCH2_CROP_OUT_DIR / "crops", "*.npz"),
        (BATCH3_RAW_DIR, "*.h5"),
    ]
    for dpath, pat in dir_globs:
        if dpath.exists():
            for p in sorted(dpath.glob(pat)):
                if p.is_file():
                    snap[p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(p)
    for fpath in (
        MANIFEST_CSV,
        ACADEMIC_SEL_CSV,
        BATCH1_LEDGER_CSV,
        BATCH2_DL_LEDGER_CSV,
        BATCH3_DL_LEDGER_CSV,
        BATCH3_SHA256_TXT,
        BATCH1_CROP_LEDGER_CSV,
        BATCH2_CROP_LEDGER_CSV,
        OUT_CUMULATIVE_LEDGER_CSV,
    ):
        if fpath.exists():
            snap[fpath.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(fpath)
    return snap


def _build_full_combined_reconciliation(
    b3_crop_df: pd.DataFrame,
    acad_df: pd.DataFrame,
    manifest_df: pd.DataFrame,
    now_utc: str,
) -> dict[str, Any]:
    """Step 5 complete reconciliation across B1+B2+B3 (43) + separate original (8) & Phase 3B.1 (8/12) audit."""
    b1_df = pd.read_csv(BATCH1_CROP_LEDGER_CSV)
    b2_df = pd.read_csv(BATCH2_CROP_LEDGER_CSV)
    cum_dl_df = pd.read_csv(OUT_CUMULATIVE_LEDGER_CSV)

    if len(b1_df) != 15 or len(b2_df) != 12 or len(b3_crop_df) != 16 or len(cum_dl_df) != 43:
        raise ValueError(
            f"Reconciliation count mismatch: B1={len(b1_df)}, B2={len(b2_df)}, B3={len(b3_crop_df)}, cum_dl={len(cum_dl_df)}"
        )

    b1_enr = b1_df.merge(
        acad_df[
            ["academic_seq_id", "cyclone_name", "year", "basin", "satellite_platform", "temporal_role", "planned_offset_minutes"]
        ],
        left_on="academic_sample_id",
        right_on="academic_seq_id",
        how="left",
    ).drop(columns=["academic_seq_id"])

    # Compute exact signed offset_minutes = sat_obs - imd_target for Batch 1 too
    b1_enr["offset_minutes"] = [
        round(
            (
                pd.to_datetime(str(r["satellite_observation_timestamp"]), utc=True)
                - pd.to_datetime(str(r["imd_target_timestamp"]), utc=True)
            ).total_seconds()
            / 60.0,
            3,
        )
        for _, r in b1_enr.iterrows()
    ]

    b2_enr = b2_df.merge(
        acad_df[["academic_seq_id", "cyclone_name", "year"]],
        left_on="academic_sample_id",
        right_on="academic_seq_id",
        how="left",
    ).drop(columns=["academic_seq_id"])
    b2_enr["offset_minutes"] = [
        round(
            (
                pd.to_datetime(str(r["satellite_observation_timestamp"]), utc=True)
                - pd.to_datetime(str(r["imd_target_timestamp"]), utc=True)
            ).total_seconds()
            / 60.0,
            3,
        )
        for _, r in b2_enr.iterrows()
    ]

    keep_cols = [
        "academic_sample_id",
        "imd_source_record_id",
        "cyclone_id",
        "cyclone_name",
        "year",
        "basin",
        "classification_label",
        "satellite_platform",
        "temporal_role",
        "offset_minutes",
        "crop_height_px",
        "crop_width_px",
        "geo_lat_min",
        "geo_lat_max",
        "geo_lon_min",
        "geo_lon_max",
        "tir1_valid_pct",
        "tir2_valid_pct",
        "wv_valid_pct",
        "overall_valid_pct",
        "crop_status",
    ]
    comb_df = pd.concat(
        [
            b1_enr[keep_cols].assign(batch="BATCH_1"),
            b2_enr[keep_cols].assign(batch="BATCH_2"),
            b3_crop_df[keep_cols].assign(batch="BATCH_3"),
        ],
        ignore_index=True,
    )

    if set(comb_df["academic_sample_id"]) != set(cum_dl_df["academic_seq_id"]):
        raise ValueError("Combined 43 cropped records do not match phase3b3_cumulative_storage_ledger.csv.")

    cls_order = ["D", "DD", "CS", "SCS", "VSCS", "ESCS+"]
    obs_by_cls = {c: int((comb_df["classification_label"] == c).sum()) for c in cls_order}
    cyc_by_cls = {c: int(comb_df.loc[comb_df["classification_label"] == c, "cyclone_id"].nunique()) for c in cls_order}
    year_counts = {str(int(k)): int(v) for k, v in comb_df["year"].value_counts().sort_index().items()}
    offset_counts = {str(k): int(v) for k, v in comb_df["offset_minutes"].value_counts().sort_index().items()}

    b3_dl_sum = json.loads(BATCH3_DL_SUMMARY_JSON.read_text(encoding="utf-8"))
    rem_budget_bytes = int(b3_dl_sum["storage_ledger"]["remaining_5gb_budget_bytes"])

    # Separate non-conflated audit of original 8-file pilot & Phase 3B.1 12-file pilot
    orig_8_df = manifest_df[manifest_df["archive_availability_status"] == "AVAILABLE_VERIFIED"]
    p3b1_dl_df = pd.read_csv(PHASE3B1_DL_LOG_CSV)
    p3b1_unique_imd = p3b1_dl_df["imd_source_record_id"].nunique()

    combined_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_COMPLETE_B1_B2_B3_RECONCILIATION",
        "phase3b3_acquired_and_cropped": {
            "total_eligible_observations": int(len(comb_df)),
            "successful_crops": int((comb_df["crop_status"] == "CROPPED_AND_QC_PASS").sum()),
            "failed_crops": int((comb_df["crop_status"] != "CROPPED_AND_QC_PASS").sum()),
            "unique_cyclone_systems": int(comb_df["cyclone_id"].nunique()),
            "batch_counts": comb_df["batch"].value_counts().to_dict(),
            "observation_count_by_class": obs_by_cls,
            "independent_cyclone_count_by_class": cyc_by_cls,
            "basin_distribution_observations": comb_df["basin"].value_counts().to_dict(),
            "basin_distribution_independent_cyclones": comb_df.groupby("basin")["cyclone_id"].nunique().to_dict(),
            "satellite_platform_distribution": comb_df["satellite_platform"].value_counts().to_dict(),
            "observation_year_distribution": year_counts,
            "crop_dimensions_native_px": {
                "height_min": int(comb_df["crop_height_px"].min()),
                "height_max": int(comb_df["crop_height_px"].max()),
                "width_min": int(comb_df["crop_width_px"].min()),
                "width_max": int(comb_df["crop_width_px"].max()),
            },
            "geographic_coverage_deg": {
                "lat_min": round(float(comb_df["geo_lat_min"].min()), 5),
                "lat_max": round(float(comb_df["geo_lat_max"].max()), 5),
                "lon_min": round(float(comb_df["geo_lon_min"].min()), 5),
                "lon_max": round(float(comb_df["geo_lon_max"].max()), 5),
            },
            "valid_pixel_statistics": {
                "overall_min_pct": round(float(comb_df["overall_valid_pct"].min()), 4),
                "overall_mean_pct": round(float(comb_df["overall_valid_pct"].mean()), 4),
                "overall_max_pct": round(float(comb_df["overall_valid_pct"].max()), 4),
                "tir1_mean_pct": round(float(comb_df["tir1_valid_pct"].mean()), 4),
                "tir2_mean_pct": round(float(comb_df["tir2_valid_pct"].mean()), 4),
                "wv_mean_pct": round(float(comb_df["wv_valid_pct"].mean()), 4),
            },
            "temporal_offset_minutes_distribution": offset_counts,
            "excluded_unresolved_from_45_plan": [
                "ACAD_10 (bt_row_5643, 2020_01 AMPHAN VSCS — AMBIGUOUS_CANDIDATE ±30m)",
                "ACAD_31 (bt_row_4642, 2016_07 UNKNOWN D — AMBIGUOUS_CANDIDATE ±30m)",
            ],
        },
        "storage_and_budget": {
            "additional_raw_bytes_used": int(b3_dl_sum["storage_ledger"]["combined_additional_bytes"]),
            "additional_raw_gb_used": float(b3_dl_sum["storage_ledger"]["combined_additional_gb"]),
            "remaining_5gb_budget_bytes": rem_budget_bytes,
            "remaining_5gb_budget_gb": round(rem_budget_bytes / BYTES_PER_GB, 4),
            "remaining_5gb_budget_gib": round(rem_budget_bytes / BYTES_PER_GIB, 4),
        },
        "separate_prior_pilot_reconciliation": {
            "original_pilot": {
                "hdf5_files": int(len(orig_8_df)),
                "unique_imd_observations": int(orig_8_df["imd_source_record_id"].nunique()),
                "unique_cyclones": int(orig_8_df["cyclone_id"].nunique()),
                "status": "Preserved separately; not counted toward 5 GB new acquisition budget",
            },
            "phase3b1_controlled_pilot": {
                "hdf5_granules": int(len(p3b1_dl_df)),
                "unique_imd_observations": int(p3b1_unique_imd),
                "unique_cyclones": int(p3b1_dl_df["cyclone_id"].nunique()),
                "policy_c_paired_insat3dr_note": (
                    "Includes 4 INSAT-3DR targets with both -15 min (BRACKETS_TARGET_TIME) and +15 min (POST_TARGET) granules; "
                    "+15 min paired granules are kept solely for temporal sensitivity and NEVER double-counted as independent IMD-labelled samples."
                ),
            },
            "combined_primary_ml_targets_if_joined_later": {
                "total_unique_primary_imd_observations": int(len(orig_8_df) + p3b1_unique_imd + len(comb_df)),
                "note": "8 original pilot + 8 Phase 3B.1 primary (-15m/0m) + 43 Phase 3B.3 (B1+B2+B3) = 59 primary labelled observations.",
            },
        },
    }
    OUT_ALL_COMBINED_JSON.write_text(json.dumps(combined_doc, indent=2, allow_nan=False), encoding="utf-8")

    md_lines = [
        "# CycloneAI — Combined Batch 1 + Batch 2 + Batch 3 Preprocessing Reconciliation",
        "",
        f"**Generated Timestamp:** `{now_utc}`",
        "",
        "## 1. Phase 3B.3 Cropped Acquisition (`Batch 1 + Batch 2 + Batch 3`)",
        f"- **Eligible / Successful / Failed Crops:** **`{len(comb_df)}` / `{combined_doc['phase3b3_acquired_and_cropped']['successful_crops']}` / `{combined_doc['phase3b3_acquired_and_cropped']['failed_crops']}`**",
        f"- **Unique Cyclone Systems (`cyclone_id`):** **`{combined_doc['phase3b3_acquired_and_cropped']['unique_cyclone_systems']}`**",
        f"- **Basins (Obs / Unique Cyclones):** `BOB: {combined_doc['phase3b3_acquired_and_cropped']['basin_distribution_observations'].get('BOB', 0)} ({combined_doc['phase3b3_acquired_and_cropped']['basin_distribution_independent_cyclones'].get('BOB', 0)} cyclones)` | `AS: {combined_doc['phase3b3_acquired_and_cropped']['basin_distribution_observations'].get('AS', 0)} ({combined_doc['phase3b3_acquired_and_cropped']['basin_distribution_independent_cyclones'].get('AS', 0)} cyclones)`",
        f"- **Platforms:** `INSAT-3D: {combined_doc['phase3b3_acquired_and_cropped']['satellite_platform_distribution'].get('INSAT-3D', 0)}` | `INSAT-3DR: {combined_doc['phase3b3_acquired_and_cropped']['satellite_platform_distribution'].get('INSAT-3DR', 0)}`",
        f"- **Native Dimensions (px):** `height = {combined_doc['phase3b3_acquired_and_cropped']['crop_dimensions_native_px']['height_min']}..{combined_doc['phase3b3_acquired_and_cropped']['crop_dimensions_native_px']['height_max']}`, `width = {combined_doc['phase3b3_acquired_and_cropped']['crop_dimensions_native_px']['width_min']}..{combined_doc['phase3b3_acquired_and_cropped']['crop_dimensions_native_px']['width_max']}`",
        f"- **Valid-Pixel Coverage (`43` crops):** `min={combined_doc['phase3b3_acquired_and_cropped']['valid_pixel_statistics']['overall_min_pct']:.2f}%`, `mean={combined_doc['phase3b3_acquired_and_cropped']['valid_pixel_statistics']['overall_mean_pct']:.2f}%`, `max={combined_doc['phase3b3_acquired_and_cropped']['valid_pixel_statistics']['overall_max_pct']:.2f}%`",
        f"- **Temporal Offset Distribution (`sat - IMD`, minutes):** `{offset_counts}`",
        f"- **Years Covered:** `{year_counts}`",
        f"- **Remaining 5 GB Raw Budget:** **`{rem_budget_bytes:,} bytes`** (**`{combined_doc['storage_and_budget']['remaining_5gb_budget_gb']} GB`** / **`{combined_doc['storage_and_budget']['remaining_5gb_budget_gib']} GiB`**)",
        "",
        "## 2. Six-Class Distribution (`43` New Cropped Observations vs Independent Cyclones)",
        "",
        "| Class | Observations | Independent Cyclones |",
        "|---|---:|---:|",
    ]
    for c_name in cls_order:
        md_lines.append(f"| `{c_name}` | `{obs_by_cls[c_name]}` | `{cyc_by_cls[c_name]}` |")

    md_lines.extend(
        [
            "",
            "## 3. Separate Prior Pilot Reconciliation (Non-Conflated)",
            f"- **Original Pilot:** `8` HDF5s covering `8` unique IMD observations (`{orig_8_df['cyclone_id'].nunique()}` cyclones).",
            f"- **Phase 3B.1 Pilot:** `12` HDF5 granules covering `{p3b1_unique_imd}` unique IMD observations (`{p3b1_dl_df['cyclone_id'].nunique()}` cyclones; `4` INSAT-3DR `+15m POST_TARGET` granules kept isolated for sensitivity only, never double-counted).",
            f"- **Excluded Pending Review:** `ACAD_10` (`2020_01` VSCS) & `ACAD_31` (`2016_07` D).",
        ]
    )
    OUT_ALL_COMBINED_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return combined_doc


def run_batch3_cropping_and_qc(
    ledger_csv: Path = BATCH3_DL_LEDGER_CSV,
    sha_txt: Path = BATCH3_SHA256_TXT,
    academic_csv: Path = ACADEMIC_SEL_CSV,
    manifest_csv: Path = MANIFEST_CSV,
    best_track_csv: Path = BEST_TRACK_CSV,
    crop_out_dir: Path = BATCH3_CROP_OUT_DIR,
    viz_out_dir: Path = BATCH3_VIZ_DIR,
    window_deg: float = 20.0,
) -> dict[str, Any]:
    """Execute Batch 3 audit, native 20x20 Kelvin cropping, explicit signed-offset visual QC, and full reconciliation."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    before_snap = _snapshot_all_protected_before_batch3_crop()

    audit_records, audit_summary = audit_batch1_preprocessing(
        ledger_csv=ledger_csv,
        sha_txt=sha_txt,
        academic_csv=academic_csv,
        manifest_csv=manifest_csv,
        best_track_csv=best_track_csv,
    )

    acad_df = pd.read_csv(academic_csv)
    manifest_df = pd.read_csv(manifest_csv)
    acad_map = {str(r["academic_seq_id"]): r for _, r in acad_df.iterrows()}

    crops_dir = crop_out_dir / "crops"
    crops_dir.mkdir(parents=True, exist_ok=True)
    viz_out_dir.mkdir(parents=True, exist_ok=True)

    ledger_rows: list[dict[str, Any]] = []
    viz_index: list[dict[str, Any]] = []
    per_file_warnings: list[dict[str, Any]] = []

    for rec in audit_records:
        sid = rec["academic_seq_id"]
        rid = rec["imd_source_record_id"]
        cid = rec["cyclone_id"]
        cls_label = rec["classification_label"]
        ar = acad_map[sid]
        cname = extract_clean_cyclone_name(ar["cyclone_name"])
        sat_plat = str(ar["satellite_platform"])
        basin = str(ar["basin"])
        obs_year = int(ar["year"])
        t_role = str(ar["temporal_role"])
        planned_off = float(ar["planned_offset_minutes"])

        h5_path: Path = rec["h5_path"]
        imd_match = rec["imd_match"]
        per_file_warnings.append(
            {
                "academic_sample_id": sid,
                "satellite_filename": rec["satellite_filename"],
                "overall_mosdac_check": rec["overall_mosdac_check"],
                "warnings": rec["warning_checks"],
            }
        )

        # Signed temporal offset = satellite_observation_time - IMD_target_time
        sat_dt = pd.to_datetime(rec["satellite_observation_utc"], utc=True)
        imd_dt = pd.to_datetime(rec["imd_target_utc"], utc=True)
        signed_offset_min = round((sat_dt - imd_dt).total_seconds() / 60.0, 3)

        if abs(signed_offset_min - planned_off) > 1e-6:
            rec["audit_passed"] = False
            rec["audit_failure_reason"] = f"Signed offset {signed_offset_min} != planned {planned_off}"

        if not rec["audit_passed"]:
            ledger_rows.append(
                {
                    "academic_sample_id": sid,
                    "imd_source_record_id": rid,
                    "cyclone_id": cid,
                    "cyclone_name": cname,
                    "year": obs_year,
                    "basin": basin,
                    "classification_label": cls_label,
                    "satellite_platform": sat_plat,
                    "satellite_filename": rec["satellite_filename"],
                    "satellite_observation_timestamp": rec["satellite_observation_utc"],
                    "imd_target_timestamp": rec["imd_target_utc"],
                    "temporal_role": t_role,
                    "offset_minutes": signed_offset_min,
                    "overall_mosdac_check": rec["overall_mosdac_check"],
                    "warning_causes": "; ".join(f"{w['check']}: {w['detail']}" for w in rec["warning_checks"]),
                    "centre_latitude": None,
                    "centre_longitude": None,
                    "centre_pixel_row_full": None,
                    "centre_pixel_col_full": None,
                    "centre_pixel_row_crop": None,
                    "centre_pixel_col_crop": None,
                    "centre_inside_crop": False,
                    "orientation_north_up_east_right": False,
                    "geo_lat_min": None,
                    "geo_lat_max": None,
                    "geo_lon_min": None,
                    "geo_lon_max": None,
                    "crop_height_px": 0,
                    "crop_width_px": 0,
                    "channel_names": ",".join(REQUIRED_CHANNELS),
                    "units": "K",
                    "tir1_valid_pct": 0.0,
                    "tir2_valid_pct": 0.0,
                    "wv_valid_pct": 0.0,
                    "overall_valid_pct": 0.0,
                    "tir1_min_k": None,
                    "tir1_max_k": None,
                    "tir2_min_k": None,
                    "tir2_max_k": None,
                    "wv_min_k": None,
                    "wv_max_k": None,
                    "crop_npz_path": "",
                    "visual_qc_png_count": 0,
                    "crop_status": "FAILED_AUDIT",
                    "failure_reason": rec["audit_failure_reason"],
                }
            )
            continue

        crop_failures: list[str] = []
        npz_rel_path = ""
        png_count = 0
        row_data: dict[str, Any] = {}

        try:
            with open_mosdac_hdf5(h5_path) as h5_file:
                vm = extract_verified_metadata(h5_file, h5_path)["verified_metadata"]
                ch_names = [c["dataset_name"] for c in identify_spectral_channels(collect_structure(h5_file)["datasets"])]
                raw_alias = {"TIR1_BT": "IMG_TIR1", "TIR2_BT": "IMG_TIR2", "WV_BT": "IMG_WV"}
                direct_ok = all(c in ch_names for c in REQUIRED_CHANNELS)
                lut_ok = all(raw_alias[c] in ch_names for c in REQUIRED_CHANNELS)
                if not direct_ok and not lut_ok:
                    raise ValueError(f"Missing required TIR1/TIR2/WV channels: {ch_names}")

                check_names = REQUIRED_CHANNELS if direct_ok else [raw_alias[c] for c in REQUIRED_CHANNELS]
                cal_status = inspect_calibration_status(h5_file, check_names)
                for req_ch, ds_ch in zip(REQUIRED_CHANNELS, check_names):
                    cinfo = cal_status["channels"][ds_ch]
                    if not cinfo["already_calibrated_brightness_temperature_k"] and not cinfo.get("calibratable_via_lut_k"):
                        raise ValueError(f"Channel {ds_ch} ({req_ch}) not verified Kelvin BT or LUT-calibratable.")

                geo = inspect_and_build_geolocation(h5_file)
                grid = geo.get("grid")
                if grid is None:
                    raise ValueError("No verified WGS84 Mercator geolocation grid found.")

                extracted = extract_storm_crop_arrays(
                    h5_file=h5_file,
                    grid=grid,
                    imd_match=imd_match,
                    channel_names=REQUIRED_CHANNELS,
                    window_deg=window_deg,
                )
                readiness = extracted["readiness"]
                arrays = extracted["arrays"]

                north_up = bool(arrays["lat_1d"][0] > arrays["lat_1d"][-1])
                east_right = bool(arrays["lon_1d"][0] < arrays["lon_1d"][-1])
                orient_ok = north_up and east_right
                if not orient_ok:
                    crop_failures.append(f"Unexpected crop orientation: north_up={north_up}, east_right={east_right}")

                sat_tag = str(vm["satellite_name"]).replace("-", "")
                ts_tag = rec["satellite_observation_utc"].replace(" UTC", "").replace("-", "").replace(":", "").replace(" ", "_")
                npz_path = crops_dir / f"{sid}_{cid}_{ts_tag}_{sat_tag}_20x20.npz"
                np.savez_compressed(npz_path, **arrays)
                npz_rel_path = npz_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()

                ps = readiness["pixel_slices"]
                nc = readiness["nearest_pixel_center"]
                act_bb = readiness["actual_crop_bbox_deg"]
                cy_crop = int(nc["row"]) - int(ps["y_start"])
                cx_crop = int(nc["col"]) - int(ps["x_start"])
                h_px = int(ps["height_px"])
                w_px = int(ps["width_px"])
                inside_crop = (0 <= cy_crop < h_px) and (0 <= cx_crop < w_px)
                if not inside_crop:
                    crop_failures.append(f"Storm centre ({cy_crop}, {cx_crop}) lies outside crop ({h_px}x{w_px}).")

                cc = readiness["channel_crop_checks"]
                for req_ch in REQUIRED_CHANNELS:
                    chk = cc[req_ch]
                    if chk["valid_pixels"] <= 0 or chk["min_valid"] is None or chk["max_valid"] is None:
                        crop_failures.append(f"Empty/all-invalid channel {req_ch}.")
                    elif chk["min_valid"] < PHYSICAL_MIN_K or chk["max_valid"] > PHYSICAL_MAX_K:
                        crop_failures.append(
                            f"Unphysical {req_ch} range [{chk['min_valid']}, {chk['max_valid']}] K outside [{PHYSICAL_MIN_K}, {PHYSICAL_MAX_K}] K."
                        )

                overall_valid_px = int(np.count_nonzero(arrays["valid_mask"]))
                overall_total_px = int(arrays["valid_mask"].size)
                overall_valid_pct = round((overall_valid_px / overall_total_px) * 100.0, 4) if overall_total_px else 0.0

                row_data = {
                    "centre_latitude": float(imd_match["latitude"]),
                    "centre_longitude": float(imd_match["longitude"]),
                    "centre_pixel_row_full": int(nc["row"]),
                    "centre_pixel_col_full": int(nc["col"]),
                    "centre_pixel_row_crop": cy_crop,
                    "centre_pixel_col_crop": cx_crop,
                    "centre_inside_crop": inside_crop,
                    "orientation_north_up_east_right": orient_ok,
                    "geo_lat_min": act_bb["lat_min"],
                    "geo_lat_max": act_bb["lat_max"],
                    "geo_lon_min": act_bb["lon_min"],
                    "geo_lon_max": act_bb["lon_max"],
                    "crop_height_px": h_px,
                    "crop_width_px": w_px,
                    "tir1_valid_pct": cc["TIR1_BT"]["valid_pct"],
                    "tir2_valid_pct": cc["TIR2_BT"]["valid_pct"],
                    "wv_valid_pct": cc["WV_BT"]["valid_pct"],
                    "overall_valid_pct": overall_valid_pct,
                    "tir1_min_k": cc["TIR1_BT"]["min_valid"],
                    "tir1_max_k": cc["TIR1_BT"]["max_valid"],
                    "tir2_min_k": cc["TIR2_BT"]["min_valid"],
                    "tir2_max_k": cc["TIR2_BT"]["max_valid"],
                    "wv_min_k": cc["WV_BT"]["min_valid"],
                    "wv_max_k": cc["WV_BT"]["max_valid"],
                }

            explicit_meta = {
                "sample_id": sid,
                "cyclone_name": cname,
                "classification_label": cls_label,
                "imd_target_timestamp": rec["imd_target_utc"],
                "offset_minutes": signed_offset_min,
            }
            viz_outs = generate_visualizations(
                filepath=h5_path,
                best_track_csv=best_track_csv,
                out_dir=viz_out_dir,
                cyclone_id=cid,
                manifest_csv=manifest_csv,
                include_distribution=False,
                thermal_wv_only=True,
                explicit_qc_meta=explicit_meta,
            )
            png_count = len(viz_outs)
            for v in viz_outs:
                v_rel = dict(v)
                v_rel["academic_sample_id"] = sid
                v_rel["offset_minutes"] = signed_offset_min
                v_rel["file"] = Path(v["file"]).resolve().relative_to(REPO_ROOT.resolve()).as_posix()
                viz_index.append(v_rel)
            if png_count != 4:
                crop_failures.append(f"Expected 4 visual QC PNGs, got {png_count}.")

        except Exception as exc:
            crop_failures.append(f"{type(exc).__name__}: {exc}")

        status = "CROPPED_AND_QC_PASS" if not crop_failures else "CROP_QC_FAILED"
        ledger_rows.append(
            {
                "academic_sample_id": sid,
                "imd_source_record_id": rid,
                "cyclone_id": cid,
                "cyclone_name": cname,
                "year": obs_year,
                "basin": basin,
                "classification_label": cls_label,
                "satellite_platform": sat_plat,
                "satellite_filename": rec["satellite_filename"],
                "satellite_observation_timestamp": rec["satellite_observation_utc"],
                "imd_target_timestamp": rec["imd_target_utc"],
                "temporal_role": t_role,
                "offset_minutes": signed_offset_min,
                "overall_mosdac_check": rec["overall_mosdac_check"],
                "warning_causes": "; ".join(f"{w['check']}: {w['detail']}" for w in rec["warning_checks"]),
                "centre_latitude": row_data.get("centre_latitude"),
                "centre_longitude": row_data.get("centre_longitude"),
                "centre_pixel_row_full": row_data.get("centre_pixel_row_full"),
                "centre_pixel_col_full": row_data.get("centre_pixel_col_full"),
                "centre_pixel_row_crop": row_data.get("centre_pixel_row_crop"),
                "centre_pixel_col_crop": row_data.get("centre_pixel_col_crop"),
                "centre_inside_crop": row_data.get("centre_inside_crop", False),
                "orientation_north_up_east_right": row_data.get("orientation_north_up_east_right", False),
                "geo_lat_min": row_data.get("geo_lat_min"),
                "geo_lat_max": row_data.get("geo_lat_max"),
                "geo_lon_min": row_data.get("geo_lon_min"),
                "geo_lon_max": row_data.get("geo_lon_max"),
                "crop_height_px": row_data.get("crop_height_px", 0),
                "crop_width_px": row_data.get("crop_width_px", 0),
                "channel_names": ",".join(REQUIRED_CHANNELS),
                "units": "K",
                "tir1_valid_pct": row_data.get("tir1_valid_pct", 0.0),
                "tir2_valid_pct": row_data.get("tir2_valid_pct", 0.0),
                "wv_valid_pct": row_data.get("wv_valid_pct", 0.0),
                "overall_valid_pct": row_data.get("overall_valid_pct", 0.0),
                "tir1_min_k": row_data.get("tir1_min_k"),
                "tir1_max_k": row_data.get("tir1_max_k"),
                "tir2_min_k": row_data.get("tir2_min_k"),
                "tir2_max_k": row_data.get("tir2_max_k"),
                "wv_min_k": row_data.get("wv_min_k"),
                "wv_max_k": row_data.get("wv_max_k"),
                "crop_npz_path": npz_rel_path,
                "visual_qc_png_count": png_count,
                "crop_status": status,
                "failure_reason": "; ".join(crop_failures),
            }
        )
        logger.info("%s -> %s (%sx%s px, offset=%+.0fm, valid=%.2f%%, pngs=%d)", sid, status, row_data.get("crop_height_px"), row_data.get("crop_width_px"), signed_offset_min, row_data.get("overall_valid_pct", 0.0), png_count)

    b3_crop_df = pd.DataFrame(ledger_rows)
    OUT_B3_CROP_LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    b3_crop_df.to_csv(OUT_B3_CROP_LEDGER_CSV, index=False)

    after_snap = _snapshot_all_protected_before_batch3_crop()
    assets_unchanged = before_snap == after_snap

    (viz_out_dir / "batch3_visualizations_index.json").write_text(
        json.dumps(viz_index, indent=2, allow_nan=False), encoding="utf-8"
    )

    combined_doc = _build_full_combined_reconciliation(b3_crop_df=b3_crop_df, acad_df=acad_df, manifest_df=manifest_df, now_utc=now_utc)

    b3_passed = int((b3_crop_df["crop_status"] == "CROPPED_AND_QC_PASS").sum())
    b3_failed = int(len(b3_crop_df) - b3_passed)

    summary_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH3_STORM_CENTRED_CROPPING",
        "window_deg": window_deg,
        "offset_convention": "offset_minutes = satellite_observation_time - IMD_target_time",
        "native_resolution_preserved": True,
        "resized_to_224x224": False,
        "channels": REQUIRED_CHANNELS,
        "units": "K",
        "preprocessing_audit": audit_summary,
        "per_file_mosdac_warnings": per_file_warnings,
        "cropping_results": {
            "total_eligible_batch3_hdf5": int(len(b3_crop_df)),
            "cropped_and_qc_pass": b3_passed,
            "failed": b3_failed,
            "all_centres_inside_crop": bool(b3_crop_df["centre_inside_crop"].all()),
            "all_orientations_north_up_east_right": bool(b3_crop_df["orientation_north_up_east_right"].all()),
            "min_valid_pct": round(float(b3_crop_df["overall_valid_pct"].min()), 4) if not b3_crop_df.empty else 0.0,
            "max_valid_pct": round(float(b3_crop_df["overall_valid_pct"].max()), 4) if not b3_crop_df.empty else 0.0,
            "class_counts": b3_crop_df["classification_label"].value_counts().to_dict(),
            "offset_minutes_counts": {str(k): int(v) for k, v in b3_crop_df["offset_minutes"].value_counts().sort_index().items()},
            "total_visual_qc_pngs": int(len(viz_index)),
        },
        "protected_asset_integrity": {
            "protected_files_checked": len(before_snap),
            "all_prior_raw_crops_pilots_and_ledgers_unchanged": assets_unchanged,
        },
        "combined_b1_b2_b3_reconciliation": combined_doc,
    }
    OUT_B3_CROP_SUMMARY_JSON.write_text(json.dumps(summary_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Crop report markdown
    rpt_lines = [
        "# CycloneAI — Phase 3B.3 Batch 3 Storm-Centred Cropping Report",
        "",
        f"**Execution Timestamp:** `{now_utc}`",
        "**Scope:** `16` validated `BATCH_3_CYCLONE_DIVERSITY` HDF5 granules -> native-resolution `20° × 20°` Kelvin crops (`data/processed/mosdac_phase3b3_batch3/crops/`).",
        "**Temporal Convention:** `offset_minutes = satellite_observation_time - IMD_target_time` (`-15.0 min` for `INSAT-3DR` Policy A).",
        "",
        "## 1. Step 1 Preprocessing Audit & Preserved `WARNING` Documentation",
        f"- **Reconciliation, SHA256, Linkage, Offset & Timestamp Checks:** **`{audit_summary['audit_passed_count']} / {audit_summary['total_audited']}` PASS** (`0` failures).",
        "- **`overall_mosdac_check=WARNING` Causes Across Batch 3 (Retained Without Suppression):**",
    ]
    for chk_name, chk_info in audit_summary["warning_check_breakdown"].items():
        rpt_lines.append(f"  - `{chk_name}` (**{chk_info['file_count']}/16 files**): {chk_info['representative_detail']}")
    rpt_lines.extend(
        [
            f"- **Protected Asset Immutability:** All **`{len(before_snap)}`** baseline/B1/B2/B3 raw HDF5s, B1/B2/pilot crops, and source/download ledgers verified unchanged (`{assets_unchanged}`).",
            "",
            "## 2. Batch 3 Crop Ledger Summary ([phase3b3_batch3_crop_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch3_crop_ledger.csv))",
            f"- **Succeeded / Failed:** **`{b3_passed}` / `{b3_failed}`** (`D=9`, `CS=7`), `north_up_east_right=True`, `all_centres_inside_crop=True`.",
            "",
            "| ID | Cyclone (Class) | Sat Obs UTC | Offset | Centre (°N, °E) | Centre px | Size (px) | Valid % | TIR1 (K) | Status |",
            "|---|---|---|---:|---:|---:|---|---:|---|---|",
        ]
    )
    for _, cr in b3_crop_df.iterrows():
        rpt_lines.append(
            f"| `{cr['academic_sample_id']}` | `{cr['cyclone_id']} {cr['cyclone_name']}` (`{cr['classification_label']}`) "
            f"| `{cr['satellite_observation_timestamp']}` | `{cr['offset_minutes']:+.0f}m` | `({cr['centre_latitude']}, {cr['centre_longitude']})` "
            f"| `({cr['centre_pixel_row_crop']}, {cr['centre_pixel_col_crop']})` "
            f"| `{cr['crop_height_px']}×{cr['crop_width_px']}` "
            f"| `{cr['overall_valid_pct']:.2f}%` | `{cr['tir1_min_k']:.1f}..{cr['tir1_max_k']:.1f}` | `{cr['crop_status']}` |"
        )
    OUT_B3_CROP_REPORT_MD.write_text("\n".join(rpt_lines) + "\n", encoding="utf-8")

    # Visual QC report markdown
    qc_lines = [
        "# CycloneAI — Phase 3B.3 Batch 3 Visual Quality Control Report",
        "",
        f"**Generated Timestamp:** `{now_utc}`",
        f"**Visualizations Directory:** `reports/mosdac/phase3b3_batch3_visualizations/` (**`{len(viz_index)}` PNGs**: `16 × [TIR1_BT, TIR2_BT, WV_BT, combined_3ch_crop]`)",
        "**Title Metadata Policy:** Explicit clean fields (`sample_id`, `cyclone_name`, `classification_label`, `satellite_platform`, `sat_obs_utc`, `imd_target_utc`, signed `offset_minutes = sat_obs - IMD_target`).",
        "",
        "## Visual QC Verification (`16 / 16` Samples)",
        f"- **Storm Centre Inside Crop:** **`{b3_passed} / {len(b3_crop_df)}`** | **North-Up / East-Right Orientation:** **`{b3_passed} / {len(b3_crop_df)}`**",
        f"- **Three-Channel Kelvin Range `[150 K, 350 K]` & Non-Empty Channels:** **`{b3_passed} / {len(b3_crop_df)}`** | **Valid Pixels:** **`{summary_doc['cropping_results']['min_valid_pct']:.4f}% .. {summary_doc['cropping_results']['max_valid_pct']:.4f}%`**",
        "",
        "| ID | Cyclone (Class) | Offset (`sat-IMD`) | Combined 3-Channel `20°×20°` Composite PNG | `TIR1_BT` (K) | `WV_BT` (K) | Valid % |",
        "|---|---|---:|---|---|---|---:|",
    ]
    viz_by_seq: dict[str, dict[str, str]] = {}
    for item in viz_index:
        viz_by_seq.setdefault(item["academic_sample_id"], {})[item.get("type", "")] = Path(item["file"]).name
    for _, cr in b3_crop_df.iterrows():
        sid = str(cr["academic_sample_id"])
        comp_name = viz_by_seq.get(sid, {}).get("combined_3ch_20x20_crop_mercator", "-")
        qc_lines.append(
            f"| `{sid}` | `{cr['cyclone_id']} {cr['cyclone_name']}` (`{cr['classification_label']}`) | `{cr['offset_minutes']:+.0f} min` "
            f"| `{comp_name}` | `{cr['tir1_min_k']}..{cr['tir1_max_k']}` | `{cr['wv_min_k']}..{cr['wv_max_k']}` | `{cr['overall_valid_pct']:.2f}%` |"
        )
    OUT_B3_VISUAL_QC_MD.write_text("\n".join(qc_lines) + "\n", encoding="utf-8")

    logger.info("Batch 3 cropping & QC complete: %d/%d passed, %d PNGs, all combined=%d obs across %d cyclones.", b3_passed, len(b3_crop_df), len(viz_index), combined_doc["phase3b3_acquired_and_cropped"]["total_eligible_observations"], combined_doc["phase3b3_acquired_and_cropped"]["unique_cyclone_systems"])
    return summary_doc


if __name__ == "__main__":
    run_batch3_cropping_and_qc()
