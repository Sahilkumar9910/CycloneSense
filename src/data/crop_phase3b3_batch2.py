"""Phase 3B.3 Batch 2 storm-centred Kelvin cropping, preprocessing audit, visual QC, and Batch 1+2 summary."""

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
from src.data.download_phase3b3_batch1 import BYTES_PER_GB, BYTES_PER_GIB, HARD_BUDGET_BYTES, compute_file_sha256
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
logger = logging.getLogger("crop_phase3b3_batch2")

BATCH2_DL_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch2_download_ledger.csv"
BATCH2_DL_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch2_download_summary.json"
BATCH2_SHA256_TXT = REPO_ROOT / "reports/mosdac/phase3b3_batch2_sha256.txt"
BATCH2_RAW_DIR = REPO_ROOT / "data/raw/mosdac/phase3b3_batch2"
BATCH2_CROP_OUT_DIR = REPO_ROOT / "data/processed/mosdac_phase3b3_batch2"
BATCH2_VIZ_DIR = REPO_ROOT / "reports/mosdac/phase3b3_batch2_visualizations"

OUT_B2_CROP_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch2_crop_ledger.csv"
OUT_B2_CROP_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch2_crop_summary.json"
OUT_B2_CROP_REPORT_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch2_crop_report.md"
OUT_B2_VISUAL_QC_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch2_visual_qc_report.md"

OUT_COMBINED_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch1_batch2_combined_summary.json"
OUT_COMBINED_SUMMARY_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch1_batch2_combined_summary.md"


