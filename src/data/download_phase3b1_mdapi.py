"""Controlled Phase 3B.1 downloader wrapping the official outside-repo MOSDAC mdapi.py client."""

from __future__ import annotations

import datetime as dt
import json
import logging
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.validate_mosdac import DEFAULT_BEST_TRACK, validate_mosdac_file

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("download_phase3b1_mdapi")

REPO_ROOT = Path(__file__).resolve().parents[2]
QUEUE_CSV = REPO_ROOT / "reports/mosdac/phase3b1_download_queue.csv"
PHASE3B1_MANIFEST_CSV = REPO_ROOT / "data/interim/mosdac_phase3b1_manifest.csv"
BEST_TRACK_CSV = REPO_ROOT / DEFAULT_BEST_TRACK
RAW_PILOT_DIR = REPO_ROOT / "data/raw/mosdac/phase3b_pilot"
EXISTING_PILOT_RAW_DIR = REPO_ROOT / "data/raw/mosdac"

DOWNLOAD_LOG_CSV = REPO_ROOT / "reports/mosdac/phase3b1_download_log.csv"
ERROR_LOG_FILE = REPO_ROOT / "reports/mosdac/phase3b1_download_errors.log"
SUMMARY_MD = REPO_ROOT / "reports/mosdac/phase3b1_download_summary.md"

DEFAULT_CLIENT_DIR = Path.home() / "mosdac_client"
PLACEHOLDER_VALUES = {"", "your_username", "your_password", "none", "null"}


def _sanitize_text(text: str, secret_values: list[str]) -> str:
    """Redact any credentials or bearer tokens before writing logs or markdown."""
    cleaned = text
    for secret in secret_values:
        if secret and len(secret) >= 2:
            cleaned = cleaned.replace(secret, "[REDACTED]")
    cleaned = re.sub(r"Hello\s+[^\s!]+!", "Hello [REDACTED]!", cleaned)
    cleaned = re.sub(r"Goodbye\s+[^\s!]+!", "Goodbye [REDACTED]!", cleaned)
    cleaned = re.sub(r"(Bearer\s+)[A-Za-z0-9._\-]+", r"\1[REDACTED]", cleaned)
    return cleaned


def load_external_credentials(client_dir: Path = DEFAULT_CLIENT_DIR) -> tuple[str | None, str | None, str]:
    """Read MOSDAC credentials strictly from external env vars or outside-repo config.json."""
    env_user = os.environ.get("MOSDAC_USERNAME", "").strip()
    env_pass = os.environ.get("MOSDAC_PASSWORD", "").strip()
    if env_user.lower() not in PLACEHOLDER_VALUES and env_pass.lower() not in PLACEHOLDER_VALUES:
        return env_user, env_pass, "environment_variables"

    cfg_path = client_dir / "config.json"
    if cfg_path.exists():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        creds = cfg.get("user_credentials", {})
        cfg_user = str(creds.get("username/email", "")).strip()
        cfg_pass = str(creds.get("password", "")).strip()
        if cfg_user.lower() not in PLACEHOLDER_VALUES and cfg_pass.lower() not in PLACEHOLDER_VALUES:
            return cfg_user, cfg_pass, "external_config_json"

    return None, None, "unavailable"


def validate_preflight(
    queue_csv: Path = QUEUE_CSV,
    manifest_csv: Path = PHASE3B1_MANIFEST_CSV,
    raw_pilot_dir: Path = RAW_PILOT_DIR,
    existing_raw_dir: Path = EXISTING_PILOT_RAW_DIR,
    client_dir: Path = DEFAULT_CLIENT_DIR,
) -> pd.DataFrame:
    """Run all safety checks before touching network endpoints or config.json."""
    if not (client_dir / "mdapi.py").exists():
        raise FileNotFoundError(f"Official mdapi.py not found outside repo at {client_dir / 'mdapi.py'}")
    if REPO_ROOT in client_dir.resolve().parents or client_dir.resolve() == REPO_ROOT.resolve():
        raise ValueError(f"Official client directory must stay outside repository: {client_dir}")
    if raw_pilot_dir.resolve() == existing_raw_dir.resolve():
        raise ValueError("Target directory must be isolated from existing data/raw/mosdac/ pilot directory.")

    raw_pilot_dir.mkdir(parents=True, exist_ok=True)
    queue_df = pd.read_csv(queue_csv)
    manifest_df = pd.read_csv(manifest_csv)
    if len(queue_df) != 12:
        raise ValueError(f"Expected 12 queued files in {queue_csv}, found {len(queue_df)}.")
    if queue_df["mosdac_metaid"].nunique() != 12:
        raise ValueError("Expected 12 unique mosdac_metaid values in download queue.")
    if len(manifest_df) != 12:
        raise ValueError(f"Expected 12 rows in validator manifest {manifest_csv}, found {len(manifest_df)}.")

    existing_files = {p.name for p in existing_raw_dir.glob("*.h5")} if existing_raw_dir.exists() else set()
    overlap = existing_files.intersection(set(queue_df["catalog_filename"].astype(str)))
    if overlap:
        raise ValueError(f"Queue overlaps existing 8 pilot files: {sorted(overlap)}")
    return queue_df


