"""Controlled Phase 3B.3 Batch 2 downloader & post-download validator (12 BATCH_2_RARE_AND_BASIN granules)."""

from __future__ import annotations

import datetime as dt
import json
import logging
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import h5py
import pandas as pd

from src.data.download_phase3b1_mdapi import (
    DEFAULT_CLIENT_DIR,
    REPO_ROOT,
    _detect_auth_or_approval_error,
    _sanitize_text,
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
    _write_sha256_manifest,
    compute_file_sha256,
    snapshot_baseline_files,
    validate_downloaded_hdf5_granule,
    verify_opensearch_no_truncation,
)
from src.data.verify_phase3b3_catalog import ACADEMIC_SELECTION_CSV, _fetch_opensearch_day

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("download_phase3b3_batch2")

BATCH1_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch1_download_ledger.csv"
BATCH2_RAW_DIR = REPO_ROOT / "data/raw/mosdac/phase3b3_batch2"

OUT_BATCH2_REPORT_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch2_download_report.md"
OUT_BATCH2_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch2_download_ledger.csv"
OUT_BATCH2_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch2_download_summary.json"
OUT_BATCH2_INTEGRITY_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch2_integrity_report.md"
OUT_BATCH2_SHA256_TXT = REPO_ROOT / "reports/mosdac/phase3b3_batch2_sha256.txt"
OUT_CUMULATIVE_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_cumulative_storage_ledger.csv"


