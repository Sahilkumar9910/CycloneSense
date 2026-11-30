"""Build the Phase 3B.1 controlled pilot download queue and validation manifest (no downloads)."""

from __future__ import annotations

import datetime as dt
import json
import logging
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("build_phase3b1_queue")

MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
SAMPLE_CSV = Path("reports/mosdac/phase3a_sample_targets.csv")
RESULTS_CSV = Path("reports/mosdac/phase3a_availability_results.csv")
QUEUE_CSV = Path("reports/mosdac/phase3b1_download_queue.csv")
PHASE3B1_MANIFEST_CSV = Path("data/interim/mosdac_phase3b1_manifest.csv")
RAW_PILOT_DIR = Path("data/raw/mosdac/phase3b_pilot")

MOSDAC_JSON_URL = "https://mosdac.gov.in/apios/datasets.json"

# 4 unambiguous named INSAT-3D sample targets (spanning BOB+AS, 2016-2023, CS/SCS/ESCS/SUCS, zero pilot overlap)
SELECTED_INSAT3D_IDS = [
    "bt_row_4520",  # 2016_01 ROANU (BOB, CS, middle)
    "bt_row_5397",  # 2019_07 KYAAR (AS, SUCS, early)
    "bt_row_5808",  # 2021_02 Tauktae (AS, ESCS, middle, cross-midnight UTC)
    "bt_row_6134",  # 2023_08 MIDHILI (BOB, SCS, late)
]

# All 4 INSAT-3DR Phase 3A.1 targets (Policy C: retain both -15m and +15m candidates)
SELECTED_INSAT3DR_IDS = [
    "bt_row_6207",  # 2024_09 UNKNOWN (AS, D, early)
    "bt_row_6214",  # 2024_11 DANA (BOB, SCS, middle)
    "bt_row_6380",  # 2025_12 UNKNOWN (AS, D, middle)
    "bt_row_6477",  # 2025_15 Ditwah (BOB, CS, middle)
]


def query_mosdac_json_window(
    dataset_id: str, target_dt_utc: dt.datetime, tolerance_minutes: int = 30
) -> list[dict[str, Any]]:
    """Query MOSDAC OpenSearch JSON feed across date bounds covering target ± tolerance."""
    win_start = target_dt_utc - dt.timedelta(minutes=tolerance_minutes)
    win_end = target_dt_utc + dt.timedelta(minutes=tolerance_minutes)
    params = urllib.parse.urlencode(
        {
            "datasetId": dataset_id,
            "startTime": win_start.strftime("%Y-%m-%d"),
            "endTime": win_end.strftime("%Y-%m-%d"),
            "count": 100,
        }
    )
    url = f"{MOSDAC_JSON_URL}?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "CycloneAI-Phase3B1-Queue/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        payload = json.loads(resp.read().decode("utf-8"))

    within: list[dict[str, Any]] = []
    for ent in payload.get("entries", []):
        upd = ent.get("updated")
        if not upd:
            continue
        ent_dt = pd.to_datetime(upd, utc=True).to_pydatetime()
        signed_off = round((ent_dt - target_dt_utc).total_seconds() / 60.0, 3)
        abs_off = abs(signed_off)
        if abs_off <= float(tolerance_minutes):
            within.append(
                {
                    "identifier": str(ent["identifier"]).strip(),
                    "metaid": str(ent.get("id", "")).strip(),
                    "updated_iso": str(upd).strip(),
                    "catalog_timestamp_utc": ent_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "catalog_scan_window_utc": str(ent.get("dcDate", "")).strip(),
                    "uops_url": str(ent.get("enclosureLink", "")).strip(),
                    "signed_offset_minutes": signed_off,
                    "abs_offset_minutes": abs_off,
                }
            )

    within.sort(key=lambda r: (r["abs_offset_minutes"], r["signed_offset_minutes"]))
    return within


def _find_local_candidate_file(raw_dir: Path, catalog_filename: str) -> Path | None:
    """Return existing local B346 or full HDF5 file for a catalog granule, if present."""
    stem = catalog_filename[:-3] if catalog_filename.endswith(".h5") else catalog_filename
    for candidate_name in (f"{stem}_B346.h5", catalog_filename):
        cand_path = raw_dir / candidate_name
        if cand_path.exists() and cand_path.is_file():
            return cand_path
    return None


