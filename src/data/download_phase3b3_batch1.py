"""Controlled Phase 3B.3 Batch 1 downloader & post-download validator (15 authorized granules only)."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

import h5py
import numpy as np
import pandas as pd

from src.data.download_phase3b1_mdapi import (
    DEFAULT_CLIENT_DIR,
    REPO_ROOT,
    _detect_auth_or_approval_error,
    _sanitize_text,
    load_external_credentials,
    write_client_config,
)
from src.data.mosdac_reader import read_kelvin_channel_slice
from src.data.validate_mosdac import DEFAULT_BEST_TRACK, validate_mosdac_file
from src.data.verify_phase3b3_catalog import _fetch_opensearch_day

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("download_phase3b3_batch1")

VERIFICATION_CSV = REPO_ROOT / "reports/mosdac/phase3b3_catalog_verification.csv"
PREFLIGHT_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch1_preflight.json"
MANIFEST_CSV = REPO_ROOT / "data/interim/mosdac_manifest.csv"
BEST_TRACK_CSV = REPO_ROOT / DEFAULT_BEST_TRACK

ORIG_PILOT_DIR = REPO_ROOT / "data/raw/mosdac"
PHASE3B1_PILOT_DIR = REPO_ROOT / "data/raw/mosdac/phase3b_pilot"
BATCH1_RAW_DIR = REPO_ROOT / "data/raw/mosdac/phase3b3_batch1"

OUT_REPORT_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch1_download_report.md"
OUT_LEDGER_CSV = REPO_ROOT / "reports/mosdac/phase3b3_batch1_download_ledger.csv"
OUT_SUMMARY_JSON = REPO_ROOT / "reports/mosdac/phase3b3_batch1_download_summary.json"
OUT_INTEGRITY_MD = REPO_ROOT / "reports/mosdac/phase3b3_batch1_integrity_report.md"
OUT_SHA256_TXT = REPO_ROOT / "reports/mosdac/phase3b3_batch1_sha256.txt"

HARD_BUDGET_BYTES = 5_000_000_000
BYTES_PER_GB = 1e9
BYTES_PER_GIB = float(1024**3)
REQUIRED_CHANNEL_PAIRS = (
    ("TIR1_BT", "IMG_TIR1", "IMG_TIR1_TEMP"),
    ("TIR2_BT", "IMG_TIR2", "IMG_TIR2_TEMP"),
    ("WV_BT", "IMG_WV", "IMG_WV_TEMP"),
)


def compute_file_sha256(filepath: Path) -> str:
    """Compute lowercase hexadecimal SHA256 digest of a file."""
    h = hashlib.sha256()
    with filepath.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def snapshot_baseline_files(
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
) -> dict[str, dict[str, Any]]:
    """Snapshot file sizes and SHA256 digests for pre-existing 8 original + 12 Phase 3B.1 HDF5 files."""
    snap: dict[str, dict[str, Any]] = {}
    for label, dpath in (("original_8", orig_dir), ("phase3b1_12", p3b1_dir)):
        if not dpath.exists():
            continue
        for p in sorted(dpath.glob("*.h5")):
            if p.is_file():
                snap[p.as_posix()] = {
                    "group": label,
                    "filename": p.name,
                    "size_bytes": p.stat().st_size,
                    "sha256": compute_file_sha256(p),
                }
    return snap


def verify_opensearch_no_truncation(
    auth_df: pd.DataFrame,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
) -> list[dict[str, Any]]:
    """Re-verify every authorized target's UTC calendar day OpenSearch feed has totalResults <= returned entries."""
    checked_days: dict[tuple[str, str], dict[str, Any]] = {}
    audit_rows: list[dict[str, Any]] = []
    for _, row in auth_df.iterrows():
        prod = str(row["product_identifier"])
        t_imd = pd.to_datetime(str(row["imd_timestamp_utc"]), utc=True)
        t_cat = pd.to_datetime(str(row["actual_catalog_timestamp_utc"]), utc=True)
        dates = sorted({t_imd.strftime("%Y-%m-%d"), t_cat.strftime("%Y-%m-%d")})
        for d_str in dates:
            key = (prod, d_str)
            if key not in checked_days:
                res = day_fetcher(prod, d_str)
                if not res.get("ok"):
                    raise RuntimeError(f"OpenSearch non-truncation precheck failed for {key}: {res.get('error')}")
                ret_n = len(res.get("entries", []))
                tot_n = int(res.get("total_results", ret_n))
                if tot_n > ret_n:
                    raise RuntimeError(
                        f"OpenSearch day feed truncated for {key}: totalResults={tot_n} > returned={ret_n}"
                    )
                checked_days[key] = {
                    "dataset_id": prod,
                    "date_utc": d_str,
                    "returned_entries": ret_n,
                    "total_results": tot_n,
                    "truncated": False,
                }
                audit_rows.append(checked_days[key])
    return audit_rows


