"""Phase 3B.3 Pre-Download Public MOSDAC OpenSearch Catalog Verification (Zero Downloads)."""

from __future__ import annotations

import datetime as dt
import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from src.data.build_phase3b1_queue import MOSDAC_JSON_URL

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("verify_phase3b3_catalog")

ACADEMIC_SELECTION_CSV = Path("reports/mosdac/phase3b3_academic_candidate_selection.csv")
PHASE3A_RESULTS_CSV = Path("reports/mosdac/phase3a_availability_results.csv")
MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
STORAGE_BUDGET_JSON = Path("reports/mosdac/phase3b3_storage_budget.json")

OUT_VERIFICATION_CSV = Path("reports/mosdac/phase3b3_catalog_verification.csv")
OUT_BATCH1_PREFLIGHT_JSON = Path("reports/mosdac/phase3b3_batch1_preflight.json")
OUT_BATCH1_PREFLIGHT_MD = Path("reports/mosdac/phase3b3_batch1_preflight_report.md")

HARD_BUDGET_BYTES = 5_000_000_000
SATELLITE_TOLERANCE_MINUTES = 30.0
BYTES_PER_GB = 1e9
BYTES_PER_GIB = float(1024**3)


def _fetch_opensearch_day(
    dataset_id: str,
    date_str: str,
    timeout_sec: int = 30,
    max_retries: int = 3,
) -> dict[str, Any]:
    """Query public MOSDAC OpenSearch JSON feed for a single UTC calendar day with retries."""
    params = urllib.parse.urlencode(
        {
            "datasetId": dataset_id,
            "startTime": date_str,
            "endTime": date_str,
            "count": 100,
        }
    )
    url = f"{MOSDAC_JSON_URL}?{params}"
    last_error = ""
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": "CycloneAI-Phase3B3-Preflight/1.0"})
        try:
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                status_code = int(resp.status)
                payload = json.loads(resp.read().decode("utf-8"))
            entries = payload.get("entries", [])
            total_res = int(payload.get("totalResults", len(entries)) or 0)
            if total_res > len(entries):
                logger.warning("Truncated day feed for %s %s: %d < totalResults=%d", dataset_id, date_str, len(entries), total_res)
            return {
                "ok": True,
                "http_status": status_code,
                "url": url,
                "entries": entries,
                "total_results": total_res,
                "error": "",
            }
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            last_error = f"HTTPError {exc.code}: {body[:200]}"
            if exc.code == 400:
                break
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
        if attempt < max_retries:
            time.sleep(0.8 * attempt)

    return {
        "ok": False,
        "http_status": None,
        "url": url,
        "entries": [],
        "total_results": 0,
        "error": last_error,
    }