def build_phase3b1_queue(
    manifest_csv: Path = MANIFEST_CSV,
    sample_csv: Path = SAMPLE_CSV,
    queue_csv: Path = QUEUE_CSV,
    out_manifest_csv: Path = PHASE3B1_MANIFEST_CSV,
    raw_dir: Path = RAW_PILOT_DIR,
) -> pd.DataFrame:
    """Assemble exact 12-granule Phase 3B.1 download queue and validator-compatible manifest."""
    manifest_df = pd.read_csv(manifest_csv)
    sample_df = pd.read_csv(sample_csv)
    sample_ids = set(sample_df["imd_source_record_id"])

    selected_ids = SELECTED_INSAT3D_IDS + SELECTED_INSAT3DR_IDS
    missing_from_sample = [sid for sid in selected_ids if sid not in sample_ids]
    if missing_from_sample:
        raise ValueError(f"Selected IDs not present in sample targets: {missing_from_sample}")

    sub = manifest_df[manifest_df["imd_source_record_id"].isin(selected_ids)].copy()
    order_map = {sid: idx for idx, sid in enumerate(selected_ids)}
    sub["_ord"] = sub["imd_source_record_id"].map(order_map)
    sub = sub.sort_values("_ord").drop(columns=["_ord"]).reset_index(drop=True)

    # Guardrail exclusions: never include MICHAUNG or existing 8 pilot files
    existing_pilot_files = set(
        manifest_df.loc[manifest_df["satellite_filename"].notna(), "satellite_filename"].astype(str)
    )
    if (sub["cyclone_id"] == "2023_09").any() or (sub["matching_status"] == "AMBIGUOUS").any():
        raise ValueError("Excluded MICHAUNG / AMBIGUOUS record leaked into Phase 3B.1 queue.")

    raw_dir.mkdir(parents=True, exist_ok=True)
    queue_rows: list[dict[str, Any]] = []
    val_manifest_rows: list[dict[str, Any]] = []
    q_counter = 1

    for _, row in sub.iterrows():
        rec_id = str(row["imd_source_record_id"])
        cid = str(row["cyclone_id"])
        cname = str(row["cyclone_name"])
        cand_sat = str(row["candidate_satellite"])
        prod_id = str(row["candidate_product_identifier"])
        target_ts = str(row["satellite_target_timestamp_utc"])
        target_dt = pd.to_datetime(target_ts, utc=True).to_pydatetime()

        candidates = query_mosdac_json_window(prod_id, target_dt, tolerance_minutes=30)
        time.sleep(0.2)

        if cand_sat == "INSAT-3D":
            chosen = [c for c in candidates if c["abs_offset_minutes"] == min(x["abs_offset_minutes"] for x in candidates)]
            if len(chosen) != 1:
                raise ValueError(f"Expected 1 unique minimum-offset granule for {rec_id}, found {len(chosen)}")
            policy_rule = "UNAMBIGUOUS_INSAT3D_NEAREST"
            role_pairs = [("primary_nearest", chosen[0])]
        elif cand_sat == "INSAT-3DR":
            minus_list = [c for c in candidates if abs(c["signed_offset_minutes"] - (-15.0)) <= 1e-6]
            plus_list = [c for c in candidates if abs(c["signed_offset_minutes"] - 15.0) <= 1e-6]
            if len(minus_list) != 1 or len(plus_list) != 1:
                raise ValueError(
                    f"Expected exactly one -15m and one +15m granule for INSAT-3DR {rec_id}; "
                    f"got minus={len(minus_list)}, plus={len(plus_list)}"
                )
            policy_rule = "POLICY_C_RETAIN_BOTH_MINUS15_AND_PLUS15"
            role_pairs = [("earlier_minus15", minus_list[0]), ("later_plus15", plus_list[0])]
        else:
            raise ValueError(f"Unsupported candidate satellite {cand_sat}")

        for granule_role, cand in role_pairs:
            cat_fn = cand["identifier"]
            if cat_fn in existing_pilot_files or cat_fn.replace(".h5", "_B346.h5") in existing_pilot_files:
                raise ValueError(f"Queue granule overlaps existing 8 pilot files: {cat_fn}")

            b346_fn = cat_fn[:-3] + "_B346.h5" if cat_fn.endswith(".h5") else f"{cat_fn}_B346.h5"
            local_hit = _find_local_candidate_file(raw_dir, cat_fn)

            queue_rows.append(
                {
                    "queue_id": f"P3B1_{q_counter:02d}",
                    "imd_source_record_id": rec_id,
                    "cyclone_id": cid,
                    "cyclone_name": cname,
                    "year": int(pd.to_datetime(row["imd_timestamp_utc"], utc=True).year),
                    "basin": str(row["basin"]),
                    "imd_grade": str(row["imd_grade"]),
                    "imd_timestamp_utc": str(row["imd_timestamp_utc"]),
                    "satellite_target_timestamp_utc": target_ts,
                    "imd_latitude": float(row["imd_latitude"]),
                    "imd_longitude": float(row["imd_longitude"]),
                    "candidate_satellite": cand_sat,
                    "product_identifier": prod_id,
                    "policy_rule": policy_rule,
                    "granule_role": granule_role,
                    "catalog_filename": cat_fn,
                    "expected_b346_filename": b346_fn,
                    "required_datasets": "TIR1_BT,TIR2_BT,WV_BT",
                    "catalog_timestamp_utc": cand["catalog_timestamp_utc"],
                    "catalog_scan_window_utc": cand["catalog_scan_window_utc"],
                    "signed_offset_minutes": cand["signed_offset_minutes"],
                    "abs_offset_minutes": cand["abs_offset_minutes"],
                    "mosdac_metaid": cand["metaid"],
                    "uops_url": cand["uops_url"],
                    "target_local_dir": str(raw_dir.as_posix()),
                    "local_file_present": local_hit is not None,
                    "actual_local_path": str(local_hit.as_posix()) if local_hit else "",
                }
            )

            # Row formatted for validate_mosdac_batch.py (uses imd_timestamp, latitude, longitude, stage)
            val_manifest_rows.append(
                {
                    "imd_source_record_id": rec_id,
                    "cyclone_id": cid,
                    "name": cname,
                    "imd_timestamp": pd.to_datetime(row["imd_timestamp_utc"], utc=True).strftime(
                        "%Y-%m-%d %H:%M:%S"
                    ),
                    "latitude": float(row["imd_latitude"]),
                    "longitude": float(row["imd_longitude"]),
                    "stage": str(row["imd_grade"]),
                    "requested_platform": cand_sat,
                    "product_identifier": prod_id,
                    "sensor": "IMAGER",
                    "channels_required": "TIR1,TIR2,WV",
                    "expected_filename_pattern": cat_fn,
                    "granule_role": granule_role,
                    "policy_rule": policy_rule,
                    "time_offset_minutes": 30,
                    "acquisition_status": "ACQUIRED_LOCAL" if local_hit else "PENDING_AUTHENTICATED_DOWNLOAD",
                }
            )
            q_counter += 1

    queue_df = pd.DataFrame(queue_rows)
    queue_csv.parent.mkdir(parents=True, exist_ok=True)
    queue_df.to_csv(queue_csv, index=False)

    val_df = pd.DataFrame(val_manifest_rows)
    out_manifest_csv.parent.mkdir(parents=True, exist_ok=True)
    val_df.to_csv(out_manifest_csv, index=False)

    logger.info(
        "Built Phase 3B.1 download queue (%d files: %d INSAT-3D, %d INSAT-3DR) -> %s",
        len(queue_df),
        int((queue_df["candidate_satellite"] == "INSAT-3D").sum()),
        int((queue_df["candidate_satellite"] == "INSAT-3DR").sum()),
        queue_csv,
    )
    return queue_df


def main() -> None:
    df = build_phase3b1_queue()
    print(f"Queued {len(df)} files ({int(df['local_file_present'].sum())} locally present).")


if __name__ == "__main__":
    main()