def run_batch1_preflight_checks(
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_dir: Path = BATCH1_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    client_dir: Path = DEFAULT_CLIENT_DIR,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run all 6 mandatory pre-download checks; raise immediately if any authorization gate fails."""
    if not (client_dir / "mdapi.py").exists():
        raise FileNotFoundError(f"External mdapi.py not found at {client_dir / 'mdapi.py'}")
    if REPO_ROOT in client_dir.resolve().parents or client_dir.resolve() == REPO_ROOT.resolve():
        raise ValueError(f"External mdapi client must reside outside repository: {client_dir}")
    if batch1_dir.resolve() in {orig_dir.resolve(), p3b1_dir.resolve()}:
        raise ValueError(f"Batch 1 output directory must be isolated: {batch1_dir}")

    ver_df = pd.read_csv(verification_csv)
    pre_doc = json.loads(preflight_json.read_text(encoding="utf-8"))

    # Check 6: Confirm ACAD_10 remains AMBIGUOUS_CANDIDATE and excluded
    acad10 = ver_df[ver_df["academic_seq_id"] == "ACAD_10"]
    if len(acad10) != 1 or str(acad10.iloc[0]["matching_status"]) != "AMBIGUOUS_CANDIDATE":
        raise ValueError("Mandatory precheck failed: ACAD_10 must remain unresolved (AMBIGUOUS_CANDIDATE).")

    # Check 2 & 3: Reconcile 15 authorized Batch 1 rows across CSV and JSON
    b1_csv = ver_df[
        (ver_df["acquisition_batch"] == "BATCH_1_MISSING_CLASSES")
        & (ver_df["matching_status"] == "CATALOG_AVAILABLE")
    ].copy()
    json_confirmed = pre_doc["batch_1_preflight"]["confirmed_targets"]

    if len(b1_csv) != 15 or len(json_confirmed) != 15:
        raise ValueError(f"Expected 15 confirmed Batch 1 rows in CSV ({len(b1_csv)}) and JSON ({len(json_confirmed)}).")
    if "ACAD_10" in set(b1_csv["academic_seq_id"]) or "bt_row_5643" in set(b1_csv["imd_source_record_id"]):
        raise ValueError("Mandatory precheck failed: excluded ACAD_10 / bt_row_5643 found in download queue.")

    csv_map = {str(r["academic_seq_id"]): r for _, r in b1_csv.iterrows()}
    json_map = {str(item["academic_seq_id"]): item for item in json_confirmed}
    if set(csv_map.keys()) != set(json_map.keys()):
        raise ValueError("CSV and JSON Batch 1 confirmed target sets disagree.")
    for seq_id, r in csv_map.items():
        j = json_map[seq_id]
        if (
            str(r["imd_source_record_id"]) != str(j["imd_source_record_id"])
            or str(r["archive_granule_id"]) != str(j["archive_granule_id"])
            or str(int(r["mosdac_metaid"])) != str(int(j["mosdac_metaid"]))
        ):
            raise ValueError(f"CSV/JSON field mismatch on {seq_id}.")

    # Check 4: Non-empty granule ID & MetaID, and zero overlap with pilot dirs
    if (b1_csv["archive_granule_id"].astype(str).str.strip() == "").any():
        raise ValueError("Empty archive_granule_id detected in authorized Batch 1 targets.")
    if (b1_csv["mosdac_metaid"].isna() | (b1_csv["mosdac_metaid"].astype(str).str.strip() == "")).any():
        raise ValueError("Empty mosdac_metaid detected in authorized Batch 1 targets.")
    if b1_csv["mosdac_metaid"].nunique() != 15:
        raise ValueError("Expected 15 unique MOSDAC MetaIDs.")

    existing_pilot_names = {p.name for p in orig_dir.glob("*.h5")} | (
        {p.name for p in p3b1_dir.glob("*.h5")} if p3b1_dir.exists() else set()
    )
    overlap = existing_pilot_names.intersection(set(b1_csv["archive_granule_id"].astype(str)))
    if overlap:
        raise ValueError(f"Authorized Batch 1 overlaps pre-existing pilot HDF5 files: {sorted(overlap)}")

    # Check 5: Budget ledger & existing Phase 3B.3 bytes
    batch1_dir.mkdir(parents=True, exist_ok=True)
    current_b1_bytes = sum(p.stat().st_size for p in batch1_dir.glob("*.h5") if p.is_file())
    est_b1_bytes = int(b1_csv["estimated_file_size_bytes"].sum())
    if est_b1_bytes > hard_limit_bytes:
        raise ValueError(f"Estimated Batch 1 bytes ({est_b1_bytes}) exceed 5 GB limit ({hard_limit_bytes}).")

    # Check 1: OpenSearch day queries non-truncated
    trunc_audit = verify_opensearch_no_truncation(b1_csv, day_fetcher=day_fetcher)

    preflight_summary = {
        "authorized_count": len(b1_csv),
        "excluded_acad10_status": str(acad10.iloc[0]["matching_status"]),
        "existing_batch1_bytes_before": current_b1_bytes,
        "estimated_batch1_bytes": est_b1_bytes,
        "remaining_budget_before_bytes": hard_limit_bytes - current_b1_bytes,
        "opensearch_days_checked": len(trunc_audit),
        "opensearch_truncated_count": sum(1 for x in trunc_audit if x["truncated"]),
        "opensearch_day_audit": trunc_audit,
    }
    return b1_csv.sort_values("academic_seq_id").reset_index(drop=True), preflight_summary


def _validation_failure_dict(
    reason: str,
    size_bytes: int = 0,
    sha256_hex: str = "",
) -> dict[str, Any]:
    """Return consistent schema dict for failed/missing HDF5 validations."""
    return {
        "validation_status": "VALIDATION_FAILED",
        "overall_mosdac_check": "FAIL",
        "size_bytes": size_bytes,
        "sha256": sha256_hex,
        "verified_satellite": "",
        "product_type": "",
        "processing_level": "",
        "verified_nominal_utc": "",
        "scan_start_utc": "",
        "scan_end_utc": "",
        "crop_feasible": False,
        "required_channels_and_luts_ok": False,
        "lut_summary": "{}",
        "reason": reason,
    }


def validate_downloaded_hdf5_granule(
    filepath: Path,
    authorized_row: pd.Series,
    best_track_csv: Path = BEST_TRACK_CSV,
    manifest_csv: Path = MANIFEST_CSV,
) -> dict[str, Any]:
    """Independently validate readability, product identity, TIR1/TIR2/WV + LUTs, and timestamp."""
    if not filepath.exists() or not filepath.is_file():
        return _validation_failure_dict("Downloaded file missing on disk.")
    size_bytes = filepath.stat().st_size
    if size_bytes <= 0:
        return _validation_failure_dict("File size is 0 bytes.", size_bytes=0)

    try:
        sha256_hex = compute_file_sha256(filepath)
    except Exception as exc:
        return _validation_failure_dict(f"Checksum failed: {exc}", size_bytes=size_bytes)

    expected_sat = str(authorized_row["satellite_platform"]).strip()
    expected_cat_utc = str(authorized_row["actual_catalog_timestamp_utc"]).strip()
    cyclone_id = str(authorized_row["cyclone_id"]).strip()

    failures: list[str] = []
    lut_checks: dict[str, dict[str, Any]] = {}
    sat_attr = ""
    product_type_attr = ""
    processing_level_attr = ""

    try:
        with h5py.File(filepath, "r") as h5f:
            def _attr_str(val: Any) -> str:
                if isinstance(val, (bytes, np.bytes_)):
                    return val.decode("utf-8", errors="replace").strip()
                if isinstance(val, np.ndarray) and val.size > 0:
                    return _attr_str(val.flat[0])
                return str(val).strip()

            sat_attr = _attr_str(h5f.attrs.get("Satellite_Name", ""))
            product_type_attr = _attr_str(h5f.attrs.get("Product_Type", ""))
            processing_level_attr = _attr_str(h5f.attrs.get("Processing_Level", ""))

            if sat_attr != expected_sat:
                failures.append(f"Satellite mismatch: HDF5='{sat_attr}' vs expected='{expected_sat}'")
            if processing_level_attr != "L1C":
                failures.append(f"Unexpected Processing_Level='{processing_level_attr}'")

            for canon, raw_ds, lut_ds in REQUIRED_CHANNEL_PAIRS:
                if raw_ds not in h5f or lut_ds not in h5f:
                    failures.append(f"Missing {raw_ds}/{lut_ds}")
                    continue
                lut_arr = np.asarray(h5f[lut_ds][:], dtype=np.float32)
                finite_lut = lut_arr[np.isfinite(lut_arr) & (lut_arr > 0) & (lut_arr < 500)]
                if finite_lut.size == 0:
                    failures.append(f"Empty/invalid calibration LUT {lut_ds}")
                    continue
                # Verify calibrated Kelvin slice conversion cleanly without double-calibration
                bt_slice, out_fill = read_kelvin_channel_slice(
                    h5f, canon, y_slice=slice(0, 64), x_slice=slice(0, 64)
                )
                valid_px = bt_slice[bt_slice != out_fill]
                lut_checks[canon] = {
                    "raw_dataset": raw_ds,
                    "lut_dataset": lut_ds,
                    "raw_shape": list(h5f[raw_ds].shape),
                    "lut_len": int(lut_arr.shape[0]),
                    "lut_min_k": round(float(finite_lut.min()), 2),
                    "lut_max_k": round(float(finite_lut.max()), 2),
                    "sample_valid_px": int(valid_px.size),
                }
    except Exception as exc:
        return _validation_failure_dict(
            f"h5py inspection/LUT error: {exc}",
            size_bytes=size_bytes,
            sha256_hex=sha256_hex,
        )

    # Comprehensive structural, CF geolocation & cyclone-specific best-track readiness check
    vres = validate_mosdac_file(
        filepath=filepath,
        best_track_csv=best_track_csv,
        manifest_csv=manifest_csv,
        cyclone_id=cyclone_id,
        tolerance_minutes=30,
    )
    overall = str(vres.get("overall_status", "FAIL"))
    st = vres.get("scan_timing", {})
    nom_utc = str(st.get("nominal_observation_utc", "")).strip()
    scan_start = str(st.get("scan_start_utc", "")).strip()
    scan_end = str(st.get("scan_end_utc", "")).strip()

    if nom_utc != expected_cat_utc:
        failures.append(f"Nominal UTC mismatch: HDF5='{nom_utc}' vs catalog='{expected_cat_utc}'")
    if overall == "FAIL":
        fail_msgs = [c["detail"] for c in vres.get("checks", []) if c["status"] == "FAIL"]
        failures.append(f"validate_mosdac_file FAIL: {'; '.join(fail_msgs)}")
    crop_ok = bool(vres.get("crop_readiness", {}).get("crop_feasible", False))
    if not crop_ok:
        failures.append(f"Crop not feasible: {vres.get('crop_readiness', {}).get('reason', '')}")

    val_status = "VALIDATED_PASS" if not failures else "VALIDATION_FAILED"
    return {
        "validation_status": val_status,
        "overall_mosdac_check": overall,
        "size_bytes": size_bytes,
        "sha256": sha256_hex,
        "verified_satellite": sat_attr,
        "product_type": product_type_attr,
        "processing_level": processing_level_attr,
        "verified_nominal_utc": nom_utc,
        "scan_start_utc": scan_start,
        "scan_end_utc": scan_end,
        "crop_feasible": crop_ok,
        "required_channels_and_luts_ok": len(lut_checks) == 3,
        "lut_summary": json.dumps(lut_checks),
        "reason": "; ".join(failures),
    }


def _write_sha256_manifest(rows: list[dict[str, Any]], out_path: Path) -> None:
    lines = [
        "# CycloneAI Phase 3B.3 Batch 1 Raw HDF5 SHA256 Checksums",
        "# Format: <sha256> *<relative_path>",
    ]
    for r in rows:
        if r.get("sha256"):
            lines.append(f"{r['sha256']} *{r['relative_path']}")
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_batch1_controlled_download(
    client_dir: Path = DEFAULT_CLIENT_DIR,
    verification_csv: Path = VERIFICATION_CSV,
    preflight_json: Path = PREFLIGHT_JSON,
    batch1_dir: Path = BATCH1_RAW_DIR,
    orig_dir: Path = ORIG_PILOT_DIR,
    p3b1_dir: Path = PHASE3B1_PILOT_DIR,
    best_track_csv: Path = BEST_TRACK_CSV,
    manifest_csv: Path = MANIFEST_CSV,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
    python_executable: str = sys.executable,
) -> dict[str, Any]:
    """Execute mandatory prechecks, sequential mdapi.py download of 15 Batch 1 granules, and strict validation."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    # Baseline integrity snapshot BEFORE touching anything
    baseline_before = snapshot_baseline_files(orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    if len(baseline_before) != 20:
        raise ValueError(f"Expected 20 baseline pilot HDF5 files (8 original + 12 Phase 3B.1), found {len(baseline_before)}.")

    # Mandatory pre-download checks
    auth_df, precheck = run_batch1_preflight_checks(
        verification_csv=verification_csv,
        preflight_json=preflight_json,
        batch1_dir=batch1_dir,
        orig_dir=orig_dir,
        p3b1_dir=p3b1_dir,
        client_dir=client_dir,
        day_fetcher=day_fetcher,
        hard_limit_bytes=hard_limit_bytes,
    )

    username, password, cred_source = load_external_credentials(client_dir)
    if not username or not password:
        raise RuntimeError(f"MOSDAC credentials unavailable in {client_dir / 'config.json'} or environment variables.")
    secrets = [s for s in (username, password) if s]

    ledger_rows: list[dict[str, Any]] = []
    cumulative_actual_bytes = 0
    auth_verified = False
    halted = False
    halt_reason = ""

    for _, row in auth_df.iterrows():
        seq_id = str(row["academic_seq_id"])
        rid = str(row["imd_source_record_id"])
        cid = str(row["cyclone_id"])
        gid = str(int(row["mosdac_metaid"]))
        prod = str(row["product_identifier"])
        cat_fn = str(row["archive_granule_id"])
        est_bytes = int(row["estimated_file_size_bytes"])
        dest_path = batch1_dir / cat_fn

        dl_status = ""
        err_detail = ""
        actual_bytes = 0

        if dest_path.exists():
            # Clean any partial/truncated file left by a prior interrupted stream before deciding ALREADY_PRESENT
            try:
                if dest_path.stat().st_size > 0:
                    with h5py.File(dest_path, "r") as _:
                        pass
                else:
                    dest_path.unlink(missing_ok=True)
            except Exception:
                logger.warning("Removing unreadable/truncated partial HDF5 before download: %s", dest_path.name)
                dest_path.unlink(missing_ok=True)

        if halted:
            dl_status = f"SKIPPED_AFTER_{halt_reason}"
            err_detail = f"Download halted prior to {seq_id}: {halt_reason}"
        elif cumulative_actual_bytes + est_bytes > hard_limit_bytes:
            halted = True
            halt_reason = "BUDGET_GUARD_STOP"
            dl_status = "STOPPED_BUDGET_GUARD"
            err_detail = f"Stopping before {seq_id}: {cumulative_actual_bytes} + est {est_bytes} > {hard_limit_bytes}"
        elif dest_path.exists() and dest_path.stat().st_size > 0:
            dl_status = "ALREADY_PRESENT"
            actual_bytes = dest_path.stat().st_size
            cumulative_actual_bytes += actual_bytes
        else:
            for dl_attempt in (1, 2, 3, 4):
                if dl_attempt > 1:
                    time.sleep(2.0)
                write_client_config(
                    client_dir=client_dir,
                    dataset_id=prod,
                    granule_id=gid,
                    raw_pilot_dir=batch1_dir,
                    skip_user_input=auth_verified,
                    username=username,
                    password=password,
                )
                logger.info("Downloading %s (%s, gId=%s, attempt=%d) -> %s", seq_id, cat_fn, gid, dl_attempt, batch1_dir.as_posix())
                proc = subprocess.run(
                    [python_executable, "mdapi.py"],
                    cwd=str(client_dir),
                    input=None if auth_verified else "y\n",
                    capture_output=True,
                    text=True,
                    timeout=600,
                )
                combined_out = _sanitize_text((proc.stdout or "") + "\n" + (proc.stderr or ""), secrets)
                err_code = _detect_auth_or_approval_error(combined_out)

                if err_code in {"AUTH_FAILED", "API_VALIDATION_ERROR", "INTERACTIVE_APPROVAL_OR_UNRELEASED"}:
                    halted = True
                    halt_reason = err_code
                    dl_status = f"FAILED_{err_code}"
                    err_detail = combined_out.strip()[-500:]
                    break
                if proc.returncode != 0 or not dest_path.exists() or dest_path.stat().st_size == 0:
                    dl_status = "DOWNLOAD_FAILED"
                    err_detail = combined_out.strip()[-500:] or f"mdapi returncode={proc.returncode}, file missing"
                    if dl_attempt == 2:
                        break
                    continue
                # Verify HDF5 header readability immediately in case MOSDAC reset the HTTP stream mid-file
                try:
                    with h5py.File(dest_path, "r") as _:
                        pass
                except Exception as exc:
                    logger.warning("Attempt %d for %s yielded unreadable HDF5 (%s); retrying cleanly.", dl_attempt, cat_fn, exc)
                    dest_path.unlink(missing_ok=True)
                    dl_status = "DOWNLOAD_FAILED"
                    err_detail = f"Truncated/unreadable HDF5 stream: {exc}"
                    continue

                auth_verified = True
                actual_bytes = dest_path.stat().st_size
                cumulative_actual_bytes += actual_bytes
                dl_status = "DOWNLOADED"
                err_detail = ""
                if cumulative_actual_bytes > hard_limit_bytes:
                    halted = True
                    halt_reason = "HARD_5GB_LIMIT_EXCEEDED"
                    err_detail = f"Actual cumulative bytes ({cumulative_actual_bytes}) exceeded {hard_limit_bytes}"
                break

        # Mandatory post-download validation (only if file present with >0 bytes)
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
                "download_status": dl_status,
                "validation_status": vinfo["validation_status"],
                "overall_mosdac_check": vinfo["overall_mosdac_check"],
                "estimated_file_size_bytes": est_bytes,
                "actual_file_size_bytes": actual_bytes,
                "actual_file_size_mb": round(actual_bytes / 1e6, 2),
                "cumulative_actual_bytes": cumulative_actual_bytes,
                "cumulative_actual_gb": round(cumulative_actual_bytes / BYTES_PER_GB, 4),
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
        raw_pilot_dir=batch1_dir,
        skip_user_input=False,
    )

    # Baseline integrity snapshot AFTER downloads
    baseline_after = snapshot_baseline_files(orig_dir=orig_dir, p3b1_dir=p3b1_dir)
    baseline_intact = baseline_before == baseline_after

    ledger_df = pd.DataFrame(ledger_rows)
    OUT_LEDGER_CSV.parent.mkdir(parents=True, exist_ok=True)
    ledger_df.to_csv(OUT_LEDGER_CSV, index=False)
    _write_sha256_manifest(ledger_rows, OUT_SHA256_TXT)

    succ_dl = int(ledger_df["download_status"].isin({"DOWNLOADED", "ALREADY_PRESENT"}).sum())
    fail_dl = int(len(ledger_df) - succ_dl)
    val_pass = int((ledger_df["validation_status"] == "VALIDATED_PASS").sum())
    val_fail = int(len(ledger_df) - val_pass)
    rem_budget = hard_limit_bytes - cumulative_actual_bytes

    summary_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH1_CONTROLLED_DOWNLOAD",
        "authorization_boundary": {
            "batch": "BATCH_1_MISSING_CLASSES",
            "authorized_targets": 15,
            "excluded_targets": ["ACAD_10 (bt_row_5643, AMBIGUOUS_CANDIDATE)"],
            "batch2_batch3_downloaded": False,
            "hard_limit_bytes": hard_limit_bytes,
            "credential_source": cred_source,
            "output_directory": batch1_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix(),
        },
        "pre_download_checks": precheck,
        "execution_results": {
            "total_authorized": int(len(ledger_df)),
            "successful_downloads": succ_dl,
            "failed_or_skipped_downloads": fail_dl,
            "validated_pass": val_pass,
            "validated_fail_or_unvalidated": val_fail,
            "halted": halted,
            "halt_reason": halt_reason or "NONE",
        },
        "storage_ledger": {
            "estimated_15_bytes": int(ledger_df["estimated_file_size_bytes"].sum()),
            "actual_total_bytes": cumulative_actual_bytes,
            "actual_total_gb": round(cumulative_actual_bytes / BYTES_PER_GB, 4),
            "actual_total_gib": round(cumulative_actual_bytes / BYTES_PER_GIB, 4),
            "remaining_5gb_budget_bytes": rem_budget,
            "remaining_5gb_budget_gb": round(rem_budget / BYTES_PER_GB, 4),
            "remaining_5gb_budget_gib": round(rem_budget / BYTES_PER_GIB, 4),
            "within_hard_5gb_limit": cumulative_actual_bytes <= hard_limit_bytes,
        },
        "baseline_integrity": {
            "pre_existing_files_checked": len(baseline_before),
            "original_8_plus_phase3b1_12_unchanged": baseline_intact,
        },
    }
    OUT_SUMMARY_JSON.write_text(json.dumps(summary_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Download report markdown
    dl_lines = [
        "# CycloneAI — Phase 3B.3 Batch 1 Controlled Download Report",
        "",
        f"**Execution Timestamp:** `{now_utc}`",
        f"**Authorized Scope:** `15` unambiguous `CATALOG_AVAILABLE` granules from `BATCH_1_MISSING_CLASSES` (`ACAD_10` / `bt_row_5643` excluded; Batch 2 & Batch 3 NOT downloaded).",
        f"**Client & Output Directory:** `{client_dir}` (`mdapi.py`) -> `{batch1_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix()}`",
        "",
        "## 1. Pre-Download Gate & Execution Summary",
        f"- **OpenSearch Non-Truncation Check:** `{precheck['opensearch_days_checked']}` UTC dates checked, `{precheck['opensearch_truncated_count']}` truncated (`PASS`).",
        f"- **Downloads Succeeded / Failed:** **`{succ_dl}` / `{fail_dl}`** (of `15` authorized).",
        f"- **Post-Download HDF5 Validation Passed / Failed:** **`{val_pass}` / `{val_fail}`**.",
        f"- **Actual Batch 1 Storage:** **`{cumulative_actual_bytes:,} bytes`** (**`{summary_doc['storage_ledger']['actual_total_gb']} GB`** / **`{summary_doc['storage_ledger']['actual_total_gib']} GiB`**) vs estimate `{precheck['estimated_batch1_bytes']:,} B`.",
        f"- **Remaining 5 GB Project Budget:** **`{rem_budget:,} bytes`** (**`{summary_doc['storage_ledger']['remaining_5gb_budget_gb']} GB`** / **`{summary_doc['storage_ledger']['remaining_5gb_budget_gib']} GiB`**).",
        "",
        "## 2. Downloaded Granule Ledger ([phase3b3_batch1_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch1_download_ledger.csv))",
        "",
        "| Seq | Cyclone | MetaID | Filename | Actual Bytes (MB) | Download | Validation | Nominal UTC |",
        "|---|---|---|---|---:|---|---|---|",
    ]
    for r in ledger_rows:
        dl_lines.append(
            f"| `{r['academic_seq_id']}` | `{r['cyclone_id']} {r['cyclone_name']}` | `{r['mosdac_metaid']}` "
            f"| `{r['archive_granule_id']}` | `{r['actual_file_size_bytes']:,}` (`{r['actual_file_size_mb']} MB`) "
            f"| `{r['download_status']}` | `{r['validation_status']}` | `{r['verified_nominal_utc'] or '-'}` |"
        )
    dl_lines.extend(
        [
            "",
            "---",
            "",
            "## 3. Stop Gate",
            "- Stopped after Batch 1 download and post-download validation (`Batch 2`, `Batch 3`, cropping/training NOT started). Awaiting user review.",
        ]
    )
    OUT_REPORT_MD.write_text("\n".join(dl_lines) + "\n", encoding="utf-8")

    # Integrity report markdown
    int_lines = [
        "# CycloneAI — Phase 3B.3 Batch 1 Data Integrity & Validation Report",
        "",
        f"**Verification Timestamp:** `{now_utc}`",
        "",
        "## 1. Pre-Existing Baseline Immutability (`8` Original + `12` Phase 3B.1 Files)",
        f"- **Baseline Files Audited (Before & After SHA256 + Size):** `{len(baseline_before)}`",
        f"- **Unchanged Status:** **`{baseline_intact}`** (zero overwrites, zero mutations in `data/raw/mosdac/` and `data/raw/mosdac/phase3b_pilot/`).",
        "",
        "## 2. Post-Download Batch 1 Scientific & Structural Checks",
        f"- **HDF5 Readability + Non-Zero Size + SHA256:** `{val_pass}/{len(ledger_rows)}` verified.",
        "- **Product Identity (`Satellite_Name`, `Processing_Level=L1C`), Required Channels & LUTs (`IMG_TIR1`/`IMG_TIR1_TEMP`, `IMG_TIR2`/`IMG_TIR2_TEMP`, `IMG_WV`/`IMG_WV_TEMP`), and Catalog Timestamp Agreement:** verified per file.",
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
    OUT_INTEGRITY_MD.write_text("\n".join(int_lines) + "\n", encoding="utf-8")

    logger.info(
        "Batch 1 complete: downloaded=%d/%d, validated=%d/%d, actual_bytes=%d (%.4f GB), remaining=%.4f GB",
        succ_dl,
        len(ledger_rows),
        val_pass,
        len(ledger_rows),
        cumulative_actual_bytes,
        summary_doc["storage_ledger"]["actual_total_gb"],
        summary_doc["storage_ledger"]["remaining_5gb_budget_gb"],
    )
    return summary_doc


if __name__ == "__main__":
    run_batch1_controlled_download()
