"""Generate honest Phase 3B.1 pre-download status reports and review ZIP bundle."""

from __future__ import annotations

import datetime as dt
import json
import zipfile
from pathlib import Path

import pandas as pd

QUEUE_CSV = Path("reports/mosdac/phase3b1_download_queue.csv")
DOWNLOAD_LOG_CSV = Path("reports/mosdac/phase3b1_download_log.csv")
VALIDATION_MD = Path("reports/mosdac/phase3b1_validation_report.md")
TEMPORAL_MD = Path("reports/mosdac/phase3b1_temporal_comparison.md")
CROP_MD = Path("reports/mosdac/phase3b1_crop_quality_report.md")
STATS_JSON = Path("reports/mosdac/phase3b1_acquisition_statistics.json")
BUNDLE_ZIP = Path("reports/mosdac/cycloneai_phase3b1_review_bundle.zip")
RAW_PILOT_DIR = Path("data/raw/mosdac/phase3b_pilot")
CROPS_DIR = Path("data/processed/mosdac_phase3b_pilot")


def generate_preauth_status_bundle() -> Path:
    """Create honest 0-downloaded status reports and package all 6 Phase 3B.1 files into 1 ZIP."""
    queue_df = pd.read_csv(QUEUE_CSV)
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    local_h5 = sorted(RAW_PILOT_DIR.glob("*.h5")) if RAW_PILOT_DIR.exists() else []
    if len(local_h5) != 0:
        raise RuntimeError(
            f"Found {len(local_h5)} HDF5 file(s) in {RAW_PILOT_DIR}; run full post-download validation instead."
        )

    # 2. phase3b1_download_log.csv (0 downloaded, 12 pending user MOSDAC auth)
    log_rows = []
    for _, r in queue_df.iterrows():
        log_rows.append(
            {
                "queue_id": r["queue_id"],
                "imd_source_record_id": r["imd_source_record_id"],
                "cyclone_id": r["cyclone_id"],
                "cyclone_name": r["cyclone_name"],
                "candidate_satellite": r["candidate_satellite"],
                "product_identifier": r["product_identifier"],
                "granule_role": r["granule_role"],
                "catalog_filename": r["catalog_filename"],
                "expected_b346_filename": r["expected_b346_filename"],
                "catalog_timestamp_utc": r["catalog_timestamp_utc"],
                "signed_offset_minutes": r["signed_offset_minutes"],
                "mosdac_metaid": r["mosdac_metaid"],
                "uops_url": r["uops_url"],
                "attempt_timestamp_utc": now_utc,
                "local_file_exists": False,
                "local_path": "",
                "file_size_bytes": 0,
                "download_status": "BLOCKED_PENDING_MOSDAC_AUTH",
                "validation_status": "NOT_VALIDATED",
                "crop_status": "NOT_CROPPED",
                "notes": (
                    "No local MOSDAC credentials (.env / external config.json); interactive MOSDAC UOPS or "
                    "outside-repo mdapi.py authentication required before download."
                ),
            }
        )
    pd.DataFrame(log_rows).to_csv(DOWNLOAD_LOG_CSV, index=False)

    # 3. phase3b1_validation_report.md
    val_lines = [
        "# CycloneAI — Phase 3B.1 HDF5 Validation Report (Pre-Download Status)",
        "",
        f"- **Generated (UTC):** {now_utc}",
        f"- **Target Raw Directory:** `{RAW_PILOT_DIR.as_posix()}`",
        "- **Discovered Local HDF5 Files:** **`0`**",
        "- **Queued Granules:** **`12`** (`4` unambiguous `INSAT-3D` + `8` Policy C `INSAT-3DR` pairs)",
        "- **Validated / Failed / Missing:** `0` validated / `0` failed / `12` pending authenticated download",
        "- **Status:** **BLOCKED — Pending Registered MOSDAC Interactive/Authenticated Download**",
        "",
        "## Why Validation Has Not Executed",
        "- No local MOSDAC credentials, `.env`, or external `mdapi` `config.json` were found on disk, and downloading `_B346` subsets (`TIR1_BT`, `TIR2_BT`, `WV_BT`) via `https://mosdac.gov.in/uops/` or full granules via `mdapi.py` requires registered account authentication.",
        "- Per project integrity rules, missing/undownloaded granules are **never** marked downloaded or validated.",
        "- Pre-download dry run of `src.data.validate_mosdac_batch` against an empty `phase3b_pilot` folder confirmed `discovered_hdf5_count = 0`, `pilot_validated_targets = 0/8`, `pilot_complete = False`.",
    ]
    VALIDATION_MD.write_text("\n".join(val_lines) + "\n", encoding="utf-8")

    # 4. phase3b1_temporal_comparison.md
    insat3dr = queue_df[queue_df["candidate_satellite"] == "INSAT-3DR"]
    comp_lines = [
        "# CycloneAI — Phase 3B.1 Policy C Temporal Comparison (`INSAT-3DR` `-15m` vs `+15m`)",
        "",
        f"- **Generated (UTC):** {now_utc}",
        "- **Policy C Scope:** Retain both `-15.0 min` and `+15.0 min` candidates for all 4 Phase 3A.1 `INSAT-3DR` targets (`8` granules).",
        "- **HDF5 Physical Scan Windows (`Acquisition_Start_Time` / `Acquisition_End_Time`):** **PENDING_DOWNLOAD** (`0` local HDF5 files present; actual HDF5 internal headers will populate here once downloaded).",
        "",
        "## OpenSearch Catalog Candidate Pairs Queued (`8` Files Across `4` Targets)",
        "",
        "| Target (`cyclone_id`) | IMD Target UTC | Granule Role | Catalog Filename | Catalog UTC | Offset (min) | UOPS `metaid` | Local Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in insat3dr.iterrows():
        comp_lines.append(
            f"| `{r['imd_source_record_id']}` (`{r['cyclone_id']}`) | {r['imd_timestamp_utc']} | "
            f"`{r['granule_role']}` | `{r['catalog_filename']}` | {r['catalog_timestamp_utc']} | "
            f"`{r['signed_offset_minutes']:+.1f}` | `{r['mosdac_metaid']}` | `PENDING_DOWNLOAD` |"
        )
    TEMPORAL_MD.write_text("\n".join(comp_lines) + "\n", encoding="utf-8")

    # 5. phase3b1_crop_quality_report.md
    crop_lines = [
        "# CycloneAI — Phase 3B.1 Storm-Centred Crop Quality Report (Pre-Download Status)",
        "",
        f"- **Generated (UTC):** {now_utc}",
        f"- **Target Crop Output Directory:** `{CROPS_DIR.as_posix()}`",
        "- **Generated Crops:** **`0`**",
        "- **Visual QC Plots:** **`0`**",
        "- **Gate Status:** Cropping is strictly gated after local HDF5 download and `validate_mosdac_batch` verification (`0/12` HDF5 files currently local). Existing 8 pilot crops in `data/processed/mosdac_pilot/crops/` remain untouched.",
    ]
    CROP_MD.write_text("\n".join(crop_lines) + "\n", encoding="utf-8")

    # 6. phase3b1_acquisition_statistics.json
    stats = {
        "generated_at_utc": now_utc,
        "phase": "3B.1",
        "overall_status": "BLOCKED_PENDING_MOSDAC_AUTH",
        "policy_mode": "POLICY_C_CONTROLLED_PILOT_ONLY",
        "raw_target_directory": RAW_PILOT_DIR.as_posix(),
        "crop_target_directory": CROPS_DIR.as_posix(),
        "queued_granules_total": int(len(queue_df)),
        "queued_insat3d_granules": int((queue_df["candidate_satellite"] == "INSAT-3D").sum()),
        "queued_insat3dr_granules": int((queue_df["candidate_satellite"] == "INSAT-3DR").sum()),
        "unique_imd_targets_queued": int(queue_df["imd_source_record_id"].nunique()),
        "downloaded_files": 0,
        "failed_downloads": 0,
        "pending_auth_files": int(len(queue_df)),
        "validated_files": 0,
        "cropped_files": 0,
        "michaung_included": False,
        "existing_8_pilot_files_overwritten": False,
        "note": (
            "All 12 granules are verified in live MOSDAC OpenSearch and queued. Download and downstream "
            "validation/cropping await user authenticated MOSDAC retrieval into data/raw/mosdac/phase3b_pilot/."
        ),
    }
    STATS_JSON.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")

    bundle_files = [
        QUEUE_CSV,
        DOWNLOAD_LOG_CSV,
        VALIDATION_MD,
        TEMPORAL_MD,
        CROP_MD,
        STATS_JSON,
    ]
    with zipfile.ZipFile(BUNDLE_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in bundle_files:
            zf.write(p, p.as_posix())

    return BUNDLE_ZIP


if __name__ == "__main__":
    out_zip = generate_preauth_status_bundle()
    print(f"Created {out_zip} ({out_zip.stat().st_size} bytes)")