def snapshot_batch1_and_metadata(
    batch1_dir: Path = BATCH1_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
) -> dict[str, dict[str, Any]]:
    """Snapshot 20 pre-existing pilot HDF5s + 15 Batch 1 HDF5s + protected CSVs before/after Batch 2."""
    snap = snapshot_baseline_files(orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    if batch1_dir.exists():
        for p in sorted(batch1_dir.glob("*.h5")):
            if p.is_file():
                snap[p.as_posix()] = {
                    "group": "batch1_15",
                    "filename": p.name,
                    "size_bytes": p.stat().st_size,
                    "sha256": compute_file_sha256(p),
                }
    for fpath in (MANIFEST_CSV, ACADEMIC_SELECTION_CSV, BATCH1_LEDGER_CSV):
        if fpath.exists():
            snap[fpath.as_posix()] = {
                "group": "protected_csv",
                "filename": fpath.name,
                "size_bytes": fpath.stat().st_size,
                "sha256": compute_file_sha256(fpath),
            }
    return snap


def _verify_batch1_ledger_on_disk(
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
) -> int:
    """Confirm all 15 Batch 1 files remain present, VALIDATED_PASS, and match ledger byte sizes & SHA256."""
    b1 = pd.read_csv(batch1_ledger_csv)
    if len(b1) != 15:
        raise ValueError(f"Expected 15 rows in Batch 1 ledger, found {len(b1)}.")
    if not (b1["validation_status"] == "VALIDATED_PASS").all():
        raise ValueError("Mandatory precheck failed: not all Batch 1 files have VALIDATED_PASS.")

    total_b1_bytes = 0
    for _, row in b1.iterrows():
        fp = batch1_dir / str(row["archive_granule_id"])
        if not fp.exists():
            raise FileNotFoundError(f"Missing validated Batch 1 HDF5 on disk: {fp}")
        sz = fp.stat().st_size
        exp_sz = int(row["actual_file_size_bytes"])
        if sz != exp_sz or sz <= 0:
            raise ValueError(f"Batch 1 byte mismatch for {fp.name}: disk={sz} != ledger={exp_sz}")
        if compute_file_sha256(fp) != str(row["sha256"]).strip().lower():
            raise ValueError(f"Batch 1 SHA256 mismatch on disk for {fp.name}")
        total_b1_bytes += sz
    return total_b1_bytes


def run_batch2_preflight_checks(
    academic_csv: Path = ACADEMIC_SELECTION_CSV,
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    client_dir: Path = DEFAULT_CLIENT_DIR,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run all 9 mandatory Batch 2 pre-download checks; stop on any discrepancy."""
    if not (client_dir / "mdapi.py").exists():
        raise FileNotFoundError(f"External mdapi.py not found at {client_dir / 'mdapi.py'}")
    if REPO_ROOT in client_dir.resolve().parents or client_dir.resolve() == REPO_ROOT.resolve():
        raise ValueError(f"External mdapi client must reside outside repository: {client_dir}")
    if batch2_dir.resolve() in {orig_dir.resolve(), p3b1_dir.resolve(), batch1_dir.resolve()}:
        raise ValueError(f"Batch 2 directory must be isolated: {batch2_dir}")

    # Checks 7 & 8: Batch 1 presence, validation, SHA256, and byte reconciliation
    batch1_actual_bytes = _verify_batch1_ledger_on_disk(batch1_ledger_csv=batch1_ledger_csv, batch1_dir=batch1_dir)

    acad_df = pd.read_csv(academic_csv)
    ver_df = pd.read_csv(verification_csv)
    pre_doc = json.loads(preflight_json.read_text(encoding="utf-8"))

    # Checks 1–4: Reconcile exact 12 BATCH_2_RARE_AND_BASIN records across CSVs & preflight summary
    acad_b2 = acad_df[acad_df["acquisition_batch"] == "BATCH_2_RARE_AND_BASIN"].copy()
    ver_b2 = ver_df[ver_df["acquisition_batch"] == "BATCH_2_RARE_AND_BASIN"].copy()
    if len(acad_b2) != 12 or len(ver_b2) != 12:
        raise ValueError(f"Expected exactly 12 Batch 2 rows in academic CSV ({len(acad_b2)}) and verification CSV ({len(ver_b2)}).")
    if set(acad_b2["academic_seq_id"]) != set(ver_b2["academic_seq_id"]):
        raise ValueError("Academic selection CSV and catalog verification CSV Batch 2 IDs disagree.")

    b2_summary_pre = next(
        (b for b in pre_doc.get("batch_summary", []) if b["acquisition_batch"] == "BATCH_2_RARE_AND_BASIN"),
        None,
    )
    if not b2_summary_pre or int(b2_summary_pre.get("confirmed_catalog_available", 0)) != 12:
        raise ValueError("Preflight JSON does not confirm 12/12 CATALOG_AVAILABLE for BATCH_2_RARE_AND_BASIN.")

    if not (ver_b2["matching_status"] == "CATALOG_AVAILABLE").all():
        bad = ver_b2[ver_b2["matching_status"] != "CATALOG_AVAILABLE"]["academic_seq_id"].tolist()
        raise ValueError(f"Non-CATALOG_AVAILABLE records present in Batch 2: {bad}")
    if (ver_b2["archive_granule_id"].astype(str).str.strip() == "").any():
        raise ValueError("Empty archive_granule_id in Batch 2.")
    if (ver_b2["mosdac_metaid"].isna() | (ver_b2["mosdac_metaid"].astype(str).str.strip() == "")).any():
        raise ValueError("Empty mosdac_metaid in Batch 2.")
    if ver_b2["mosdac_metaid"].nunique() != 12:
        raise ValueError("Expected 12 unique MOSDAC MetaIDs in Batch 2.")

    acad_map = {str(r["academic_seq_id"]): r for _, r in acad_b2.iterrows()}
    for _, vr in ver_b2.iterrows():
        sid = str(vr["academic_seq_id"])
        ar = acad_map[sid]
        if str(vr["imd_source_record_id"]) != str(ar["imd_source_record_id"]):
            raise ValueError(f"imd_source_record_id mismatch on {sid}")
        if str(vr["satellite_platform"]) != str(ar["satellite_platform"]) or str(vr["product_identifier"]) != str(ar["product_identifier"]):
            raise ValueError(f"Platform/product mismatch on {sid}")

        # Check 5: Expected temporal policy (INSAT-3D nearest vs INSAT-3DR strictly -15m BRACKETS_TARGET_TIME)
        sat = str(vr["satellite_platform"])
        t_role = str(vr["temporal_role"])
        pol = str(vr["candidate_selection_policy"])
        off = float(vr["temporal_offset_minutes"])
        if sat == "INSAT-3D":
            if vr["product_identifier"] != "3DIMG_L1C_SGP" or t_role != "EXACT_OR_NEAR_TARGET":
                raise ValueError(f"Unexpected INSAT-3D policy/product on {sid}: {vr['product_identifier']} / {t_role}")
            if abs(off) > 30.0:
                raise ValueError(f"INSAT-3D offset exceeds ±30m on {sid}: {off}")
        elif sat == "INSAT-3DR":
            if (
                vr["product_identifier"] != "3RIMG_L1C_SGP"
                or t_role != "BRACKETS_TARGET_TIME"
                or pol != "POLICY_A_PRIMARY_MINUS15"
                or abs(off - (-15.0)) > 1e-6
            ):
                raise ValueError(f"INSAT-3DR Policy A violation on {sid}: role={t_role}, pol={pol}, off={off}")
        else:
            raise ValueError(f"Unsupported satellite platform {sat} on {sid}")

    # Ensure zero filename collisions with existing 20 pilot or 15 Batch 1 HDF5s
    protected_names: set[str] = set()
    for d in (orig_dir, p3b1_dir, batch1_dir):
        if d.exists():
            protected_names.update(p.name for p in d.glob("*.h5"))
    overlap = protected_names.intersection(set(ver_b2["archive_granule_id"].astype(str)))
    if overlap:
        raise ValueError(f"Batch 2 overlaps pre-existing pilot/Batch 1 filenames: {sorted(overlap)}")

    # Check 9: Cumulative budget check against hard 5,000,000,000 B ceiling
    batch2_dir.mkdir(parents=True, exist_ok=True)
    est_b2_bytes = int(ver_b2["estimated_file_size_bytes"].sum())
    if batch1_actual_bytes + est_b2_bytes > hard_limit_bytes:
        raise ValueError(
            f"Combined Batch 1 ({batch1_actual_bytes}) + Batch 2 est ({est_b2_bytes}) exceeds 5 GB limit ({hard_limit_bytes})."
        )

    # Check 6: Non-truncated live OpenSearch day feeds
    trunc_audit = verify_opensearch_no_truncation(ver_b2, day_fetcher=day_fetcher)

    precheck_summary = {
        "authorized_count": len(ver_b2),
        "unique_cyclones": int(ver_b2["cyclone_id"].nunique()),
        "class_counts": ver_b2["classification_label"].value_counts().to_dict(),
        "batch1_actual_bytes_verified": batch1_actual_bytes,
        "estimated_batch2_bytes": est_b2_bytes,
        "projected_cumulative_bytes": batch1_actual_bytes + est_b2_bytes,
        "remaining_budget_before_batch2_bytes": hard_limit_bytes - batch1_actual_bytes,
        "opensearch_days_checked": len(trunc_audit),
        "opensearch_truncated_count": sum(1 for x in trunc_audit if x["truncated"]),
        "opensearch_day_audit": trunc_audit,
    }
    return ver_b2.sort_values("academic_seq_id").reset_index(drop=True), precheck_summary


def _download_with_retries(
    client_dir: Path,
    prod: str,
    gid: str,
    cat_fn: str,
    dest_path: Path,
    username: str,
    password: str,
    secrets: list[str],
    auth_verified: bool,
    python_executable: str,
    max_attempts: int = 4,
) -> tuple[str, int, list[str], str, bool]:
    """Download one granule via mdapi.py with truncated-HDF5 detection, cleanup, and retry logging."""
    retry_events: list[str] = []
    err_detail = ""
    dl_status = "DOWNLOAD_FAILED"
    attempts_used = 0

    for attempt in range(1, max_attempts + 1):
        attempts_used = attempt
        if attempt > 1:
            time.sleep(2.0)

        write_client_config(
            client_dir=client_dir,
            dataset_id=prod,
            granule_id=gid,
            raw_pilot_dir=dest_path.parent,
            skip_user_input=auth_verified,
            username=username,
            password=password,
        )
        logger.info("Downloading %s (gId=%s, attempt=%d/%d) -> %s", cat_fn, gid, attempt, max_attempts, dest_path.parent.as_posix())
        try:
            proc = subprocess.run(
                [python_executable, "mdapi.py"],
                cwd=str(client_dir),
                input=None if auth_verified else "y\n",
                capture_output=True,
                text=True,
                timeout=600,
            )
        except subprocess.TimeoutExpired as exc:
            dest_path.unlink(missing_ok=True)
            msg = f"attempt {attempt}: subprocess timeout ({exc.timeout}s)"
            retry_events.append(msg)
            err_detail = msg
            dl_status = "DOWNLOAD_FAILED"
            continue

        combined_out = _sanitize_text((proc.stdout or "") + "\n" + (proc.stderr or ""), secrets)
        err_code = _detect_auth_or_approval_error(combined_out)
        if err_code in {"AUTH_FAILED", "API_VALIDATION_ERROR", "INTERACTIVE_APPROVAL_OR_UNRELEASED"}:
            return f"FAILED_{err_code}", attempts_used, retry_events, combined_out.strip()[-500:], auth_verified

        if proc.returncode != 0 or not dest_path.exists() or dest_path.stat().st_size == 0:
            dest_path.unlink(missing_ok=True)
            msg = f"attempt {attempt}: rc={proc.returncode}, missing/empty output"
            retry_events.append(msg)
            err_detail = combined_out.strip()[-500:] or msg
            dl_status = "DOWNLOAD_FAILED"
            continue

        # Immediate HDF5 readability check to catch mid-stream HTTP truncations
        try:
            with h5py.File(dest_path, "r") as _:
                pass
        except Exception as exc:
            dest_path.unlink(missing_ok=True)
            msg = f"attempt {attempt}: truncated/unreadable HDF5 ({exc})"
            logger.warning("%s — %s", cat_fn, msg)
            retry_events.append(msg)
            err_detail = msg
            dl_status = "DOWNLOAD_FAILED"
            continue

        return "DOWNLOADED", attempts_used, retry_events, "", True

    return dl_status, attempts_used, retry_events, err_detail, auth_verified


def run_batch2_controlled_download(
    client_dir: Path = DEFAULT_CLIENT_DIR,
    academic_csv: Path = ACADEMIC_SELECTION_CSV,
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_ledger_csv: Path = BATCH1_LEDGER_CSV,
    batch1_dir: Path = BATCH1_RAW_DIR,
    batch2_dir: Path = BATCH2_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    best_track_csv: Path = BEST_TRACK_CSV,
    manifest_csv: Path = MANIFEST_CSV,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
    python_executable: str = sys.executable,
) -> dict[str, Any]:
    """Execute mandatory prechecks, sequential download of 12 Batch 2 granules, and full validation."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    before_snap = snapshot_batch1_and_metadata(batch1_dir=batch1_dir, orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    if len(before_snap) < 35:
        raise ValueError(f"Expected 20 pilot + 15 Batch 1 files before Batch 2, snapshot found {len(before_snap)} items.")

    auth_df, precheck = run_batch2_preflight_checks(
        academic_csv=academic_csv,
        verification_csv=verification_csv,
        preflight_json=preflight_json,
        batch1_ledger_csv=batch1_ledger_csv,
        batch1_dir=batch1_dir,
        batch2_dir=batch2_dir,
        orig_dir=orig_dir,
        p3b1_dir=p3b1_dir,
        client_dir=client_dir,
        day_fetcher=day_fetcher,
        hard_limit_bytes=hard_limit_bytes,
    )
    batch1_actual_bytes = int(precheck["batch1_actual_bytes_verified"])

    username, password, cred_source = load_external_credentials(client_dir)
    if not username or not password:
        raise RuntimeError(f"MOSDAC credentials unavailable in {client_dir / 'config.json'} or environment variables.")
    secrets = [s for s in (username, password) if s]

    ledger_rows: list[dict[str, Any]] = []
    batch2_actual_bytes = 0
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
        dest_path = batch2_dir / cat_fn

        # Remove incomplete unreadable file if present on disk
        if dest_path.exists():
            try:
                if dest_path.stat().st_size > 0:
                    with h5py.File(dest_path, "r") as _:
                        pass
                else:
                    dest_path.unlink(missing_ok=True)
            except Exception:
                logger.warning("Removing unreadable partial Batch 2 HDF5: %s", dest_path.name)
                dest_path.unlink(missing_ok=True)

        dl_status = ""
        err_detail = ""
        attempts_used = 0
        retry_events: list[str] = []
        actual_bytes = 0

        if halted:
            dl_status = f"SKIPPED_AFTER_{halt_reason}"
            err_detail = f"Download halted prior to {seq_id}: {halt_reason}"
        elif batch1_actual_bytes + batch2_actual_bytes + est_bytes > hard_limit_bytes:
            halted = True
            halt_reason = "BUDGET_GUARD_STOP"
            dl_status = "STOPPED_BUDGET_GUARD"
            err_detail = (
                f"Stopping before {seq_id}: B1({batch1_actual_bytes}) + B2({batch2_actual_bytes}) + est({est_bytes}) > {hard_limit_bytes}"
            )
        elif dest_path.exists() and dest_path.stat().st_size > 0:
            dl_status = "ALREADY_PRESENT"
            attempts_used = 0
            actual_bytes = dest_path.stat().st_size
            batch2_actual_bytes += actual_bytes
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
                batch2_actual_bytes += actual_bytes
                if batch1_actual_bytes + batch2_actual_bytes > hard_limit_bytes:
                    halted = True
                    halt_reason = "HARD_5GB_LIMIT_EXCEEDED"
                    err_detail = f"Combined bytes {batch1_actual_bytes + batch2_actual_bytes} > {hard_limit_bytes}"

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
        combined_cum_bytes = batch1_actual_bytes + batch2_actual_bytes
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
                "batch2_cumulative_actual_bytes": batch2_actual_bytes,
                "combined_b1_b2_cumulative_bytes": combined_cum_bytes,
                "combined_b1_b2_cumulative_gb": round(combined_cum_bytes / BYTES_PER_GB, 4),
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
        raw_pilot_dir=batch2_dir,
        skip_user_input=False,
    )

    after_snap = snapshot_batch1_and_metadata(batch1_dir=batch1_dir, orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    protected_intact = before_snap == after_snap

    b2_df = pd.DataFrame(ledger_rows)
    OUT_BATCH2_LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    b2_df.to_csv(OUT_BATCH2_LEDGER_CSV, index=False)
    _write_sha256_manifest(ledger_rows, OUT_BATCH2_SHA256_TXT)

    # Build separate cumulative additional raw-data ledger (Batch 1 + Batch 2, leaving Batch 1 CSV untouched)
    b1_df = pd.read_csv(batch1_ledger_csv)
    b1_part = pd.DataFrame(
        {
            "acquisition_batch": "BATCH_1_MISSING_CLASSES",
            "academic_seq_id": b1_df["academic_seq_id"],
            "imd_source_record_id": b1_df["imd_source_record_id"],
            "cyclone_id": b1_df["cyclone_id"],
            "classification_label": b1_df["classification_label"],
            "satellite_platform": b1_df["satellite_platform"],
            "mosdac_metaid": b1_df["mosdac_metaid"].astype(str),
            "archive_granule_id": b1_df["archive_granule_id"],
            "relative_path": b1_df["relative_path"],
            "download_status": b1_df["download_status"],
            "validation_status": b1_df["validation_status"],
            "estimated_file_size_bytes": b1_df["estimated_file_size_bytes"],
            "actual_file_size_bytes": b1_df["actual_file_size_bytes"],
            "sha256": b1_df["sha256"],
        }
    )
    b2_part = pd.DataFrame(
        {
            "acquisition_batch": "BATCH_2_RARE_AND_BASIN",
            "academic_seq_id": b2_df["academic_seq_id"],
            "imd_source_record_id": b2_df["imd_source_record_id"],
            "cyclone_id": b2_df["cyclone_id"],
            "classification_label": b2_df["classification_label"],
            "satellite_platform": b2_df["satellite_platform"],
            "mosdac_metaid": b2_df["mosdac_metaid"].astype(str),
            "archive_granule_id": b2_df["archive_granule_id"],
            "relative_path": b2_df["relative_path"],
            "download_status": b2_df["download_status"],
            "validation_status": b2_df["validation_status"],
            "estimated_file_size_bytes": b2_df["estimated_file_size_bytes"],
            "actual_file_size_bytes": b2_df["actual_file_size_bytes"],
            "sha256": b2_df["sha256"],
        }
    )
    cum_df = pd.concat([b1_part, b2_part], ignore_index=True)
    cum_df["cumulative_actual_bytes"] = cum_df["actual_file_size_bytes"].cumsum()
    cum_df["cumulative_actual_gb"] = (cum_df["cumulative_actual_bytes"] / BYTES_PER_GB).round(4)
    cum_df["cumulative_actual_gib"] = (cum_df["cumulative_actual_bytes"] / BYTES_PER_GIB).round(4)
    cum_df["remaining_5gb_budget_bytes"] = hard_limit_bytes - cum_df["cumulative_actual_bytes"]
    cum_df.to_csv(OUT_CUMULATIVE_LEDGER_CSV, index=False)

    succ_dl = int(b2_df["download_status"].isin({"DOWNLOADED", "ALREADY_PRESENT"}).sum())
    fail_dl = int(len(b2_df) - succ_dl)
    val_pass = int((b2_df["validation_status"] == "VALIDATED_PASS").sum())
    val_fail = int(len(b2_df) - val_pass)
    combined_actual_bytes = batch1_actual_bytes + batch2_actual_bytes
    rem_budget = hard_limit_bytes - combined_actual_bytes
    est_b2_bytes = int(b2_df["estimated_file_size_bytes"].sum())
    est_vs_act_diff = batch2_actual_bytes - est_b2_bytes

    summary_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH2_CONTROLLED_DOWNLOAD",
        "authorization_boundary": {
            "batch": "BATCH_2_RARE_AND_BASIN",
            "authorized_targets": 12,
            "unique_cyclones": int(b2_df["cyclone_id"].nunique()),
            "batch3_downloaded": False,
            "acad10_acad31_auto_resolved": False,
            "hard_limit_bytes": hard_limit_bytes,
            "credential_source": cred_source,
            "output_directory": batch2_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix(),
        },
        "pre_download_checks": precheck,
        "execution_results": {
            "total_authorized": int(len(b2_df)),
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
            "batch1_actual_bytes": batch1_actual_bytes,
            "batch1_actual_gb": round(batch1_actual_bytes / BYTES_PER_GB, 4),
            "batch2_estimated_bytes": est_b2_bytes,
            "batch2_actual_bytes": batch2_actual_bytes,
            "batch2_actual_gb": round(batch2_actual_bytes / BYTES_PER_GB, 4),
            "batch2_actual_gib": round(batch2_actual_bytes / BYTES_PER_GIB, 4),
            "batch2_actual_minus_estimated_bytes": est_vs_act_diff,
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
            "batch1_15_and_pilot_20_and_csvs_unchanged": protected_intact,
        },
    }
    OUT_BATCH2_SUMMARY_JSON.write_text(json.dumps(summary_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Write Batch 2 Download Report Markdown
    dl_lines = [
        "# CycloneAI — Phase 3B.3 Batch 2 Controlled Acquisition Report",
        "",
        f"**Execution Timestamp:** `{now_utc}`",
        f"**Authorized Scope:** `12` catalog-confirmed granules from `BATCH_2_RARE_AND_BASIN` (`SCS=7`, `ESCS+=5`; `8` cyclones; `11 INSAT-3D` + `1 INSAT-3DR` Policy A `-15m`).",
        f"**Client & Output Directory:** `{client_dir}` (`mdapi.py`) -> `{batch2_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix()}`",
        "",
        "## 1. Pre-Download Audit & Execution Summary",
        f"- **OpenSearch Non-Truncation Check:** `{precheck['opensearch_days_checked']}` UTC dates checked, `{precheck['opensearch_truncated_count']}` truncated (`PASS`).",
        f"- **Batch 1 Disk/Ledger Verification:** `15/15` intact (`{batch1_actual_bytes:,} B`).",
        f"- **Downloads Succeeded / Failed:** **`{succ_dl}` / `{fail_dl}`** (total retries: `{total_retries}`).",
        f"- **Post-Download HDF5 Validation Passed / Failed:** **`{val_pass}` / `{val_fail}`**.",
        "",
        "## 2. Cumulative Additional Raw-Data Storage Accounting (Excludes 20 Pre-Existing Pilot Files)",
        f"- **Batch 1 Actual:** `{batch1_actual_bytes:,} bytes` (`{summary_doc['storage_ledger']['batch1_actual_gb']} GB`)",
        f"- **Batch 2 Actual vs Estimate:** **`{batch2_actual_bytes:,} bytes`** (**`{summary_doc['storage_ledger']['batch2_actual_gb']} GB`** / **`{summary_doc['storage_ledger']['batch2_actual_gib']} GiB`**) vs estimate `{est_b2_bytes:,} B` (`diff = {est_vs_act_diff:+,} B`).",
        f"- **Combined Batch 1 + Batch 2 Additional Usage:** **`{combined_actual_bytes:,} bytes`** (**`{summary_doc['storage_ledger']['combined_additional_gb']} GB`** / **`{summary_doc['storage_ledger']['combined_additional_gib']} GiB`**).",
        f"- **Remaining Budget Under 5,000,000,000 B Ceiling:** **`{rem_budget:,} bytes`** (**`{summary_doc['storage_ledger']['remaining_5gb_budget_gb']} GB`** / **`{summary_doc['storage_ledger']['remaining_5gb_budget_gib']} GiB`**).",
        "",
        "## 3. Batch 2 Granule Ledger ([phase3b3_batch2_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch2_download_ledger.csv))",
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
            "- Stopped cleanly after Batch 2 download and HDF5 validation (`Batch 3` NOT downloaded, `ACAD_10`/`ACAD_31` untouched, Batch 2 cropping NOT started, zero model training).",
        ]
    )
    OUT_BATCH2_REPORT_MD.write_text("\n".join(dl_lines) + "\n", encoding="utf-8")

    # Write Batch 2 Integrity Report Markdown
    int_lines = [
        "# CycloneAI — Phase 3B.3 Batch 2 Integrity & Validation Report",
        "",
        f"**Verification Timestamp:** `{now_utc}`",
        "",
        "## 1. Protected Baseline Preservation",
        f"- **Files Audited (20 pre-existing pilots + 15 Batch 1 HDF5s + 3 protected CSVs = `{len(before_snap)}`):** **`{protected_intact}`** byte-for-byte unchanged.",
        "",
        "## 2. Batch 2 HDF5 Structure, LUT, Timestamp & SHA256 Verification",
        f"- **Validated Pass:** **`{val_pass} / {len(ledger_rows)}`** (verified `Satellite_Name`, `Processing_Level=L1C`, `IMG_TIR1/TIR2/WV`, `IMG_*_TEMP` LUTs in Kelvin, nominal UTC match, and crop feasibility).",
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
    OUT_BATCH2_INTEGRITY_MD.write_text("\n".join(int_lines) + "\n", encoding="utf-8")

    logger.info(
        "Batch 2 complete: downloaded=%d/%d, validated=%d/%d, batch2=%.4f GB, combined=%.4f GB, remaining=%.4f GB",
        succ_dl,
        len(ledger_rows),
        val_pass,
        len(ledger_rows),
        summary_doc["storage_ledger"]["batch2_actual_gb"],
        summary_doc["storage_ledger"]["combined_additional_gb"],
        summary_doc["storage_ledger"]["remaining_5gb_budget_gb"],
    )
    return summary_doc


if __name__ == "__main__":
    run_batch2_controlled_download()