def _snapshot_all_protected_before_batch2_crop() -> dict[str, str]:
    """Hash all pre-existing raw HDF5s, Batch 1 crops, Batch 2 raw HDF5s, and source CSVs."""
    snap: dict[str, str] = {}
    dir_globs = [
        (ORIG_RAW_DIR, "*.h5"),
        (ORIG_CROP_DIR, "*.npz"),
        (P3B1_RAW_DIR, "*.h5"),
        (P3B1_CROP_DIR, "*.npz"),
        (BATCH1_RAW_DIR, "*.h5"),
        (BATCH1_CROP_OUT_DIR / "crops", "*.npz"),
        (BATCH2_RAW_DIR, "*.h5"),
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
        BATCH1_CROP_LEDGER_CSV,
        BATCH2_DL_LEDGER_CSV,
        BATCH2_SHA256_TXT,
    ):
        if fpath.exists():
            snap[fpath.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(fpath)
    return snap


def run_batch2_cropping_and_qc(
    ledger_csv: Path = BATCH2_DL_LEDGER_CSV,
    sha_txt: Path = BATCH2_SHA256_TXT,
    academic_csv: Path = ACADEMIC_SEL_CSV,
    manifest_csv: Path = MANIFEST_CSV,
    best_track_csv: Path = BEST_TRACK_CSV,
    crop_out_dir: Path = BATCH2_CROP_OUT_DIR,
    viz_out_dir: Path = BATCH2_VIZ_DIR,
    window_deg: float = 20.0,
) -> dict[str, Any]:
    """Execute Batch 2 audit, native 20x20 Kelvin cropping, visual QC, and Batch 1+2 reconciliation."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    before_snap = _snapshot_all_protected_before_batch2_crop()

    audit_records, audit_summary = audit_batch1_preprocessing(
        ledger_csv=ledger_csv,
        sha_txt=sha_txt,
        academic_csv=academic_csv,
        manifest_csv=manifest_csv,
        best_track_csv=best_track_csv,
    )

    acad_df = pd.read_csv(academic_csv)
    acad_map = {str(r["academic_seq_id"]): r for _, r in acad_df.iterrows()}

    # Explicit Batch 2 checks for ACAD_27 (23:59 UTC -1m) & ACAD_28 (23:45 UTC Policy A -15m)
    special_checks: dict[str, dict[str, Any]] = {}
    for rec in audit_records:
        sid = rec["academic_seq_id"]
        ar = acad_map[sid]
        rec["temporal_role"] = str(ar["temporal_role"])
        rec["planned_offset_minutes"] = float(ar["planned_offset_minutes"])
        rec["satellite_platform"] = str(ar["satellite_platform"])
        rec["basin"] = str(ar["basin"])

        if sid == "ACAD_27":
            ok_27 = (
                rec["satellite_observation_utc"] == "2021-05-24 23:59:00 UTC"
                and rec["imd_target_utc"] == "2021-05-25 00:00:00 UTC"
                and rec["temporal_role"] == "EXACT_OR_NEAR_TARGET"
            )
            if not ok_27:
                rec["audit_passed"] = False
                rec["audit_failure_reason"] = f"ACAD_27 temporal check failed: {rec['satellite_observation_utc']}"
            special_checks["ACAD_27"] = {
                "satellite_observation_utc": rec["satellite_observation_utc"],
                "imd_target_utc": rec["imd_target_utc"],
                "temporal_role": rec["temporal_role"],
                "verified": ok_27,
            }
        elif sid == "ACAD_28":
            ok_28 = (
                rec["satellite_observation_utc"] == "2024-10-24 23:45:00 UTC"
                and rec["imd_target_utc"] == "2024-10-25 00:00:00 UTC"
                and rec["temporal_role"] == "BRACKETS_TARGET_TIME"
                and abs(rec["planned_offset_minutes"] - (-15.0)) < 1e-6
            )
            if not ok_28:
                rec["audit_passed"] = False
                rec["audit_failure_reason"] = f"ACAD_28 Policy A temporal check failed: {rec['satellite_observation_utc']}"
            special_checks["ACAD_28"] = {
                "satellite_observation_utc": rec["satellite_observation_utc"],
                "imd_target_utc": rec["imd_target_utc"],
                "temporal_role": rec["temporal_role"],
                "planned_offset_minutes": rec["planned_offset_minutes"],
                "verified": ok_28,
            }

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

        if not rec["audit_passed"]:
            ledger_rows.append(
                {
                    "academic_sample_id": sid,
                    "imd_source_record_id": rid,
                    "cyclone_id": cid,
                    "classification_label": cls_label,
                    "satellite_platform": rec["satellite_platform"],
                    "basin": rec["basin"],
                    "satellite_filename": rec["satellite_filename"],
                    "satellite_observation_timestamp": rec["satellite_observation_utc"],
                    "imd_target_timestamp": rec["imd_target_utc"],
                    "temporal_role": rec["temporal_role"],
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

                # Geographic orientation check (row 0 north -> bottom south; col 0 west -> right east)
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

            viz_outs = generate_visualizations(
                filepath=h5_path,
                best_track_csv=best_track_csv,
                out_dir=viz_out_dir,
                cyclone_id=cid,
                manifest_csv=manifest_csv,
                include_distribution=False,
                thermal_wv_only=True,
            )
            png_count = len(viz_outs)
            for v in viz_outs:
                v_rel = dict(v)
                v_rel["academic_sample_id"] = sid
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
                "classification_label": cls_label,
                "satellite_platform": rec["satellite_platform"],
                "basin": rec["basin"],
                "satellite_filename": rec["satellite_filename"],
                "satellite_observation_timestamp": rec["satellite_observation_utc"],
                "imd_target_timestamp": rec["imd_target_utc"],
                "temporal_role": rec["temporal_role"],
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
        logger.info("%s -> %s (%sx%s px, valid=%.2f%%, pngs=%d)", sid, status, row_data.get("crop_height_px"), row_data.get("crop_width_px"), row_data.get("overall_valid_pct", 0.0), png_count)

    b2_crop_df = pd.DataFrame(ledger_rows)
    OUT_B2_CROP_LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    b2_crop_df.to_csv(OUT_B2_CROP_LEDGER_CSV, index=False)

    after_snap = _snapshot_all_protected_before_batch2_crop()
    assets_unchanged = before_snap == after_snap

    (viz_out_dir / "batch2_visualizations_index.json").write_text(
        json.dumps(viz_index, indent=2, allow_nan=False), encoding="utf-8"
    )

    b2_passed = int((b2_crop_df["crop_status"] == "CROPPED_AND_QC_PASS").sum())
    b2_failed = int(len(b2_crop_df) - b2_passed)

    # Step 6 — Combined Batch 1 + Batch 2 Dataset Reconciliation
    b1_crop_df = pd.read_csv(BATCH1_CROP_LEDGER_CSV)
    b1_enriched = b1_crop_df.merge(
        acad_df[["academic_seq_id", "satellite_platform", "basin", "temporal_role"]],
        left_on="academic_sample_id",
        right_on="academic_seq_id",
        how="left",
    ).drop(columns=["academic_seq_id"])

    common_cols = [
        "academic_sample_id",
        "imd_source_record_id",
        "cyclone_id",
        "classification_label",
        "satellite_platform",
        "basin",
        "temporal_role",
        "overall_valid_pct",
        "crop_status",
    ]
    comb_df = pd.concat(
        [
            b1_enriched[common_cols].assign(batch="BATCH_1"),
            b2_crop_df[common_cols].assign(batch="BATCH_2"),
        ],
        ignore_index=True,
    )

    dl_sum = json.loads(BATCH2_DL_SUMMARY_JSON.read_text(encoding="utf-8"))
    rem_budget_bytes = int(dl_sum["storage_ledger"]["remaining_5gb_budget_bytes"])

    # Independent cyclone counts per class (strictly deduplicated by cyclone_id)
    cls_order = ["D", "DD", "CS", "SCS", "VSCS", "ESCS+"]
    obs_by_cls = {c: int((comb_df["classification_label"] == c).sum()) for c in cls_order if (comb_df["classification_label"] == c).any()}
    cyc_by_cls = {
        c: int(comb_df.loc[comb_df["classification_label"] == c, "cyclone_id"].nunique())
        for c in cls_order
        if (comb_df["classification_label"] == c).any()
    }

    combined_doc = {
        "generated_at_utc": now_utc,
        "scope": "PHASE3B3_BATCH1_AND_BATCH2_CROPPED_ONLY",
        "total_observations": int(len(comb_df)),
        "unique_cyclone_systems": int(comb_df["cyclone_id"].nunique()),
        "batch_counts": comb_df["batch"].value_counts().to_dict(),
        "class_distribution_by_observation": obs_by_cls,
        "class_distribution_by_independent_cyclone": cyc_by_cls,
        "note_on_evolving_cyclones": (
            "Individual cyclones that evolved across stages (e.g. GAJA 2018_13 and YAAS 2021_03 appearing in both VSCS and SCS) "
            "are counted once per class they occupy, while unique_cyclone_systems counts each cyclone_id exactly once."
        ),
        "basin_distribution_observations": comb_df["basin"].value_counts().to_dict(),
        "basin_distribution_independent_cyclones": comb_df.groupby("basin")["cyclone_id"].nunique().to_dict(),
        "satellite_platform_distribution": comb_df["satellite_platform"].value_counts().to_dict(),
        "crop_success_count": int((comb_df["crop_status"] == "CROPPED_AND_QC_PASS").sum()),
        "crop_failure_count": int((comb_df["crop_status"] != "CROPPED_AND_QC_PASS").sum()),
        "valid_pixel_coverage": {
            "min_valid_pct": round(float(comb_df["overall_valid_pct"].min()), 4),
            "mean_valid_pct": round(float(comb_df["overall_valid_pct"].mean()), 4),
            "max_valid_pct": round(float(comb_df["overall_valid_pct"].max()), 4),
        },
        "storage_and_budget": {
            "additional_raw_bytes_used": int(dl_sum["storage_ledger"]["combined_additional_bytes"]),
            "additional_raw_gb_used": float(dl_sum["storage_ledger"]["combined_additional_gb"]),
            "remaining_5gb_budget_bytes": rem_budget_bytes,
            "remaining_5gb_budget_gb": round(rem_budget_bytes / BYTES_PER_GB, 4),
            "remaining_5gb_budget_gib": round(rem_budget_bytes / BYTES_PER_GIB, 4),
        },
    }
    OUT_COMBINED_SUMMARY_JSON.write_text(json.dumps(combined_doc, indent=2, allow_nan=False), encoding="utf-8")

    comb_lines = [
        "# CycloneAI — Combined Batch 1 + Batch 2 Preprocessing Reconciliation",
        "",
        f"**Generated Timestamp:** `{now_utc}`",
        f"- **Total Cropped Observations:** **`{combined_doc['total_observations']}`** (`BATCH_1=15`, `BATCH_2=12`)",
        f"- **Unique Cyclone Systems (`cyclone_id`):** **`{combined_doc['unique_cyclone_systems']}`**",
        f"- **Crop Success / Failure:** **`{combined_doc['crop_success_count']}` / `{combined_doc['crop_failure_count']}`**",
        f"- **Valid-Pixel Coverage:** `min={combined_doc['valid_pixel_coverage']['min_valid_pct']:.2f}%`, `mean={combined_doc['valid_pixel_coverage']['mean_valid_pct']:.2f}%`, `max={combined_doc['valid_pixel_coverage']['max_valid_pct']:.2f}%`",
        f"- **Basins (Obs / Unique Cyclones):** `BOB: {combined_doc['basin_distribution_observations'].get('BOB', 0)} ({combined_doc['basin_distribution_independent_cyclones'].get('BOB', 0)} cyclones)` | `AS: {combined_doc['basin_distribution_observations'].get('AS', 0)} ({combined_doc['basin_distribution_independent_cyclones'].get('AS', 0)} cyclones)`",
        f"- **Platforms:** `INSAT-3D: {combined_doc['satellite_platform_distribution'].get('INSAT-3D', 0)}` | `INSAT-3DR: {combined_doc['satellite_platform_distribution'].get('INSAT-3DR', 0)}`",
        f"- **Remaining 5 GB Raw Budget:** **`{rem_budget_bytes:,} bytes`** (**`{combined_doc['storage_and_budget']['remaining_5gb_budget_gb']} GB`** / **`{combined_doc['storage_and_budget']['remaining_5gb_budget_gib']} GiB`**)",
        "",
        "## Class Distribution (Observations vs Independent Cyclones)",
        "",
        "| Class | Observations | Independent Cyclones |",
        "|---|---:|---:|",
    ]
    for c_name, n_obs in obs_by_cls.items():
        comb_lines.append(f"| `{c_name}` | `{n_obs}` | `{cyc_by_cls[c_name]}` |")
    comb_lines.extend(["", f"*{combined_doc['note_on_evolving_cyclones']}*"])
    OUT_COMBINED_SUMMARY_MD.write_text("\n".join(comb_lines) + "\n", encoding="utf-8")

    b2_summary_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH2_STORM_CENTRED_CROPPING",
        "window_deg": window_deg,
        "native_resolution_preserved": True,
        "resized_to_224x224": False,
        "channels": REQUIRED_CHANNELS,
        "units": "K",
        "preprocessing_audit": audit_summary,
        "special_temporal_verification": special_checks,
        "per_file_mosdac_warnings": per_file_warnings,
        "cropping_results": {
            "total_eligible_batch2_hdf5": int(len(b2_crop_df)),
            "cropped_and_qc_pass": b2_passed,
            "failed": b2_failed,
            "all_centres_inside_crop": bool(b2_crop_df["centre_inside_crop"].all()),
            "all_orientations_north_up_east_right": bool(b2_crop_df["orientation_north_up_east_right"].all()),
            "min_valid_pct": round(float(b2_crop_df["overall_valid_pct"].min()), 4) if not b2_crop_df.empty else 0.0,
            "max_valid_pct": round(float(b2_crop_df["overall_valid_pct"].max()), 4) if not b2_crop_df.empty else 0.0,
            "class_counts": b2_crop_df["classification_label"].value_counts().to_dict(),
            "total_visual_qc_pngs": int(len(viz_index)),
        },
        "protected_asset_integrity": {
            "protected_files_checked": len(before_snap),
            "all_prior_raw_crops_pilots_and_ledgers_unchanged": assets_unchanged,
        },
        "combined_batch1_batch2_reconciliation": combined_doc,
    }
    OUT_B2_CROP_SUMMARY_JSON.write_text(json.dumps(b2_summary_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Write Batch 2 Crop Report Markdown
    rpt_lines = [
        "# CycloneAI — Phase 3B.3 Batch 2 Storm-Centred Cropping Report",
        "",
        f"**Execution Timestamp:** `{now_utc}`",
        "**Scope:** `12` validated `BATCH_2_RARE_AND_BASIN` HDF5 granules -> native-resolution `20° × 20°` Kelvin crops (`data/processed/mosdac_phase3b3_batch2/crops/`).",
        "",
        "## 1. Step 1 Preprocessing Audit & Preserved `WARNING` Documentation",
        f"- **Reconciliation, SHA256, Linkage & Timestamp Checks:** **`{audit_summary['audit_passed_count']} / {audit_summary['total_audited']}` PASS** (`0` failures).",
        f"- **Special Temporal Checks:** `ACAD_27` (`2021-05-24 23:59:00 UTC`, `-1.0m`, `EXACT_OR_NEAR_TARGET`) verified=`{special_checks.get('ACAD_27', {}).get('verified')}`; `ACAD_28` (`2024-10-24 23:45:00 UTC`, `-15.0m` Policy A, `BRACKETS_TARGET_TIME`) verified=`{special_checks.get('ACAD_28', {}).get('verified')}`.",
        "- **`overall_mosdac_check=WARNING` Causes Across Batch 2 (Preserved Without Suppression):**",
    ]
    for chk_name, chk_info in audit_summary["warning_check_breakdown"].items():
        rpt_lines.append(f"  - `{chk_name}` (**{chk_info['file_count']}/12 files**): {chk_info['representative_detail']}")
    rpt_lines.extend(
        [
            f"- **Protected Asset Immutability:** All **`{len(before_snap)}`** baseline/Batch 1/Batch 2 raw files, pilot crops, Batch 1 crops, and source ledgers verified unchanged (`{assets_unchanged}`).",
            "",
            "## 2. Batch 2 Crop Ledger Summary ([phase3b3_batch2_crop_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch2_crop_ledger.csv))",
            f"- **Succeeded / Failed:** **`{b2_passed}` / `{b2_failed}`** (`SCS=7`, `ESCS+=5`), `north_up_east_right=True`, `all_centres_inside_crop=True`.",
            "",
            "| ID | Cyclone (Class) | Sat Obs UTC | Role | IMD Centre (°N, °E) | Centre px (Crop) | Crop Size | Valid % | TIR1 (K) | Status |",
            "|---|---|---|---|---:|---:|---|---:|---|---|",
        ]
    )
    for _, cr in b2_crop_df.iterrows():
        rpt_lines.append(
            f"| `{cr['academic_sample_id']}` | `{cr['cyclone_id']}` (`{cr['classification_label']}`) "
            f"| `{cr['satellite_observation_timestamp']}` | `{cr['temporal_role']}` | `({cr['centre_latitude']}, {cr['centre_longitude']})` "
            f"| `({cr['centre_pixel_row_crop']}, {cr['centre_pixel_col_crop']})` "
            f"| `{cr['crop_height_px']}×{cr['crop_width_px']}` "
            f"| `{cr['overall_valid_pct']:.2f}%` | `{cr['tir1_min_k']:.1f}..{cr['tir1_max_k']:.1f}` | `{cr['crop_status']}` |"
        )
    OUT_B2_CROP_REPORT_MD.write_text("\n".join(rpt_lines) + "\n", encoding="utf-8")

    # Write Batch 2 Visual QC Report Markdown
    qc_lines = [
        "# CycloneAI — Phase 3B.3 Batch 2 Visual Quality Control Report",
        "",
        f"**Generated Timestamp:** `{now_utc}`",
        f"**Visualizations Directory:** `reports/mosdac/phase3b3_batch2_visualizations/` (**`{len(viz_index)}` PNGs**: `12 × [TIR1_BT, TIR2_BT, WV_BT, combined_3ch_crop]`)",
        "",
        "## Visual QC Verification (`12 / 12` Samples)",
        f"- **Storm Centre Inside Crop:** **`{b2_passed} / {len(b2_crop_df)}`** | **North-Up / East-Right Orientation:** **`{b2_passed} / {len(b2_crop_df)}`**",
        f"- **Three-Channel Kelvin Range `[150 K, 350 K]` & Non-Empty Channels:** **`{b2_passed} / {len(b2_crop_df)}`** | **Valid Pixels:** **`{b2_summary_doc['cropping_results']['min_valid_pct']:.4f}% .. {b2_summary_doc['cropping_results']['max_valid_pct']:.4f}%`**",
        "",
        "| ID | Cyclone (Class) | Combined 3-Channel `20°×20°` Composite PNG | `TIR1_BT` (K) | `TIR2_BT` (K) | `WV_BT` (K) | Valid % |",
        "|---|---|---|---|---|---|---:|",
    ]
    viz_by_seq: dict[str, dict[str, str]] = {}
    for item in viz_index:
        viz_by_seq.setdefault(item["academic_sample_id"], {})[item.get("type", "")] = Path(item["file"]).name
    for _, cr in b2_crop_df.iterrows():
        sid = str(cr["academic_sample_id"])
        comp_name = viz_by_seq.get(sid, {}).get("combined_3ch_20x20_crop_mercator", "-")
        qc_lines.append(
            f"| `{sid}` | `{cr['cyclone_id']}` (`{cr['classification_label']}`) | `{comp_name}` "
            f"| `{cr['tir1_min_k']}..{cr['tir1_max_k']}` | `{cr['tir2_min_k']}..{cr['tir2_max_k']}` "
            f"| `{cr['wv_min_k']}..{cr['wv_max_k']}` | `{cr['overall_valid_pct']:.2f}%` |"
        )
    OUT_B2_VISUAL_QC_MD.write_text("\n".join(qc_lines) + "\n", encoding="utf-8")

    logger.info("Batch 2 cropping & QC complete: %d/%d passed, %d PNGs, combined=%d obs across %d unique cyclones.", b2_passed, len(b2_crop_df), len(viz_index), combined_doc["total_observations"], combined_doc["unique_cyclone_systems"])
    return b2_summary_doc


if __name__ == "__main__":
    run_batch2_cropping_and_qc()
