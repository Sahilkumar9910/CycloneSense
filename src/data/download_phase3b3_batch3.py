"""Controlled Phase 3B.3 Batch 3 downloader & post-download validator (16 unambiguous BATCH_3 granules)."""

from __future__ import annotations

import datetime as dt
import json
import logging
import sys
from pathlib import Path
from typing import Any, Callable

import h5py
import pandas as pd

from src.data.crop_phase3b3_batch1 import (
    BATCH1_CROP_OUT_DIR,
    OUT_CROP_LEDGER_CSV as BATCH1_CROP_LEDGER_CSV,
    ORIG_CROP_DIR,
    P3B1_CROP_DIR,
)
from src.data.crop_phase3b3_batch2 import (
    BATCH2_CROP_OUT_DIR,
    OUT_B2_CROP_LEDGER_CSV as BATCH2_CROP_LEDGER_CSV,
)
from src.data.download_phase3b1_mdapi import (
    DEFAULT_CLIENT_DIR,
    REPO_ROOT,
    load_external_credentials,
    write_client_config,
)
from src.data.download_phase3b3_batch1 import (
    BATCH1_RAW_DIR,
    BEST_TRACK_CSV,
    BYTES_PER_GB,
    BYTES_PER_GIB,
    HARD_BUDGET_BYTES,
    MANIFEST_CSV,
    ORIG_PILOT_DIR,
    PHASE3B1_PILOT_DIR,
    PREFLIGHT_JSON,
    VERIFICATION_CSV,
    compute_file_sha256,
    snapshot_baseline_files,
    validate_downloaded_hdf5_granule,
    verify_opensearch_no_truncation,
)
from src.data.download_phase3b3_batch2 import (
    BATCH1_LEDGER_CSV,
    BATCH2_RAW_DIR,
    OUT_BATCH2_LEDGER_CSV as BATCH2_LEDGER_CSV,
    OUT_CUMULATIVE_LEDGER_CSV,
    _download_with_retries,
)
from src.data.verify_phase3b3_catalog import ACADEMIC_SELECTION_CSV, _fetch_opensearch_day

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("download_phase3b3_batch3")

BATCH3_RAW_DIR = REPO_ROOT / "data/raw/mosdac/phase3b3_batch3"

OUT_BATCH3_REPORT_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch3_download_report.md"
OUT_BATCH3_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch3_download_ledger.csv"
OUT_BATCH3_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch3_download_summary.json"
OUT_BATCH3_INTEGRITY_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch3_integrity_report.md"
OUT_BATCH3_SHA256_TXT = REPO_ROOT / "reports/mosdac/phase3b3_batch3_sha256.txt"