def write_client_config(
    client_dir: Path,
    dataset_id: str,
    granule_id: str,
    raw_pilot_dir: Path,
    skip_user_input: bool,
    username: str | None = None,
    password: str | None = None,
) -> Path:
    """Update external config.json while preserving required official structure and external error logs."""
    cfg_path = client_dir / "config.json"
    existing_cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
    existing_creds = existing_cfg.get("user_credentials", {})

    final_user = username if username is not None else existing_creds.get("username/email", "your_username")
    final_pass = password if password is not None else existing_creds.get("password", "your_password")

    ext_error_dir = client_dir / "error_logs"
    ext_error_dir.mkdir(parents=True, exist_ok=True)

    payload = {
        "user_credentials": {
            "username/email": final_user,
            "password": final_pass,
        },
        "search_parameters": {
            "datasetId": dataset_id,
            "startTime": "",
            "endTime": "",
            "count": "100",
            "boundingBox": "",
            "gId": str(granule_id),
        },
        "download_settings": {
            "download_path": raw_pilot_dir.resolve().as_posix(),
            "organize_by_date": False,
            "skip_user_input": bool(skip_user_input),
            "generate_error_logs": True,
            "error_logs_dir": ext_error_dir.resolve().as_posix(),
        },
    }
    cfg_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return cfg_path


def _find_downloaded_file(raw_pilot_dir: Path, catalog_filename: str) -> Path | None:
    stem = catalog_filename[:-3] if catalog_filename.endswith(".h5") else catalog_filename
    for name in (catalog_filename, f"{stem}_B346.h5"):
        cand = raw_pilot_dir / name
        if cand.exists() and cand.is_file():
            return cand
    return None


def _detect_auth_or_approval_error(output: str) -> str | None:
    low = output.lower()
    if any(tok in low for tok in ("invalid username", "invalid credentials", "status 401", "authentication failure", "invalid token")):
        return "AUTH_FAILED"
    if "not yet released" in low or "not_released" in low:
        return "INTERACTIVE_APPROVAL_OR_UNRELEASED"
    if "validation error" in low or "status 400" in low:
        return "API_VALIDATION_ERROR"
    if "503" in low or "service unavailable" in low:
        return "MOSDAC_SERVICE_UNAVAILABLE"
    return None