def fetch_window_entries_cached(
    dataset_id: str,
    target_dt_utc: dt.datetime,
    cache: dict[tuple[str, str], dict[str, Any]],
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
    tolerance_minutes: float = SATELLITE_TOLERANCE_MINUTES,
) -> dict[str, Any]:
    """Collect deduplicated catalog entries across all UTC dates overlapping target ± tolerance."""
    win_start = target_dt_utc - dt.timedelta(minutes=tolerance_minutes)
    win_end = target_dt_utc + dt.timedelta(minutes=tolerance_minutes)
    dates: list[str] = []
    cur = win_start.date()
    while cur <= win_end.date():
        dates.append(cur.strftime("%Y-%m-%d"))
        cur += dt.timedelta(days=1)

    query_urls: list[str] = []
    errors: list[str] = []
    raw_entries: list[dict[str, Any]] = []
    for d_str in dates:
        key = (dataset_id, d_str)
        if key not in cache:
            cache[key] = day_fetcher(dataset_id, d_str)
            time.sleep(0.15)
        res = cache[key]
        query_urls.append(str(res.get("url", "")))
        if not res.get("ok"):
            errors.append(f"{d_str}: {res.get('error', 'Unknown OpenSearch failure')}")
        else:
            raw_entries.extend(res.get("entries", []))

    if errors and not raw_entries:
        return {
            "ok": False,
            "query_urls": query_urls,
            "error": "; ".join(errors),
            "within": [],
        }

    # Deduplicate identical identifier + updated timestamp records across boundary queries
    seen_keys: set[tuple[str, str]] = set()
    within: list[dict[str, Any]] = []
    for ent in raw_entries:
        upd = ent.get("updated")
        ident = str(ent.get("identifier", "")).strip()
        if not upd or not ident:
            continue
        dedup_k = (ident, str(upd).strip())
        if dedup_k in seen_keys:
            continue
        seen_keys.add(dedup_k)

        ent_dt = pd.to_datetime(upd, utc=True).to_pydatetime()
        signed_off = round((ent_dt - target_dt_utc).total_seconds() / 60.0, 3)
        abs_off = abs(signed_off)
        if abs_off <= tolerance_minutes + 1e-6:
            within.append(
                {
                    "identifier": ident,
                    "metaid": str(ent.get("id", "")).strip(),
                    "updated_iso": str(upd).strip(),
                    "catalog_timestamp_utc": ent_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "catalog_scan_window_utc": str(ent.get("dcDate", "")).strip(),
                    "uops_url": str(ent.get("enclosureLink", "")).strip(),
                    "signed_offset_minutes": signed_off,
                    "abs_offset_minutes": abs_off,
                }
            )

    within.sort(key=lambda r: (r["abs_offset_minutes"], r["signed_offset_minutes"], r["identifier"]))
    return {
        "ok": True,
        "partial_error": "; ".join(errors) if errors else "",
        "query_urls": query_urls,
        "within": within,
    }


def evaluate_policy_a_candidates(
    satellite_platform: str,
    within_entries: list[dict[str, Any]],
) -> dict[str, Any]:
    """Apply strict Policy A & unambiguous nearest matching rules without inventing/merging ties."""
    if not within_entries:
        return {
            "matching_status": "NOT_FOUND_IN_CATALOG",
            "selected": None,
            "competing_candidates": [],
            "excluded_post_target": [],
            "unresolved_reason": "Zero catalog entries returned within T0 ± 30 min window.",
        }

    if satellite_platform == "INSAT-3D":
        min_abs = min(float(e["abs_offset_minutes"]) for e in within_entries)
        tied = [e for e in within_entries if abs(float(e["abs_offset_minutes"]) - min_abs) <= 1e-6]
        if len(tied) > 1:
            comp_names = [e["identifier"] for e in tied]
            return {
                "matching_status": "AMBIGUOUS_CANDIDATE",
                "selected": None,
                "competing_candidates": tied,
                "excluded_post_target": [],
                "unresolved_reason": f"Ambiguous equal-offset INSAT-3D candidates at ±{min_abs} min: {comp_names}",
            }
        return {
            "matching_status": "CATALOG_AVAILABLE",
            "selected": tied[0],
            "competing_candidates": tied,
            "excluded_post_target": [],
            "unresolved_reason": "",
        }

    # INSAT-3DR strict Policy A: must bracket/precede target time (-30 <= offset <= 0, targeting -15m)
    pre_or_bracket = [e for e in within_entries if float(e["signed_offset_minutes"]) <= 0.0 + 1e-6]
    post_target = [e for e in within_entries if float(e["signed_offset_minutes"]) > 0.0 + 1e-6]

    if not pre_or_bracket:
        post_names = [f"{e['identifier']} ({e['signed_offset_minutes']:+.1f}m)" for e in post_target]
        return {
            "matching_status": "NOT_FOUND_IN_CATALOG",
            "selected": None,
            "competing_candidates": [],
            "excluded_post_target": post_target,
            "unresolved_reason": (
                "No INSAT-3DR Policy A pre/bracketing candidate (offset <= 0 min) found in T0 ± 30 min; "
                f"excluded POST_TARGET entries present: {post_names}"
            ),
        }

    # Prefer exact/closest Policy A bracketing slot (-15.0 min if <= -0.1, tie check strictly)
    target_policy_offset = -15.0
    for item in pre_or_bracket:
        item["_dist_to_m15"] = abs(float(item["signed_offset_minutes"]) - target_policy_offset)
    best_dist = min(float(e["_dist_to_m15"]) for e in pre_or_bracket)
    tied = [e for e in pre_or_bracket if abs(float(e["_dist_to_m15"]) - best_dist) <= 1e-6]

    if len(tied) > 1:
        comp_names = [f"{e['identifier']} ({e['signed_offset_minutes']:+.1f}m)" for e in tied]
        return {
            "matching_status": "AMBIGUOUS_CANDIDATE",
            "selected": None,
            "competing_candidates": tied,
            "excluded_post_target": post_target,
            "unresolved_reason": f"Ambiguous multiple INSAT-3DR Policy A candidates near -15 min: {comp_names}",
        }

    winner = dict(tied[0])
    winner.pop("_dist_to_m15", None)
    return {
        "matching_status": "CATALOG_AVAILABLE",
        "selected": winner,
        "competing_candidates": tied,
        "excluded_post_target": post_target,
        "unresolved_reason": "",
    }