def snapshot_all_prior_assets_before_batch3(
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
) -> dict[str, dict[str, Any]]:
    """Hash all pre-existing pilots, Batch 1 & Batch 2 raw HDF5s, 27 NPZ crops, and immutable CSVs."""
    snap = snapshot_baseline_files(orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    group_dirs = [
        ("batch1_raw_15", batch1_dir, "*.h5"),
        ("batch2_raw_12", batch2_dir, "*.h5"),
        ("orig_crop_8", ORIG_CROP_DIR, "*.npz"),
        ("p3b1_crop_12", P3B1_CROP_DIR, "*.npz"),
        ("batch1_crop_15", BATCH1_CROP_OUT_DIR / "crops", "*.npz"),
        ("batch2_crop_12", BATCH2_CROP_OUT_DIR / "crops", "*.npz"),
    ]
    for grp, dpath, pat in group_dirs:
        if dpath.exists():
            for p in sorted(dpath.glob(pat)):
                if p.is_file():
                    snap[p.as_posix()] = {
                        "group": grp,
                        "filename": p.name,
                        "size_bytes": p.stat().st_size,
                        "sha256": compute_file_sha256(p),
                    }
    for fpath in (
        MANIFEST_CSV,
        ACADEMIC_SELECTION_CSV,
        BATCH1_LEDGER_CSV,
        BATCH2_LEDGER_CSV,
        BATCH1_CROP_LEDGER_CSV,
        BATCH2_CROP_LEDGER_CSV,
    ):
        if fpath.exists():
            snap[fpath.as_posix()] = {
                "group": "protected_csv",
                "filename": fpath.name,
                "size_bytes": fpath.stat().st_size,
                "sha256": compute_file_sha256(fpath),
            }
    return snap


def _verify_prior_batches_and_27_crops(
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch2_ledger_csv: Path = BATCH2_LEDGER_CSV,
    batch1_crop_ledger_csv: Path = BATCH1_CROP_LEDGER_CSV,
    batch2_crop_ledger_csv: Path = BATCH2_CROP_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
) -> tuple[int, int, int]:
    """Verify all 15 Batch 1 & 12 Batch 2 HDF5s (SHA256 + bytes) and all 27 crops remain intact."""
    totals: list[int] = []
    for label, lcsv, expected_n, rdir in (
        ("Batch 1", batch1_ledger_csv, 15, batch1_dir),
        ("Batch 2", batch2_ledger_csv, 12, batch2_dir),
    ):
        df = pd.read_csv(lcsv)
        if len(df) != expected_n or not (df["validation_status"] == "VALIDATED_PASS").all():
            raise ValueError(f"{label} ledger failed integrity check ({len(df)} rows).")
        b_bytes = 0
        for _, row in df.iterrows():
            fp = rdir / str(row["archive_granule_id"])
            if not fp.exists():
                raise FileNotFoundError(f"Missing {label} HDF5: {fp}")
            sz = fp.stat().st_size
            exp_sz = int(row["actual_file_size_bytes"])
            if sz != exp_sz or sz <= 0:
                raise ValueError(f"{label} size mismatch for {fp.name}: disk={sz} != {exp_sz}")
            if compute_file_sha256(fp) != str(row["sha256"]).strip().lower():
                raise ValueError(f"{label} SHA256 mismatch for {fp.name}")
            b_bytes += sz
        totals.append(b_bytes)

    crop_count = 0
    for label, ccsv, exp_n in (
        ("Batch 1", batch1_crop_ledger_csv, 15),
        ("Batch 2", batch2_crop_ledger_csv, 12),
    ):
        cdf = pd.read_csv(ccsv)
        if len(cdf) != exp_n or not (cdf["crop_status"] == "CROPPED_AND_QC_PASS").all():
            raise ValueError(f"{label} crop ledger failed verification.")
        for _, cr in cdf.iterrows():
            npzp = REPO_ROOT / str(cr["crop_npz_path"])
            if not npzp.exists() or npzp.stat().st_size <= 0:
                raise FileNotFoundError(f"Missing existing {label} crop NPZ: {npzp}")
            crop_count += 1

    return totals[0], totals[1], crop_count


def run_batch3_preflight_checks(
    academic_csv: Path = ACADEMIC_SELECTION_CSV,
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch2_ledger_csv: Path = BATCH2_LEDGER_CSV,
    batch1_crop_ledger_csv: Path = BATCH1_CROP_LEDGER_CSV,
    batch2_crop_ledger_csv: Path = BATCH2_CROP_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
    batch3_dir: Path = BATCH3_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    client_dir: Path = DEFAULT_CLIENT_DIR,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run all 10 mandatory Batch 3 pre-download checks; fail fast on any discrepancy."""
    if not (client_dir / "mdapi.py").exists():
        raise FileNotFoundError(f"External mdapi.py not found at {client_dir / 'mdapi.py'}")
    if REPO_ROOT in client_dir.resolve().parents or client_dir.resolve() == REPO_ROOT.resolve():
        raise ValueError(f"External mdapi client must reside outside repository: {client_dir}")
    if batch3_dir.resolve() in {orig_dir.resolve(), p3b1_dir.resolve(), batch1_dir.resolve(), batch2_dir.resolve()}:
        raise ValueError(f"Batch 3 directory must be isolated: {batch3_dir}")

    # Checks 7 & 8: Verify Batch 1 (15) & Batch 2 (12) HDF5 checksums + 27 existing crops
    b1_bytes, b2_bytes, crop_count = _verify_prior_batches_and_27_crops(
        batch1_ledger_csv=batch1_ledger_csv,
        batch2_ledger_csv=batch2_ledger_csv,
        batch1_crop_ledger_csv=batch1_crop_ledger_csv,
        batch2_crop_ledger_csv=batch2_crop_ledger_csv,
        batch1_dir=batch1_dir,
        batch2_dir=batch2_dir,
    )
    prior_bytes = b1_bytes + b2_bytes

    acad_df = pd.read_csv(academic_csv)
    ver_df = pd.read_csv(verification_csv)
    pre_doc = json.loads(preflight_json.read_text(encoding="utf-8"))

    # Check 10: Confirm ACAD_31 remains AMBIGUOUS_CANDIDATE and excluded
    acad31 = ver_df[ver_df["academic_seq_id"] == "ACAD_31"]
    if len(acad31) != 1 or str(acad31.iloc[0]["matching_status"]) != "AMBIGUOUS_CANDIDATE":
        raise ValueError("Mandatory precheck failed: ACAD_31 must remain AMBIGUOUS_CANDIDATE and excluded.")

    # Checks 1–5: Reconcile exact 16 confirmed Batch 3 records
    ver_b3_all = ver_df[ver_df["acquisition_batch"] == "BATCH_3_CYCLONE_DIVERSITY"].copy()
    ver_b3 = ver_b3_all[ver_b3_all["matching_status"] == "CATALOG_AVAILABLE"].copy()
    acad_b3_all = acad_df[acad_df["acquisition_batch"] == "BATCH_3_CYCLONE_DIVERSITY"].copy()

    if len(ver_b3_all) != 17 or len(acad_b3_all) != 17 or len(ver_b3) != 16:
        raise ValueError(f"Expected 17 Batch 3 planned rows with 16 CATALOG_AVAILABLE; got {len(ver_b3)}/{len(ver_b3_all)}.")
    if "ACAD_31" in set(ver_b3["academic_seq_id"]) or "bt_row_4642" in set(ver_b3["imd_source_record_id"]):
        raise ValueError("Excluded ACAD_31 / bt_row_4642 leaked into Batch 3 download queue.")

    b3_summary_pre = next(
        (b for b in pre_doc.get("batch_summary", []) if b["acquisition_batch"] == "BATCH_3_CYCLONE_DIVERSITY"),
        None,
    )
    if not b3_summary_pre or int(b3_summary_pre.get("confirmed_catalog_available", 0)) != 16:
        raise ValueError("Preflight JSON does not confirm 16 CATALOG_AVAILABLE targets for Batch 3.")

    if (ver_b3["archive_granule_id"].astype(str).str.strip() == "").any():
        raise ValueError("Empty archive_granule_id in Batch 3.")
    if (ver_b3["mosdac_metaid"].isna() | (ver_b3["mosdac_metaid"].astype(str).str.strip() == "")).any():
        raise ValueError("Empty mosdac_metaid in Batch 3.")
    if ver_b3["mosdac_metaid"].nunique() != 16:
        raise ValueError("Expected 16 unique MOSDAC MetaIDs in Batch 3.")

    acad_map = {str(r["academic_seq_id"]): r for _, r in acad_b3_all.iterrows()}
    for _, vr in ver_b3.iterrows():
        sid = str(vr["academic_seq_id"])
        ar = acad_map[sid]
        if str(vr["imd_source_record_id"]) != str(ar["imd_source_record_id"]):
            raise ValueError(f"imd_source_record_id mismatch on {sid}")
        if str(vr["satellite_platform"]) != str(ar["satellite_platform"]) or str(vr["product_identifier"]) != str(ar["product_identifier"]):
            raise ValueError(f"Platform/product mismatch on {sid}")

        sat = str(vr["satellite_platform"])
        t_role = str(vr["temporal_role"])
        pol = str(vr["candidate_selection_policy"])
        off = float(vr["temporal_offset_minutes"])
        if sat == "INSAT-3D":
            if vr["product_identifier"] != "3DIMG_L1C_SGP" or t_role != "EXACT_OR_NEAR_TARGET" or abs(off) > 30.0:
                raise ValueError(f"INSAT-3D policy violation on {sid}: {vr['product_identifier']} / {t_role} / {off}")
        elif sat == "INSAT-3DR":
            if (
                vr["product_identifier"] != "3RIMG_L1C_SGP"
                or t_role != "BRACKETS_TARGET_TIME"
                or pol != "POLICY_A_PRIMARY_MINUS15"
                or abs(off - (-15.0)) > 1e-6
            ):
                raise ValueError(f"INSAT-3DR Policy A violation on {sid}: {t_role} / {pol} / {off}")
        else:
            raise ValueError(f"Unsupported platform {sat} on {sid}")

    # Zero filename collisions with pre-existing pilots, Batch 1, or Batch 2
    protected_names: set[str] = set()
    for d in (orig_dir, p3b1_dir, batch1_dir, batch2_dir):
        if d.exists():
            protected_names.update(p.name for p in d.glob("*.h5"))
    overlap = protected_names.intersection(set(ver_b3["archive_granule_id"].astype(str)))
    if overlap:
        raise ValueError(f"Batch 3 overlaps existing pilot/Batch 1/Batch 2 files: {sorted(overlap)}")

    # Check 9: Remaining 5 GB budget verification
    batch3_dir.mkdir(parents=True, exist_ok=True)
    est_b3_bytes = int(ver_b3["estimated_file_size_bytes"].sum())
    if prior_bytes + est_b3_bytes > hard_limit_bytes:
        raise ValueError(
            f"Prior ({prior_bytes}) + Batch 3 est ({est_b3_bytes}) exceeds hard 5 GB limit ({hard_limit_bytes})."
        )

    # Check 6: Live OpenSearch day non-truncation verification
    trunc_audit = verify_opensearch_no_truncation(ver_b3, day_fetcher=day_fetcher)

    precheck_summary = {
        "authorized_count": len(ver_b3),
        "excluded_acad31_status": str(acad31.iloc[0]["matching_status"]),
        "verified_existing_crops_count": crop_count,
        "batch1_actual_bytes_verified": b1_bytes,
        "batch2_actual_bytes_verified": b2_bytes,
        "prior_cumulative_bytes_verified": prior_bytes,
        "estimated_batch3_bytes": est_b3_bytes,
        "projected_cumulative_bytes": prior_bytes + est_b3_bytes,
        "remaining_budget_before_batch3_bytes": hard_limit_bytes - prior_bytes,
        "opensearch_days_checked": len(trunc_audit),
        "opensearch_truncated_count": sum(1 for x in trunc_audit if x["truncated"]),
        "opensearch_day_audit": trunc_audit,
    }
    return ver_b3.sort_values("academic_seq_id").reset_index(drop=True), precheck_summary


def run_batch3_controlled_download(
    client_dir: Path = DEFAULT_CLIENT_DIR,
    academic_csv: Path = ACADEMIC_SELECTION_CSV,
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch2_ledger_csv: Path = BATCH2_LEDGER_CSV,
    batch1_crop_ledger_csv: Path = BATCH1_CROP_LEDGER_CSV,
    batch2_crop_ledger_csv: Path = BATCH2_CROP_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
    batch3_dir: Path = BATCH3_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    best_track_csv: Path = BEST_TRACK_CSV,
    manifest_csv: Path = MANIFEST_CSV,
    cumulative_ledger_csv: Path = OUT_CUMULATIVE_LEDGER_CSV,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
    python_executable: str = sys.executable,
) -> dict[str, Any]:
    """Execute mandatory prechecks, sequential download of 16 Batch 3 granules, and full HDF5 validation."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    before_snap = snapshot_all_prior_assets_before_batch3(
        orig_dir=orig_dir,
        p3b1_dir=p3b1_dir,
        batch1_dir=batch1_dir,
        batch2_dir=batch2_dir,
    )

    auth_df, precheck = run_batch3_preflight_checks(
        academic_csv=academic_csv,
        verification_csv=verification_csv,
        preflight_json=preflight_json,
        batch1_ledger_csv=batch1_ledger_csv,
        batch2_ledger_csv=batch2_ledger_csv,
        batch1_crop_ledger_csv=batch1_crop_ledger_csv,
        batch2_crop_ledger_csv=batch2_crop_ledger_csv,
        batch1_dir=batch1_dir,
        batch2_dir=batch2_dir,
        batch3_dir=batch3_dir,
        orig_dir=orig_dir,
        p3b1_dir=p3b1_dir,
        client_dir=client_dir,
        day_fetcher=day_fetcher,
        hard_limit_bytes=hard_limit_bytes,
    )
    b1_bytes = int(precheck["batch1_actual_bytes_verified"])
    b2_bytes = int(precheck["batch2_actual_bytes_verified"])
    prior_bytes = int(precheck["prior_cumulative_bytes_verified"])

    username, password, cred_source = load_external_credentials(client_dir)
    if not username or not password:
        raise RuntimeError(f"MOSDAC credentials unavailable in {client_dir / 'config.json'} or environment variables.")
    secrets = [s for s in (username, password) if s]

    ledger_rows: list[dict[str, Any]] = []
    batch3_actual_bytes = 0
    auth_verified = False
    halted = False
    halt_reason = ""
    total_retries = 0

    for _, row in auth_df.iterrows():
        seq_id = str(row["academic_seq_id"])
        rid = str(row["imd_source_record_id"])
        cid = str(row["cyclone_id"])
        gid = str(int(row["mosdac_metaid"]))
        prod = str(row["product_identifier"])
        cat_fn = str(row["archive_granule_id"])
        est_bytes = int(row["estimated_file_size_bytes"])
        dest_path = batch3_dir / cat_fn

        if dest_path.exists():
            try:
                if dest_path.stat().st_size > 0:
                    with h5py.File(dest_path, "r") as _:
                        pass
                else:
                    dest_path.unlink(missing_ok=True)
            except Exception:
                logger.warning("Removing unreadable partial Batch 3 HDF5: %s", dest_path.name)
                dest_path.unlink(missing_ok=True)

        dl_status = ""
        err_detail = ""
        attempts_used = 0
        retry_events: list[str] = []
        actual_bytes = 0

        if halted:
            dl_status = f"SKIPPED_AFTER_{halt_reason}"
            err_detail = f"Download halted prior to {seq_id}: {halt_reason}"
        elif prior_bytes + batch3_actual_bytes + est_bytes > hard_limit_bytes:
            halted = True
            halt_reason = "BUDGET_GUARD_STOP"
            dl_status = "STOPPED_BUDGET_GUARD"
            err_detail = (
                f"Stopping before {seq_id}: prior({prior_bytes}) + b3({batch3_actual_bytes}) + est({est_bytes}) > {hard_limit_bytes}"
            )
        elif dest_path.exists() and dest_path.stat().st_size > 0:
            dl_status = "ALREADY_PRESENT"
            attempts_used = 0
            actual_bytes = dest_path.stat().st_size
            batch3_actual_bytes += actual_bytes
        else:
            dl_status, attempts_used, retry_events, err_detail, auth_verified = _download_with_retries(
                client_dir=client_dir,
                prod=prod,
                gid=gid,
                cat_fn=cat_fn,
                dest_path=dest_path,
                username=username,
                password=password,
                secrets=secrets,
                auth_verified=auth_verified,
                python_executable=python_executable,
            )
            total_retries += max(0, attempts_used - 1)
            if dl_status.startswith("FAILED_"):
                halted = True
                halt_reason = dl_status.replace("FAILED_", "", 1)
            elif dl_status == "DOWNLOADED":
                actual_bytes = dest_path.stat().st_size
                batch3_actual_bytes += actual_bytes
                if prior_bytes + batch3_actual_bytes > hard_limit_bytes:
                    halted = True
                    halt_reason = "HARD_5GB_LIMIT_EXCEEDED"
                    err_detail = f"Combined bytes {prior_bytes + batch3_actual_bytes} > {hard_limit_bytes}"

        if dest_path.exists() and dest_path.stat().st_size > 0:
            vinfo = validate_downloaded_hdf5_granule(
                filepath=dest_path,
                authorized_row=row,
                best_track_csv=best_track_csv,
                manifest_csv=manifest_csv,
            )
        else:
            vinfo = {
                "validation_status": "NOT_VALIDATED",
                "overall_mosdac_check": "",
                "size_bytes": 0,
                "sha256": "",
                "verified_satellite": "",
                "verified_nominal_utc": "",
                "scan_start_utc": "",
                "scan_end_utc": "",
                "crop_feasible": False,
                "required_channels_and_luts_ok": False,
                "reason": err_detail or "File not present on disk.",
            }

        rel_path = dest_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        combined_cum = prior_bytes + batch3_actual_bytes
        ledger_rows.append(
            {
                "academic_seq_id": seq_id,
                "imd_source_record_id": rid,
                "cyclone_id": cid,
                "cyclone_name": str(row["cyclone_name"]),
                "classification_label": str(row["classification_label"]),
                "satellite_platform": str(row["satellite_platform"]),
                "product_identifier": prod,
                "mosdac_metaid": gid,
                "archive_granule_id": cat_fn,
                "relative_path": rel_path,
                "catalog_status": str(row["matching_status"]),
                "download_status": dl_status,
                "validation_status": vinfo["validation_status"],
                "overall_mosdac_check": vinfo["overall_mosdac_check"],
                "attempts_used": attempts_used,
                "retry_events": " | ".join(retry_events),
                "estimated_file_size_bytes": est_bytes,
                "actual_file_size_bytes": actual_bytes,
                "actual_file_size_mb": round(actual_bytes / 1e6, 2),
                "batch3_cumulative_actual_bytes": batch3_actual_bytes,
                "combined_b1_b2_b3_cumulative_bytes": combined_cum,
                "combined_b1_b2_b3_cumulative_gb": round(combined_cum / BYTES_PER_GB, 4),
                "sha256": vinfo["sha256"],
                "catalog_timestamp_utc": str(row["actual_catalog_timestamp_utc"]),
                "verified_satellite": vinfo["verified_satellite"],
                "verified_nominal_utc": vinfo["verified_nominal_utc"],
                "scan_start_utc": vinfo["scan_start_utc"],
                "scan_end_utc": vinfo["scan_end_utc"],
                "required_channels_and_luts_ok": vinfo["required_channels_and_luts_ok"],
                "crop_feasible": vinfo["crop_feasible"],
                "error_or_validation_detail": (err_detail or vinfo.get("reason", "")).strip(),
            }
        )

    # Reset external config.json skip_user_input back to false
    first = auth_df.iloc[0]
    write_client_config(
        client_dir=client_dir,
        dataset_id=str(first["product_identifier"]),
        granule_id=str(int(first["mosdac_metaid"])),
        raw_pilot_dir=batch3_dir,
        skip_user_input=False,
    )

    after_snap = snapshot_all_prior_assets_before_batch3(
        orig_dir=orig_dir,
        p3b1_dir=p3b1_dir,
        batch1_dir=batch1_dir,
        batch2_dir=batch2_dir,
    )
    prior_assets_unchanged = before_snap == after_snap

    b3_df = pd.DataFrame(ledger_rows)
    OUT_BATCH3_LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    b3_df.to_csv(OUT_BATCH3_LEDGER_CSV, index=False)

    sha_lines = [
        "# CycloneAI Phase 3B.3 Batch 3 Raw HDF5 SHA256 Checksums",
        "# Format: <sha256> *<relative_path>",
    ]
    for r in ledger_rows:
        if r.get("sha256"):
            sha_lines.append(f"{r['sha256']} *{r['relative_path']}")
    OUT_BATCH3_SHA256_TXT.write_text("\n".join(sha_lines) + "\n", encoding="utf-8")

    # Update cumulative ledger (15 Batch 1 + 12 Batch 2 + 16 Batch 3 = 43 rows) without editing B1/B2 ledgers
    b1_df = pd.read_csv(batch1_ledger_csv)
    b2_df = pd.read_csv(batch2_ledger_csv)
    cols = [
        "acquisition_batch",
        "academic_seq_id",
        "imd_source_record_id",
        "cyclone_id",
        "classification_label",
        "satellite_platform",
        "mosdac_metaid",
        "archive_granule_id",
        "relative_path",
        "download_status",
        "validation_status",
        "estimated_file_size_bytes",
        "actual_file_size_bytes",
        "sha256",
    ]
    cum_df = pd.concat(
        [
            b1_df.assign(acquisition_batch="BATCH_1_MISSING_CLASSES", mosdac_metaid=b1_df["mosdac_metaid"].astype(str))[cols],
            b2_df.assign(acquisition_batch="BATCH_2_RARE_AND_BASIN", mosdac_metaid=b2_df["mosdac_metaid"].astype(str))[cols],
            b3_df.assign(acquisition_batch="BATCH_3_CYCLONE_DIVERSITY", mosdac_metaid=b3_df["mosdac_metaid"].astype(str))[cols],
        ],
        ignore_index=True,
    )
    cum_df["cumulative_actual_bytes"] = cum_df["actual_file_size_bytes"].cumsum()
    cum_df["cumulative_actual_gb"] = (cum_df["cumulative_actual_bytes"] / BYTES_PER_GB).round(4)
    cum_df["cumulative_actual_gib"] = (cum_df["cumulative_actual_bytes"] / BYTES_PER_GIB).round(4)
    cum_df["remaining_5gb_budget_bytes"] = hard_limit_bytes - cum_df["cumulative_actual_bytes"]
    cum_df.to_csv(cumulative_ledger_csv, index=False)

    succ_dl = int(b3_df["download_status"].isin({"DOWNLOADED", "ALREADY_PRESENT"}).sum())
    fail_dl = int(len(b3_df) - succ_dl)
    val_pass = int((b3_df["validation_status"] == "VALIDATED_PASS").sum())
    val_fail = int(len(b3_df) - val_pass)
    combined_actual_bytes = prior_bytes + batch3_actual_bytes
    rem_budget = hard_limit_bytes - combined_actual_bytes
    est_b3_bytes = int(b3_df["estimated_file_size_bytes"].sum())
    est_vs_act_diff = batch3_actual_bytes - est_b3_bytes

    summary_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH3_CONTROLLED_DOWNLOAD",
        "authorization_boundary": {
            "batch": "BATCH_3_CYCLONE_DIVERSITY",
            "authorized_targets": 16,
            "excluded_targets": ["ACAD_31 (bt_row_4642, 2016_07, AMBIGUOUS_CANDIDATE)"],
            "batch3_cropped": False,
            "models_trained": False,
            "hard_limit_bytes": hard_limit_bytes,
            "credential_source": cred_source,
            "output_directory": batch3_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix(),
        },
        "pre_download_checks": precheck,
        "execution_results": {
            "total_authorized": int(len(b3_df)),
            "successful_downloads": succ_dl,
            "failed_or_skipped_downloads": fail_dl,
            "validated_pass": val_pass,
            "validated_fail_or_unvalidated": val_fail,
            "total_retries": total_retries,
            "halted": halted,
            "halt_reason": halt_reason or "NONE",
        },
        "storage_ledger": {
            "pre_existing_pilot_excluded_from_5gb": True,
            "batch1_actual_bytes": b1_bytes,
            "batch1_actual_gb": round(b1_bytes / BYTES_PER_GB, 4),
            "batch2_actual_bytes": b2_bytes,
            "batch2_actual_gb": round(b2_bytes / BYTES_PER_GB, 4),
            "batch3_estimated_bytes": est_b3_bytes,
            "batch3_actual_bytes": batch3_actual_bytes,
            "batch3_actual_gb": round(batch3_actual_bytes / BYTES_PER_GB, 4),
            "batch3_actual_gib": round(batch3_actual_bytes / BYTES_PER_GIB, 4),
            "batch3_actual_minus_estimated_bytes": est_vs_act_diff,
            "combined_additional_bytes": combined_actual_bytes,
            "combined_additional_gb": round(combined_actual_bytes / BYTES_PER_GB, 4),
            "combined_additional_gib": round(combined_actual_bytes / BYTES_PER_GIB, 4),
            "remaining_5gb_budget_bytes": rem_budget,
            "remaining_5gb_budget_gb": round(rem_budget / BYTES_PER_GB, 4),
            "remaining_5gb_budget_gib": round(rem_budget / BYTES_PER_GIB, 4),
            "within_hard_5gb_limit": combined_actual_bytes <= hard_limit_bytes,
        },
        "protected_asset_integrity": {
            "protected_files_checked": len(before_snap),
            "all_prior_raw_crops_pilots_and_ledgers_unchanged": prior_assets_unchanged,
        },
    }
    OUT_BATCH3_SUMMARY_JSON.write_text(json.dumps(summary_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Download report markdown
    dl_lines = [
        "# CycloneAI — Phase 3B.3 Batch 3 Controlled Acquisition Report",
        "",
        f"**Execution Timestamp:** `{now_utc}`",
        "**Authorized Scope:** `16` unambiguous `CATALOG_AVAILABLE` granules from `BATCH_3_CYCLONE_DIVERSITY` (`D=9`, `CS=7`; `11 INSAT-3D` + `5 INSAT-3DR` Policy A `-15m`; `ACAD_31` excluded).",
        f"**Client & Output Directory:** `{client_dir}` (`mdapi.py`) -> `{batch3_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix()}`",
        "",
        "## 1. Pre-Download Checks & Execution Summary",
        f"- **OpenSearch Non-Truncation:** `{precheck['opensearch_days_checked']}` UTC dates checked, `{precheck['opensearch_truncated_count']}` truncated (`PASS`).",
        f"- **Prior Batches & Crops Intact:** `15` Batch 1 + `12` Batch 2 HDF5s (`{prior_bytes:,} B`) & `27` crops verified unchanged.",
        f"- **Downloads Succeeded / Failed:** **`{succ_dl}` / `{fail_dl}`** (retries: `{total_retries}`).",
        f"- **Post-Download HDF5 Validation Passed / Failed:** **`{val_pass}` / `{val_fail}`**.",
        "",
        "## 2. Final Cumulative Storage Ledger (Excludes 20 Pre-Existing Pilot Files)",
        f"- **Batch 1 Actual (`15` files):** `{b1_bytes:,} bytes` (`{summary_doc['storage_ledger']['batch1_actual_gb']} GB`)",
        f"- **Batch 2 Actual (`12` files):** `{b2_bytes:,} bytes` (`{summary_doc['storage_ledger']['batch2_actual_gb']} GB`)",
        f"- **Batch 3 Actual vs Estimate (`16` files):** **`{batch3_actual_bytes:,} bytes`** (**`{summary_doc['storage_ledger']['batch3_actual_gb']} GB`** / **`{summary_doc['storage_ledger']['batch3_actual_gib']} GiB`**) vs `{est_b3_bytes:,} B` (`diff = {est_vs_act_diff:+,} B`).",
        f"- **Combined Additional Acquisition (`43` new HDF5 files):** **`{combined_actual_bytes:,} bytes`** (**`{summary_doc['storage_ledger']['combined_additional_gb']} GB`** / **`{summary_doc['storage_ledger']['combined_additional_gib']} GiB`**).",
        f"- **Remaining Budget Under 5,000,000,000 B Limit:** **`{rem_budget:,} bytes`** (**`{summary_doc['storage_ledger']['remaining_5gb_budget_gb']} GB`** / **`{summary_doc['storage_ledger']['remaining_5gb_budget_gib']} GiB`**).",
        "",
        "## 3. Batch 3 Granule Ledger ([phase3b3_batch3_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch3_download_ledger.csv))",
        "",
        "| Seq | Cyclone (Class) | MetaID | Filename | Actual Bytes (MB) | Attempts | Download | Validation | Nominal UTC |",
        "|---|---|---|---|---:|---:|---|---|---|",
    ]
    for r in ledger_rows:
        dl_lines.append(
            f"| `{r['academic_seq_id']}` | `{r['cyclone_id']} {r['cyclone_name']}` (`{r['classification_label']}`) "
            f"| `{r['mosdac_metaid']}` | `{r['archive_granule_id']}` | `{r['actual_file_size_bytes']:,}` (`{r['actual_file_size_mb']} MB`) "
            f"| `{r['attempts_used']}` | `{r['download_status']}` | `{r['validation_status']}` | `{r['verified_nominal_utc'] or '-'}` |"
        )
    dl_lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Stop Gate",
            "- Stopped after Batch 3 download and HDF5 validation (`Batch 3` cropping NOT started, zero additional data acquired, zero models trained).",
        ]
    )
    OUT_BATCH3_REPORT_MD.write_text("\n".join(dl_lines) + "\n", encoding="utf-8")

    int_lines = [
        "# CycloneAI — Phase 3B.3 Batch 3 Integrity & Validation Report",
        "",
        f"**Verification Timestamp:** `{now_utc}`",
        "",
        "## 1. Prior Baseline, Batch 1 & Batch 2 Preservation",
        f"- **Protected Assets Audited (`{len(before_snap)}` files: pilots, B1/B2 HDF5s, 27 NPZ crops, protected CSVs):** **`{prior_assets_unchanged}`** byte-for-byte unchanged.",
        "",
        "## 2. Batch 3 HDF5 Readability, LUT Calibration Feasibility, Timestamp & SHA256",
        f"- **Validated Pass:** **`{val_pass} / {len(ledger_rows)}`** (verified `Satellite_Name`, `Processing_Level=L1C`, `IMG_TIR1/TIR2/WV`, `IMG_*_TEMP` LUTs in Kelvin, nominal UTC match, SHA256).",
        "",
        "| Seq | Filename | Sat Verified | Channels+LUTs | Crop Ready | SHA256 Prefix | Status |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in ledger_rows:
        sha_short = r["sha256"][:16] + "..." if r["sha256"] else "-"
        int_lines.append(
            f"| `{r['academic_seq_id']}` | `{r['archive_granule_id']}` | `{r['verified_satellite'] or '-'}` "
            f"| `{r['required_channels_and_luts_ok']}` | `{r['crop_feasible']}` | `{sha_short}` | `{r['validation_status']}` |"
        )
    OUT_BATCH3_INTEGRITY_MD.write_text("\n".join(int_lines) + "\n", encoding="utf-8")

    logger.info(
        "Batch 3 complete: downloaded=%d/%d, validated=%d/%d, batch3=%.4f GB, cumulative=%.4f GB, remaining=%.4f GB",
        succ_dl,
        len(ledger_rows),
        val_pass,
        len(ledger_rows),
        summary_doc["storage_ledger"]["batch3_actual_gb"],
        summary_doc["storage_ledger"]["combined_additional_gb"],
        summary_doc["storage_ledger"]["remaining_5gb_budget_gb"],
    )
    return summary_doc


if __name__ == "__main__":
    run_batch3_controlled_download()
