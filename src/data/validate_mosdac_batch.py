"""Batch validation CLI for all MOSDAC HDF5 files against the pilot manifest."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

from src.data.validate_mosdac import (
    DEFAULT_BEST_TRACK,
    DEFAULT_INVENTORY_CSV,
    DEFAULT_PILOT_MANIFEST,
    load_unique_manifest_targets,
    upsert_inventory_rows,
    validate_mosdac_file,
    validation_result_to_inventory_row,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("validate_mosdac_batch")

DEFAULT_RAW_DIR = Path("data/raw/mosdac")
DEFAULT_BATCH_JSON = Path("reports/mosdac/batch_validation_summary.json")
DEFAULT_BATCH_MD = Path("reports/mosdac/batch_validation_report.md")


def run_batch_validation(
    raw_dir: Path = DEFAULT_RAW_DIR,
    manifest_csv: Path = DEFAULT_PILOT_MANIFEST,
    best_track_csv: Path = DEFAULT_BEST_TRACK,
    out_json: Path = DEFAULT_BATCH_JSON,
    out_md: Path = DEFAULT_BATCH_MD,
    inventory_csv: Path = DEFAULT_INVENTORY_CSV,
    tolerance_minutes: int | None = None,
) -> dict[str, Any]:
    """Discover all .h5 files in raw_dir, validate each independently, reconcile manifest, and report."""
    manifest_targets = load_unique_manifest_targets(manifest_csv)
    h5_files = sorted(raw_dir.glob("*.h5")) if raw_dir.exists() else []

    per_file_results: list[dict[str, Any]] = []
    inventory_rows: list[dict[str, Any]] = []

    # Map unique (cyclone_id, imd_timestamp_utc) -> list of matched file summaries
    target_matches: dict[tuple[str, str], list[dict[str, Any]]] = {}
    unmatched_or_ambiguous_files: list[dict[str, Any]] = []

    for h5_path in h5_files:
        logger.info("Validating file: %s", h5_path)
        try:
            res = validate_mosdac_file(
                filepath=h5_path,
                best_track_csv=best_track_csv,
                manifest_csv=manifest_csv,
                cyclone_id=None,
                tolerance_minutes=tolerance_minutes,
            )
        except Exception as exc:
            logger.exception("Unexpected error validating %s", h5_path)
            res = {
                "overall_status": "FAIL",
                "file_info": {
                    "filename": h5_path.name,
                    "path": str(h5_path.as_posix()),
                    "size_bytes": h5_path.stat().st_size if h5_path.exists() else 0,
                },
                "verified_metadata": {},
                "inferred_metadata": {},
                "scan_timing": {},
                "manifest_match": {
                    "match_status": "UNMATCHED",
                    "matched_target": None,
                    "candidate_matches": [],
                    "detail": f"Batch validation exception: {exc}",
                },
                "imd_match": None,
                "crop_readiness": {"crop_feasible": False, "reason": str(exc)},
                "checks": [
                    {
                        "check": "batch_execution",
                        "status": "FAIL",
                        "detail": f"Unhandled exception: {exc}",
                        "metrics": {},
                    }
                ],
            }

        per_file_results.append(res)
        inventory_rows.append(validation_result_to_inventory_row(res))

        m_match = res.get("manifest_match", {})
        if m_match.get("match_status") == "MATCHED" and m_match.get("matched_target"):
            mt = m_match["matched_target"]
            key = (mt["cyclone_id"], mt["imd_timestamp_utc"])
            target_matches.setdefault(key, []).append(
                {
                    "filename": res["file_info"]["filename"],
                    "overall_status": res["overall_status"],
                    "nominal_utc": res.get("scan_timing", {}).get("nominal_observation_utc"),
                    "scan_duration_minutes": res.get("scan_timing", {}).get("scan_duration_minutes"),
                    "time_difference_minutes": mt["time_difference_minutes"],
                    "crop_feasible": res.get("crop_readiness", {}).get("crop_feasible", False),
                }
            )
        else:
            unmatched_or_ambiguous_files.append(
                {
                    "filename": res["file_info"]["filename"],
                    "overall_status": res["overall_status"],
                    "match_status": m_match.get("match_status", "UNMATCHED"),
                    "detail": m_match.get("detail", "No match details."),
                }
            )

    if inventory_rows:
        inv_df = upsert_inventory_rows(inventory_rows, inventory_csv)
        inventory_total_rows = int(len(inv_df))
    else:
        inventory_total_rows = 0

    # Reconcile every target timestamp in pilot manifest (never mark missing files as validated!)
    manifest_coverage: list[dict[str, Any]] = []
    counts_by_manifest_status = {"VALIDATED": 0, "FAILED_VALIDATION": 0, "MISSING": 0}

    for _, row in manifest_targets.iterrows():
        cid = str(row["cyclone_id"])
        ts_utc = row["imd_timestamp_dt"].strftime("%Y-%m-%d %H:%M:%S UTC")
        matched_files = target_matches.get((cid, ts_utc), [])

        if not matched_files:
            cov_status = "MISSING"
        elif any(mf["overall_status"] in {"PASS", "WARNING"} for mf in matched_files):
            cov_status = "VALIDATED"
        else:
            cov_status = "FAILED_VALIDATION"

        counts_by_manifest_status[cov_status] += 1
        manifest_coverage.append(
            {
                "cyclone_id": cid,
                "name": str(row["name"]) if "name" in row else "UNKNOWN",
                "imd_timestamp_utc": ts_utc,
                "latitude": float(row["latitude"]),
                "longitude": float(row["longitude"]),
                "stage": str(row["stage"]) if "stage" in row else None,
                "expected_filename_pattern": (
                    str(row["expected_filename_pattern"])
                    if "expected_filename_pattern" in row
                    else None
                ),
                "pilot_status": cov_status,
                "matched_files": matched_files,
            }
        )

    total_targets = len(manifest_coverage)
    validated_targets = counts_by_manifest_status["VALIDATED"]
    pilot_complete = total_targets > 0 and validated_targets == total_targets

    summary: dict[str, Any] = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "raw_directory": str(raw_dir.as_posix()),
        "manifest_path": str(manifest_csv.as_posix()),
        "best_track_path": str(best_track_csv.as_posix()),
        "inventory_csv_path": str(inventory_csv.as_posix()),
        "inventory_total_records": inventory_total_rows,
        "discovered_hdf5_count": len(h5_files),
        "discovered_hdf5_files": [p.name for p in h5_files],
        "pilot_total_targets": total_targets,
        "pilot_validated_targets": validated_targets,
        "pilot_failed_targets": counts_by_manifest_status["FAILED_VALIDATION"],
        "pilot_missing_targets": counts_by_manifest_status["MISSING"],
        "pilot_complete": pilot_complete,
        "file_status_counts": {
            "PASS": sum(1 for r in per_file_results if r["overall_status"] == "PASS"),
            "WARNING": sum(1 for r in per_file_results if r["overall_status"] == "WARNING"),
            "FAIL": sum(1 for r in per_file_results if r["overall_status"] == "FAIL"),
        },
        "unmatched_or_ambiguous_files": unmatched_or_ambiguous_files,
        "manifest_coverage": manifest_coverage,
        "per_file_results": per_file_results,
    }

    out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    _write_batch_markdown_report(summary, out_md)
    logger.info(
        "Batch validation complete: %d/%d pilot targets validated (%d missing), pilot_complete=%s",
        validated_targets,
        total_targets,
        counts_by_manifest_status["MISSING"],
        pilot_complete,
    )
    return summary


def _write_batch_markdown_report(summary: dict[str, Any], out_md: Path) -> None:
    """Write human-readable consolidated batch validation report."""
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = [
        "# MOSDAC Pilot Batch Validation Report",
        "",
        f"- **Generated (UTC):** {summary['generated_at_utc']}",
        f"- **Raw Satellite Directory:** `{summary['raw_directory']}`",
        f"- **Pilot Manifest:** `{summary['manifest_path']}`",
        f"- **Inventory CSV:** `{summary['inventory_csv_path']}` (`{summary['inventory_total_records']}` total records)",
        f"- **Discovered HDF5 Files:** `{summary['discovered_hdf5_count']}`",
        f"- **Pilot Completeness:** **`{summary['pilot_validated_targets']} / {summary['pilot_total_targets']}`** validated "
        f"(`{summary['pilot_missing_targets']}` missing, `{summary['pilot_failed_targets']}` failed) — "
        f"**Pilot Complete: `{summary['pilot_complete']}`**",
        "",
        "## 1. Discovered File Validation Results",
        "",
    ]

    if not summary["per_file_results"]:
        lines.append("No `.h5` files were found in the raw MOSDAC directory.")
    else:
        lines.extend(
            [
                "| Filename | Status | Matched Cyclone | Nominal UTC | Scan Window (UTC) | Scan Duration | Channels | Crop Ready |",
                "|---|---|---|---|---|---|---|---|",
            ]
        )
        for res in summary["per_file_results"]:
            fname = res["file_info"]["filename"]
            status = res["overall_status"]
            mm = res.get("manifest_match", {})
            mt = mm.get("matched_target") or {}
            cid = mt.get("cyclone_id") or mm.get("match_status", "UNMATCHED")
            cname = mt.get("name", "")
            cyclone_label = f"{cid} ({cname})" if cname else str(cid)
            st = res.get("scan_timing", {})
            nom = st.get("nominal_observation_utc") or "N/A"
            scan_win = (
                f"{st.get('scan_start_utc')} -> {st.get('scan_end_utc')}"
                if st.get("scan_start_utc") and st.get("scan_end_utc")
                else "N/A"
            )
            dur = (
                f"{st['scan_duration_minutes']} min"
                if st.get("scan_duration_minutes") is not None
                else "N/A"
            )
            ch_list = list(res.get("crop_readiness", {}).get("channel_crop_checks", {}).keys())
            ch_str = ", ".join(ch_list) if ch_list else "N/A"
            crop_ok = res.get("crop_readiness", {}).get("crop_feasible", False)
            lines.append(
                f"| `{fname}` | **{status}** | {cyclone_label} | {nom} | {scan_win} | {dur} | {ch_str} | `{crop_ok}` |"
            )

    lines.extend(
        [
            "",
            "## 2. Scan Duration & Matching Methodology Note",
            "- Nominal timestamp matching continues to use the documented **`±30`-minute** tolerance against `imd_timestamp`.",
            "- Physical satellite scans span finite durations (e.g., `~26.85 min` from `00:00:07` to `00:26:58 UTC` on `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`). Nominal timestamp and physical scan window are recorded separately for future spatial-temporal alignment.",
            "",
            "## 3. Pilot Manifest Coverage (8 Target Observations)",
            "",
            "| Cyclone ID | Name | IMD Target UTC | Lat / Lon | Stage | Pilot Status | Matched File(s) |",
            "|---|---|---|---|---|---|---|",
        ]
    )

    for item in summary["manifest_coverage"]:
        files_str = (
            ", ".join(f"`{m['filename']}` ({m['overall_status']})" for m in item["matched_files"])
            if item["matched_files"]
            else "—"
        )
        lines.append(
            f"| `{item['cyclone_id']}` | {item['name']} | {item['imd_timestamp_utc']} | "
            f"{item['latitude']}°N, {item['longitude']}°E | {item['stage']} | "
            f"**{item['pilot_status']}** | {files_str} |"
        )

    if summary["unmatched_or_ambiguous_files"]:
        lines.extend(["", "## 4. Unmatched or Ambiguous Files"])
        for u in summary["unmatched_or_ambiguous_files"]:
            lines.append(f"- `{u['filename']}` — **{u['match_status']}** ({u['overall_status']}): {u['detail']}")

    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run batch validation on all MOSDAC HDF5 files.")
    parser.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW_DIR)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_PILOT_MANIFEST)
    parser.add_argument("--best-track", type=Path, default=DEFAULT_BEST_TRACK)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_BATCH_JSON)
    parser.add_argument("--out-md", type=Path, default=DEFAULT_BATCH_MD)
    parser.add_argument("--inventory-csv", type=Path, default=DEFAULT_INVENTORY_CSV)
    parser.add_argument("--tolerance-minutes", type=int, default=None)
    args = parser.parse_args()

    summary = run_batch_validation(
        raw_dir=args.raw_dir,
        manifest_csv=args.manifest,
        best_track_csv=args.best_track,
        out_json=args.out_json,
        out_md=args.out_md,
        inventory_csv=args.inventory_csv,
        tolerance_minutes=args.tolerance_minutes,
    )
    print(
        f"Discovered {summary['discovered_hdf5_count']} HDF5 file(s) | "
        f"Pilot validated: {summary['pilot_validated_targets']}/{summary['pilot_total_targets']} | "
        f"Missing: {summary['pilot_missing_targets']} | "
        f"Pilot complete: {summary['pilot_complete']}"
    )


if __name__ == "__main__":
    main()