def run_controlled_download(
    client_dir: Path = DEFAULT_CLIENT_DIR,
    queue_csv: Path = QUEUE_CSV,
    manifest_csv: Path = PHASE3B1_MANIFEST_CSV,
    best_track_csv: Path = BEST_TRACK_CSV,
    raw_pilot_dir: Path = RAW_PILOT_DIR,
    out_log_csv: Path = DOWNLOAD_LOG_CSV,
    out_error_log: Path = ERROR_LOG_FILE,
    out_summary_md: Path = SUMMARY_MD,
    python_executable: str = sys.executable,
) -> dict[str, Any]:
    """Execute or prepare the 12-granule controlled mdapi.py download with strict safety & HDF5 checks."""
    queue_df = validate_preflight(
        queue_csv=queue_csv,
        manifest_csv=manifest_csv,
        raw_pilot_dir=raw_pilot_dir,
        client_dir=client_dir,
    )
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    username, password, cred_source = load_external_credentials(client_dir)
    secrets = [s for s in (username, password) if s]

    error_lines: list[str] = [
        f"[{now_utc}] Phase 3B.1 mdapi runner initialized. External client={client_dir}",
        f"[{now_utc}] Preflight passed: 12 unique granules queued; isolated output={raw_pilot_dir.as_posix()}",
    ]

    # Always prepare external config.json cleanly for first queued item before checking auth
    first = queue_df.iloc[0]
    write_client_config(
        client_dir=client_dir,
        dataset_id=str(first["product_identifier"]),
        granule_id=str(first["mosdac_metaid"]),
        raw_pilot_dir=raw_pilot_dir,
        skip_user_input=False,
        username=username,
        password=password,
    )

    log_rows: list[dict[str, Any]] = []
    auth_halted = False
    halt_reason = ""

    if not username or not password:
        auth_halted = True
        halt_reason = "MISSING_CREDENTIALS"
        msg = (
            "MOSDAC credentials unavailable (MOSDAC_USERNAME/MOSDAC_PASSWORD unset and external "
            f"{client_dir / 'config.json'} contains placeholder credentials). Stopped BEFORE authentication."
        )
        error_lines.append(f"[{now_utc}] STOP_PRE_AUTH: {msg}")
        for _, r in queue_df.iterrows():
            existing_local = _find_downloaded_file(raw_pilot_dir, str(r["catalog_filename"]))
            log_rows.append(
                {
                    "queue_id": r["queue_id"],
                    "mosdac_metaid": r["mosdac_metaid"],
                    "imd_source_record_id": r["imd_source_record_id"],
                    "cyclone_id": r["cyclone_id"],
                    "product_identifier": r["product_identifier"],
                    "catalog_filename": r["catalog_filename"],
                    "actual_filename": existing_local.name if existing_local else "",
                    "local_file_exists": existing_local is not None,
                    "file_size_bytes": existing_local.stat().st_size if existing_local else 0,
                    "download_status": "ALREADY_PRESENT" if existing_local else "STOPPED_MISSING_CREDENTIALS",
                    "hdf5_validation_status": "NOT_VALIDATED",
                    "required_channels_present": "",
                    "verified_satellite": "",
                    "verified_nominal_utc": "",
                    "scan_start_utc": "",
                    "scan_end_utc": "",
                    "error_detail": msg if existing_local is None else "",
                }
            )
    else:
        auth_verified = False
        for _, r in queue_df.iterrows():
            qid = str(r["queue_id"])
            gid = str(r["mosdac_metaid"])
            prod = str(r["product_identifier"])
            cat_fn = str(r["catalog_filename"])
            existing_local = _find_downloaded_file(raw_pilot_dir, cat_fn)

            dl_status = ""
            err_detail = ""

            if existing_local is not None and existing_local.stat().st_size > 0:
                dl_status = "ALREADY_PRESENT"
                target_file = existing_local
            elif auth_halted:
                dl_status = f"SKIPPED_AFTER_{halt_reason}"
                target_file = None
                err_detail = f"Not attempted because previous step halted: {halt_reason}"
            else:
                # Enable skip_user_input only after first request authenticates cleanly; pass "y\n" for 1st item
                write_client_config(
                    client_dir=client_dir,
                    dataset_id=prod,
                    granule_id=gid,
                    raw_pilot_dir=raw_pilot_dir,
                    skip_user_input=auth_verified,
                    username=username,
                    password=password,
                )
                logger.info("Requesting %s (datasetId=%s, gId=%s) via official mdapi.py", qid, prod, gid)
                proc = subprocess.run(
                    [python_executable, "mdapi.py"],
                    cwd=str(client_dir),
                    input=None if auth_verified else "y\n",
                    capture_output=True,
                    text=True,
                    timeout=600,
                )
                combined = _sanitize_text((proc.stdout or "") + "\n" + (proc.stderr or ""), secrets)
                err_code = _detect_auth_or_approval_error(combined)
                target_file = _find_downloaded_file(raw_pilot_dir, cat_fn)

                if err_code in {"AUTH_FAILED", "API_VALIDATION_ERROR", "INTERACTIVE_APPROVAL_OR_UNRELEASED"}:
                    auth_halted = True
                    halt_reason = err_code
                    dl_status = f"FAILED_{err_code}"
                    err_detail = combined.strip()[-500:]
                    error_lines.append(f"[{now_utc}] {qid} gId={gid} HALT ({err_code}): {err_detail}")
                elif proc.returncode != 0 or target_file is None or target_file.stat().st_size == 0:
                    dl_status = "DOWNLOAD_FAILED"
                    err_detail = combined.strip()[-500:] or f"mdapi.py returncode={proc.returncode}, file missing"
                    error_lines.append(f"[{now_utc}] {qid} gId={gid} FAIL: {err_detail}")
                    target_file = None
                else:
                    auth_verified = True
                    dl_status = "DOWNLOADED"

            # Strict post-download HDF5 validation
            val_status = "NOT_VALIDATED"
            ch_str = ""
            sat_name = ""
            nom_utc = ""
            s_start = ""
            s_end = ""

            if target_file is not None and target_file.exists() and target_file.stat().st_size > 0:
                vres = validate_mosdac_file(
                    filepath=target_file,
                    best_track_csv=best_track_csv,
                    manifest_csv=manifest_csv,
                    tolerance_minutes=30,
                )
                val_status = str(vres.get("overall_status", "FAIL"))
                vm = vres.get("verified_metadata", {})
                st = vres.get("scan_timing", {})
                sat_name = str(vm.get("satellite_name", ""))
                nom_utc = str(st.get("nominal_observation_utc", ""))
                s_start = str(st.get("scan_start_utc", ""))
                s_end = str(st.get("scan_end_utc", ""))
                ch_list = list(vres.get("crop_readiness", {}).get("channel_crop_checks", {}).keys())
                ch_str = ",".join(ch_list)
                direct_ok = all(ch in ch_list for ch in ("TIR1_BT", "TIR2_BT", "WV_BT"))
                full_ok = all(ch in ch_list for ch in ("IMG_TIR1", "IMG_TIR2", "IMG_WV"))
                req_ok = direct_ok or full_ok
                if not req_ok and val_status != "FAIL":
                    val_status = "FAIL"
                    err_detail = f"{err_detail}; Missing required BT channels (found {ch_str})".strip("; ")

            log_rows.append(
                {
                    "queue_id": qid,
                    "mosdac_metaid": gid,
                    "imd_source_record_id": r["imd_source_record_id"],
                    "cyclone_id": r["cyclone_id"],
                    "product_identifier": prod,
                    "catalog_filename": cat_fn,
                    "actual_filename": target_file.name if target_file else "",
                    "local_file_exists": bool(target_file and target_file.exists()),
                    "file_size_bytes": target_file.stat().st_size if (target_file and target_file.exists()) else 0,
                    "download_status": dl_status,
                    "hdf5_validation_status": val_status,
                    "required_channels_present": ch_str,
                    "verified_satellite": sat_name,
                    "verified_nominal_utc": nom_utc,
                    "scan_start_utc": s_start,
                    "scan_end_utc": s_end,
                    "error_detail": err_detail,
                }
            )

        # Reset skip_user_input back to false when batch finishes
        write_client_config(
            client_dir=client_dir,
            dataset_id=str(first["product_identifier"]),
            granule_id=str(first["mosdac_metaid"]),
            raw_pilot_dir=raw_pilot_dir,
            skip_user_input=False,
        )

    log_df = pd.DataFrame(log_rows)
    out_log_csv.parent.mkdir(parents=True, exist_ok=True)
    log_df.to_csv(out_log_csv, index=False)

    out_error_log.parent.mkdir(parents=True, exist_ok=True)
    out_error_log.write_text("\n".join(error_lines) + "\n", encoding="utf-8")

    queued = int(len(log_df))
    downloaded = int(log_df["local_file_exists"].sum())
    failed = int(log_df["download_status"].astype(str).str.startswith(("FAILED_", "DOWNLOAD_FAILED")).sum())
    validated = int(log_df["hdf5_validation_status"].isin({"PASS", "WARNING"}).sum())

    rel_dl_dir = (
        raw_pilot_dir.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        if raw_pilot_dir.resolve().is_relative_to(REPO_ROOT.resolve())
        else raw_pilot_dir.as_posix()
    )
    summary_lines = [
        "# CycloneAI — Phase 3B.1 Official `mdapi.py` Download Summary",
        "",
        f"- **Timestamp (UTC):** {now_utc}",
        f"- **Official Client Location:** `{client_dir}` (unmodified `mdapi.py` outside repository)",
        f"- **Credential Source:** `{cred_source}`",
        f"- **Download Directory:** `{rel_dl_dir}`",
        f"- **B346 Support Note:** Official `mdapi.py` downloads full 6-band archive HDF5 granules (`*_V01R00.h5`); it does not support `_B346` band subsetting, and full granules are never renamed to `_B346`.",
        f"- **Queued Granules:** `{queued}`",
        f"- **Locally Present / Downloaded:** `{downloaded}`",
        f"- **Failed:** `{failed}`",
        f"- **Passed HDF5 Validation (`TIR1_BT`, `TIR2_BT`, `WV_BT`):** `{validated}`",
        f"- **Halt Status:** `{halt_reason if auth_halted else 'COMPLETED'}`",
        "",
        "| Queue ID | Granule ID | Product | Download Status | Actual Filename | Size (bytes) | HDF5 Validation |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, lr in log_df.iterrows():
        summary_lines.append(
            f"| `{lr['queue_id']}` | `{lr['mosdac_metaid']}` | `{lr['product_identifier']}` | "
            f"`{lr['download_status']}` | `{lr['actual_filename'] or '—'}` | "
            f"`{lr['file_size_bytes']}` | `{lr['hdf5_validation_status']}` |"
        )

    out_summary_md.parent.mkdir(parents=True, exist_ok=True)
    out_summary_md.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")

    return {
        "queued": queued,
        "downloaded": downloaded,
        "failed": failed,
        "validated": validated,
        "auth_halted": auth_halted,
        "halt_reason": halt_reason,
        "credential_source": cred_source,
    }


def main() -> None:
    res = run_controlled_download()
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