def _extract_metaid(text: str) -> str:
    m = re.search(r"metaid=(\d+)", str(text or ""))
    return m.group(1) if m else ""


def verify_academic_catalog(
    selection_csv: Path = ACADEMIC_SELECTION_CSV,
    phase3a_csv: Path = PHASE3A_RESULTS_CSV,
    out_csv: Path = OUT_VERIFICATION_CSV,
    out_batch1_json: Path = OUT_BATCH1_PREFLIGHT_JSON,
    out_batch1_md: Path = OUT_BATCH1_PREFLIGHT_MD,
    day_fetcher: Callable[[str, str], dict[str, Any]] = _fetch_opensearch_day,
) -> dict[str, Any]:
    """Verify all 36 unchecked academic targets via public OpenSearch while preserving the 9 Phase 3A hits."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    sel_df = pd.read_csv(selection_csv)
    p3a_df = pd.read_csv(phase3a_csv)
    p3a_map = {str(r["imd_source_record_id"]): r for _, r in p3a_df.iterrows()}

    cache: dict[tuple[str, str], dict[str, Any]] = {}
    records: list[dict[str, Any]] = []

    preserved_count = 0
    queried_count = 0

    for _, row in sel_df.iterrows():
        rid = str(row["imd_source_record_id"])
        seq_id = str(row["academic_seq_id"])
        sat = str(row["satellite_platform"])
        prod = str(row["product_identifier"])
        t_str = str(row["target_time_utc"])
        t_dt = pd.to_datetime(t_str, utc=True).to_pydatetime()
        nom_str = str(row["nominal_timestamp_utc"])
        planned_off = float(row["planned_offset_minutes"])
        est_bytes = int(row["estimated_file_size_bytes"])
        worst_bytes = int(row["worst_case_max_bytes"])
        batch = str(row["acquisition_batch"])
        prev_status = str(row["catalog_availability_status"])

        if prev_status == "CATALOG_AVAILABLE_VERIFIED" and rid in p3a_map:
            p3a = p3a_map[rid]
            preserved_count += 1
            notes = str(p3a.get("reason_or_notes", ""))
            metaid = _extract_metaid(notes)
            ev_source = str(p3a.get("evidence_source", "Phase 3A MOSDAC OpenSearch Atom"))
            uops_url = f"https://mosdac.gov.in/uops/?metaid={metaid}" if metaid else ""
            records.append(
                {
                    "academic_seq_id": seq_id,
                    "imd_source_record_id": rid,
                    "cyclone_id": str(row["cyclone_id"]),
                    "cyclone_name": str(row["cyclone_name"]),
                    "classification_label": str(row["classification_label"]),
                    "imd_grade_original": str(row["imd_grade_original"]),
                    "acquisition_batch": batch,
                    "imd_timestamp_utc": t_str,
                    "satellite_platform": sat,
                    "product_identifier": prod,
                    "verification_mode": "PRESERVED_PHASE3A",
                    "archive_granule_id": str(p3a["result_filename"]),
                    "mosdac_metaid": metaid,
                    "nominal_timestamp_utc": nom_str,
                    "actual_catalog_timestamp_utc": str(p3a["mosdac_result_timestamp_utc"]),
                    "catalog_scan_window_utc": "",
                    "temporal_offset_minutes": float(p3a["time_offset_minutes"]),
                    "temporal_role": str(row["temporal_role"]),
                    "candidate_selection_policy": str(row["candidate_selection_policy"]),
                    "matching_status": "CATALOG_AVAILABLE",
                    "download_status": "NOT_DOWNLOADED",
                    "validation_status": "NOT_VALIDATED",
                    "estimated_file_size_bytes": est_bytes,
                    "estimated_file_size_mb": round(est_bytes / 1e6, 2),
                    "worst_case_max_bytes": worst_bytes,
                    "catalog_evidence_source": f"Preserved from Phase 3A ({ev_source})",
                    "uops_enclosure_url": uops_url,
                    "excluded_post_target_candidates": "",
                    "unresolved_reason": "",
                    "verification_notes": f"Preserved Phase 3A verified granule. {notes}".strip(),
                }
            )
            continue

        queried_count += 1
        win_res = fetch_window_entries_cached(
            dataset_id=prod,
            target_dt_utc=t_dt,
            cache=cache,
            day_fetcher=day_fetcher,
            tolerance_minutes=SATELLITE_TOLERANCE_MINUTES,
        )
        ev_urls = " | ".join(dict.fromkeys(win_res.get("query_urls", [])))

        if not win_res.get("ok"):
            records.append(
                {
                    "academic_seq_id": seq_id,
                    "imd_source_record_id": rid,
                    "cyclone_id": str(row["cyclone_id"]),
                    "cyclone_name": str(row["cyclone_name"]),
                    "classification_label": str(row["classification_label"]),
                    "imd_grade_original": str(row["imd_grade_original"]),
                    "acquisition_batch": batch,
                    "imd_timestamp_utc": t_str,
                    "satellite_platform": sat,
                    "product_identifier": prod,
                    "verification_mode": "LIVE_OPENSEARCH_PHASE3B3",
                    "archive_granule_id": "",
                    "mosdac_metaid": "",
                    "nominal_timestamp_utc": nom_str,
                    "actual_catalog_timestamp_utc": "",
                    "catalog_scan_window_utc": "",
                    "temporal_offset_minutes": planned_off,
                    "temporal_role": str(row["temporal_role"]),
                    "candidate_selection_policy": str(row["candidate_selection_policy"]),
                    "matching_status": "CATALOG_QUERY_ERROR",
                    "download_status": "NOT_DOWNLOADED",
                    "validation_status": "NOT_VALIDATED",
                    "estimated_file_size_bytes": est_bytes,
                    "estimated_file_size_mb": round(est_bytes / 1e6, 2),
                    "worst_case_max_bytes": worst_bytes,
                    "catalog_evidence_source": f"MOSDAC OpenSearch JSON HTTP ERROR ({ev_urls})",
                    "uops_enclosure_url": "",
                    "excluded_post_target_candidates": "",
                    "unresolved_reason": str(win_res.get("error", "OpenSearch request failed")),
                    "verification_notes": "Network/API error querying MOSDAC OpenSearch; not marked unavailable or downloaded.",
                }
            )
            continue

        within = win_res["within"]
        eval_res = evaluate_policy_a_candidates(sat, within)
        winner = eval_res["selected"]
        excl_post = "; ".join(
            f"{e['identifier']} ({e['signed_offset_minutes']:+.1f}m, id={e['metaid']})"
            for e in eval_res["excluded_post_target"]
        )

        if eval_res["matching_status"] == "CATALOG_AVAILABLE" and winner is not None:
            note_parts = [f"{len(within)} granule(s) in T0 ± 30m window."]
            if excl_post:
                note_parts.append(f"Policy A excluded POST_TARGET (+15m): {excl_post}.")
            if win_res.get("partial_error"):
                note_parts.append(f"Partial date-boundary note: {win_res['partial_error']}")
            note_parts.append("Catalog metadata only — file NOT downloaded or validated.")

            records.append(
                {
                    "academic_seq_id": seq_id,
                    "imd_source_record_id": rid,
                    "cyclone_id": str(row["cyclone_id"]),
                    "cyclone_name": str(row["cyclone_name"]),
                    "classification_label": str(row["classification_label"]),
                    "imd_grade_original": str(row["imd_grade_original"]),
                    "acquisition_batch": batch,
                    "imd_timestamp_utc": t_str,
                    "satellite_platform": sat,
                    "product_identifier": prod,
                    "verification_mode": "LIVE_OPENSEARCH_PHASE3B3",
                    "archive_granule_id": winner["identifier"],
                    "mosdac_metaid": winner["metaid"],
                    "nominal_timestamp_utc": nom_str,
                    "actual_catalog_timestamp_utc": winner["catalog_timestamp_utc"],
                    "catalog_scan_window_utc": winner["catalog_scan_window_utc"],
                    "temporal_offset_minutes": float(winner["signed_offset_minutes"]),
                    "temporal_role": str(row["temporal_role"]),
                    "candidate_selection_policy": str(row["candidate_selection_policy"]),
                    "matching_status": "CATALOG_AVAILABLE",
                    "download_status": "NOT_DOWNLOADED",
                    "validation_status": "NOT_VALIDATED",
                    "estimated_file_size_bytes": est_bytes,
                    "estimated_file_size_mb": round(est_bytes / 1e6, 2),
                    "worst_case_max_bytes": worst_bytes,
                    "catalog_evidence_source": f"MOSDAC OpenSearch JSON HTTP 200 ({ev_urls})",
                    "uops_enclosure_url": winner["uops_url"],
                    "excluded_post_target_candidates": excl_post,
                    "unresolved_reason": "",
                    "verification_notes": " ".join(note_parts),
                }
            )
        else:
            records.append(
                {
                    "academic_seq_id": seq_id,
                    "imd_source_record_id": rid,
                    "cyclone_id": str(row["cyclone_id"]),
                    "cyclone_name": str(row["cyclone_name"]),
                    "classification_label": str(row["classification_label"]),
                    "imd_grade_original": str(row["imd_grade_original"]),
                    "acquisition_batch": batch,
                    "imd_timestamp_utc": t_str,
                    "satellite_platform": sat,
                    "product_identifier": prod,
                    "verification_mode": "LIVE_OPENSEARCH_PHASE3B3",
                    "archive_granule_id": "",
                    "mosdac_metaid": "",
                    "nominal_timestamp_utc": nom_str,
                    "actual_catalog_timestamp_utc": "",
                    "catalog_scan_window_utc": "",
                    "temporal_offset_minutes": planned_off,
                    "temporal_role": str(row["temporal_role"]),
                    "candidate_selection_policy": str(row["candidate_selection_policy"]),
                    "matching_status": eval_res["matching_status"],
                    "download_status": "NOT_DOWNLOADED",
                    "validation_status": "NOT_VALIDATED",
                    "estimated_file_size_bytes": est_bytes,
                    "estimated_file_size_mb": round(est_bytes / 1e6, 2),
                    "worst_case_max_bytes": worst_bytes,
                    "catalog_evidence_source": f"MOSDAC OpenSearch JSON HTTP 200 ({ev_urls})",
                    "uops_enclosure_url": "",
                    "excluded_post_target_candidates": excl_post,
                    "unresolved_reason": eval_res["unresolved_reason"],
                    "verification_notes": f"Unresolved under strict Policy A; NOT auto-substituted. ({len(within)} entries in T0 ± 30m)",
                }
            )

    ver_df = pd.DataFrame(records)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    ver_df.to_csv(out_csv, index=False)

    b1 = ver_df[ver_df["acquisition_batch"] == "BATCH_1_MISSING_CLASSES"].copy()
    b1_confirmed = b1[b1["matching_status"] == "CATALOG_AVAILABLE"]
    b1_not_found = b1[b1["matching_status"] == "NOT_FOUND_IN_CATALOG"]
    b1_ambiguous = b1[b1["matching_status"] == "AMBIGUOUS_CANDIDATE"]
    b1_errors = b1[b1["matching_status"] == "CATALOG_QUERY_ERROR"]

    b1_est_bytes = int(b1["estimated_file_size_bytes"].sum())
    b1_confirmed_bytes = int(b1_confirmed["estimated_file_size_bytes"].sum())
    all_est_bytes = int(ver_df["estimated_file_size_bytes"].sum())
    all_worst_bytes = int(ver_df["worst_case_max_bytes"].sum())

    batch_breakdown = []
    for b_name, grp in ver_df.groupby("acquisition_batch", sort=False):
        batch_breakdown.append(
            {
                "acquisition_batch": str(b_name),
                "total_targets": int(len(grp)),
                "confirmed_catalog_available": int((grp["matching_status"] == "CATALOG_AVAILABLE").sum()),
                "not_found_in_catalog": int((grp["matching_status"] == "NOT_FOUND_IN_CATALOG").sum()),
                "ambiguous_candidate": int((grp["matching_status"] == "AMBIGUOUS_CANDIDATE").sum()),
                "catalog_query_error": int((grp["matching_status"] == "CATALOG_QUERY_ERROR").sum()),
                "estimated_bytes": int(grp["estimated_file_size_bytes"].sum()),
                "estimated_gb": round(float(grp["estimated_file_size_bytes"].sum()) / BYTES_PER_GB, 4),
            }
        )

    preflight_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_BATCH1_PREFLIGHT",
        "policy": {
            "insat3dr_policy": "POLICY_A_PRIMARY_MINUS15",
            "hard_budget_bytes": HARD_BUDGET_BYTES,
            "zero_hdf5_downloads_executed": True,
            "baseline_825_manifest_untouched": True,
        },
        "overall_45_target_verification": {
            "total_targets": int(len(ver_df)),
            "preserved_phase3a_entries": preserved_count,
            "newly_queried_opensearch_entries": queried_count,
            "confirmed_catalog_available": int((ver_df["matching_status"] == "CATALOG_AVAILABLE").sum()),
            "not_found_in_catalog": int((ver_df["matching_status"] == "NOT_FOUND_IN_CATALOG").sum()),
            "ambiguous_candidate": int((ver_df["matching_status"] == "AMBIGUOUS_CANDIDATE").sum()),
            "catalog_query_error": int((ver_df["matching_status"] == "CATALOG_QUERY_ERROR").sum()),
            "all_download_status_not_downloaded": bool((ver_df["download_status"] == "NOT_DOWNLOADED").all()),
            "all_validation_status_not_validated": bool((ver_df["validation_status"] == "NOT_VALIDATED").all()),
            "total_estimated_bytes": all_est_bytes,
            "total_estimated_gb": round(all_est_bytes / BYTES_PER_GB, 4),
            "total_worst_case_gb": round(all_worst_bytes / BYTES_PER_GB, 4),
            "within_5gb_hard_limit": all_est_bytes <= HARD_BUDGET_BYTES and all_worst_bytes <= HARD_BUDGET_BYTES,
        },
        "batch_1_preflight": {
            "batch_name": "BATCH_1_MISSING_CLASSES",
            "total_planned_targets": int(len(b1)),
            "confirmed_count": int(len(b1_confirmed)),
            "unavailable_count": int(len(b1_not_found)),
            "ambiguous_count": int(len(b1_ambiguous)),
            "query_error_count": int(len(b1_errors)),
            "ready_for_download_authorization": (
                len(b1) == 16 and len(b1_confirmed) == len(b1) and b1_confirmed_bytes <= HARD_BUDGET_BYTES
            ),
            "planned_estimated_bytes": b1_est_bytes,
            "planned_estimated_gb": round(b1_est_bytes / BYTES_PER_GB, 4),
            "confirmed_estimated_bytes": b1_confirmed_bytes,
            "confirmed_estimated_gb": round(b1_confirmed_bytes / BYTES_PER_GB, 4),
            "confirmed_estimated_gib": round(b1_confirmed_bytes / BYTES_PER_GIB, 4),
            "class_counts": b1["classification_label"].value_counts().to_dict(),
            "platform_counts": b1["satellite_platform"].value_counts().to_dict(),
            "confirmed_targets": b1_confirmed[
                [
                    "academic_seq_id",
                    "imd_source_record_id",
                    "cyclone_id",
                    "cyclone_name",
                    "classification_label",
                    "satellite_platform",
                    "product_identifier",
                    "archive_granule_id",
                    "mosdac_metaid",
                    "imd_timestamp_utc",
                    "nominal_timestamp_utc",
                    "actual_catalog_timestamp_utc",
                    "temporal_offset_minutes",
                    "estimated_file_size_bytes",
                    "matching_status",
                ]
            ].to_dict(orient="records"),
            "unresolved_targets": b1[b1["matching_status"] != "CATALOG_AVAILABLE"][
                [
                    "academic_seq_id",
                    "imd_source_record_id",
                    "cyclone_id",
                    "imd_timestamp_utc",
                    "product_identifier",
                    "matching_status",
                    "unresolved_reason",
                ]
            ].to_dict(orient="records"),
        },
        "batch_summary": batch_breakdown,
    }

    out_batch1_json.write_text(json.dumps(preflight_doc, indent=2, allow_nan=False), encoding="utf-8")

    # Build concise, accurate Batch 1 Preflight Markdown report
    b1_lines = [
        "# CycloneAI — Phase 3B.3 Batch 1 Pre-Download Archive Verification Report",
        "",
        f"**Verification Timestamp:** `{now_utc}`",
        "**Download Execution:** `NONE` (Public MOSDAC OpenSearch metadata audit only; all `download_status=NOT_DOWNLOADED`, `validation_status=NOT_VALIDATED`).",
        "",
        "---",
        "",
        "## 1. Batch 1 (`BATCH_1_MISSING_CLASSES`) Confirmation Summary",
        f"- **Planned Batch 1 Targets:** `{len(b1)}` (`9 VSCS` + `7 DD`; `13 INSAT-3D` + `3 INSAT-3DR`)",
        f"- **Confirmed (`CATALOG_AVAILABLE`):** **`{len(b1_confirmed)}`** (`{len(b1_confirmed) - (b1['verification_mode'] == 'PRESERVED_PHASE3A').sum()}` newly verified via live OpenSearch + `{(b1['verification_mode'] == 'PRESERVED_PHASE3A').sum()}` preserved from Phase 3A)",
        f"- **Unavailable (`NOT_FOUND_IN_CATALOG`):** **`{len(b1_not_found)}`**",
        f"- **Ambiguous (`AMBIGUOUS_CANDIDATE`):** **`{len(b1_ambiguous)}`**",
        f"- **Query Errors (`CATALOG_QUERY_ERROR`):** **`{len(b1_errors)}`**",
        f"- **Estimated Batch 1 Storage:** **`{round(b1_est_bytes / BYTES_PER_GB, 4)} GB`** (`{round(b1_est_bytes / BYTES_PER_GIB, 4)} GiB`, `{b1_est_bytes:,} B`)",
        f"- **Ready for User Download Authorization:** **`{preflight_doc['batch_1_preflight']['ready_for_download_authorization']}`**",
        "",
        "### Batch 1 Granule Inventory (`16` Targets)",
        "",
        "| Seq | Target ID | Cyclone | Class | Platform | Archive Granule ID | `gId` / MetaID | Offset (m) | Status |",
        "|---|---|---|---|---|---|---|---:|---|",
    ]
    for _, r in b1.iterrows():
        gid = r["mosdac_metaid"] or "-"
        gran = r["archive_granule_id"] or f"(unresolved: {r['unresolved_reason']})"
        b1_lines.append(
            f"| `{r['academic_seq_id']}` | `{r['imd_source_record_id']}` | `{r['cyclone_id']} {r['cyclone_name']}` "
            f"| `{r['classification_label']}` | `{r['satellite_platform']}` | `{gran}` | `{gid}` "
            f"| `{r['temporal_offset_minutes']:+.1f}` | `{r['matching_status']}` |"
        )

    b1_lines.extend(
        [
            "",
            "---",
            "",
            "## 2. Full 45-Target Verification Summary (`9` Preserved + `36` Live Queried)",
            "",
            "| Batch | Total | Confirmed | Unavailable | Ambiguous | Query Errors | Est. Storage (GB) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for b_item in batch_breakdown:
        b1_lines.append(
            f"| `{b_item['acquisition_batch']}` | `{b_item['total_targets']}` | `{b_item['confirmed_catalog_available']}` "
            f"| `{b_item['not_found_in_catalog']}` | `{b_item['ambiguous_candidate']}` | `{b_item['catalog_query_error']}` "
            f"| `{b_item['estimated_gb']}` |"
        )

    unresolved_all = ver_df[ver_df["matching_status"] != "CATALOG_AVAILABLE"]
    b1_lines.extend(["", "---", "", "## 3. Unresolved Targets Across Full 45-Row Queue"])
    if unresolved_all.empty:
        b1_lines.append("- None (`45 / 45` targets confirmed `CATALOG_AVAILABLE` under strict Policy A).")
    else:
        for _, ur in unresolved_all.iterrows():
            b1_lines.append(
                f"- `{ur['academic_seq_id']}` (`{ur['imd_source_record_id']}`, `{ur['acquisition_batch']}`, "
                f"`{ur['cyclone_id']}`, `{ur['imd_timestamp_utc']}`): **{ur['matching_status']}** — {ur['unresolved_reason']}"
            )

    b1_lines.extend(
        [
            "",
            "---",
            "",
            "## 4. Safety & Budget Verification",
            f"- Combined `45`-target expected raw storage: **`{round(all_est_bytes / BYTES_PER_GB, 4)} GB`** (worst-case **`{round(all_worst_bytes / BYTES_PER_GB, 4)} GB`**) vs hard limit `5.0 GB` (`within_5gb_hard_limit={preflight_doc['overall_45_target_verification']['within_5gb_hard_limit']}`).",
            "- Baseline `825`-row manifest, original `8`-file pilot, Phase 3B.1 `12`-file pilot, and `2023_09 MICHAUNG` exclusion remain untouched.",
            "- **Execution Stop Gate:** Zero `mdapi.py` downloads were run. Awaiting explicit user authorization to proceed with downloading Batch 1.",
        ]
    )

    out_batch1_md.write_text("\n".join(b1_lines) + "\n", encoding="utf-8")
    logger.info(
        "Verification complete: %d/%d total confirmed (%d preserved, %d live queried); Batch 1 confirmed=%d/%d.",
        preflight_doc["overall_45_target_verification"]["confirmed_catalog_available"],
        len(ver_df),
        preserved_count,
        queried_count,
        len(b1_confirmed),
        len(b1),
    )
    return preflight_doc


if __name__ == "__main__":
    verify_academic_catalog()
