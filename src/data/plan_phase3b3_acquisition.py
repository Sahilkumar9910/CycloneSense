"""Phase 3B.3: Controlled acquisition planner for the remaining 807 MOSDAC targets (planning only)."""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.build_pilot_dataset_index import CLASS_ORDER, map_imd_grade_to_class

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("plan_phase3b3_acquisition")

MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
BEST_TRACK_CSV = Path("data/processed/best_track.csv")
SPLITS_CSV = Path("data/interim/cycloneai_proposed_group_splits.csv")
PHASE3A_RESULTS_CSV = Path("reports/mosdac/phase3a_availability_results.csv")
PHASE3B1_LOG_CSV = Path("reports/mosdac/phase3b1_download_log.csv")
ORIG_INVENTORY_CSV = Path("reports/mosdac/mosdac_file_inventory.csv")
PHASE3B1_CROPS_DIR = Path("data/processed/mosdac_phase3b_pilot/crops")

OUT_AUDIT_CSV = Path("reports/mosdac/phase3b3_remaining_target_audit.csv")
OUT_BATCH_CSV = Path("reports/mosdac/phase3b3_acquisition_batch_plan.csv")
OUT_STORAGE_JSON = Path("reports/mosdac/phase3b3_storage_estimate.json")

BYTES_PER_GIB = float(1024**3)
BYTES_PER_GB = 1e9


def _measured_size_stats() -> dict[str, Any]:
    """Compute exact measured HDF5 & NPZ file-size statistics from Phase 3B.1 and original pilot."""
    dl_df = pd.read_csv(PHASE3B1_LOG_CSV)
    inv8_df = pd.read_csv(ORIG_INVENTORY_CSV)
    npz_sizes = [p.stat().st_size for p in sorted(PHASE3B1_CROPS_DIR.glob("*.npz"))]

    full_by_prod = {}
    for prod, grp in dl_df.groupby("product_identifier"):
        vals = grp["file_size_bytes"].astype(int)
        full_by_prod[str(prod)] = {
            "sample_count": int(len(vals)),
            "min_bytes": int(vals.min()),
            "mean_bytes": round(float(vals.mean()), 2),
            "max_bytes": int(vals.max()),
            "sum_bytes": int(vals.sum()),
        }

    b346_by_sat = {}
    for sat, grp in inv8_df.groupby("Satellite"):
        vals = grp["File_size_bytes"].astype(int)
        b346_by_sat[str(sat)] = {
            "sample_count": int(len(vals)),
            "min_bytes": int(vals.min()),
            "mean_bytes": round(float(vals.mean()), 2),
            "max_bytes": int(vals.max()),
            "sum_bytes": int(vals.sum()),
        }

    return {
        "full_granule_mdapi_measured": full_by_prod,
        "uops_b346_subset_reference_measured": b346_by_sat,
        "phase3b1_npz_crop_measured": {
            "sample_count": len(npz_sizes),
            "min_bytes": min(npz_sizes),
            "mean_bytes": round(sum(npz_sizes) / len(npz_sizes), 2),
            "max_bytes": max(npz_sizes),
            "sum_bytes": sum(npz_sizes),
        },
    }


def _assign_batches(elig_df: pd.DataFrame, bt_df: pd.DataFrame, p3a_verified_ids: set[str]) -> pd.Series:
    """Assign each of the 807 eligible remaining targets deterministically to BATCH_1..BATCH_4."""
    elig = elig_df.copy()
    elig["dt"] = pd.to_datetime(elig["imd_timestamp_utc"], utc=True)
    elig["cls"] = elig["imd_grade_raw"].map(lambda g: map_imd_grade_to_class(g)[1])
    elig["year"] = elig["dt"].dt.year

    # Precompute exact sequential horizon continuity (+6h, +12h, or +24h future obs within cyclone)
    bt_37_ts: dict[str, set[pd.Timestamp]] = {}
    for cid, grp in bt_df[bt_df["cyclone_id"].isin(elig["cyclone_id"].unique())].groupby("cyclone_id"):
        bt_37_ts[str(cid)] = set(pd.to_datetime(grp["timestamp_utc"], utc=True))

    has_seq: dict[str, bool] = {}
    for _, r in elig.iterrows():
        rid = str(r["imd_source_record_id"])
        cid = str(r["cyclone_id"])
        t0 = r["dt"]
        ts_set = bt_37_ts.get(cid, set())
        has_seq[rid] = any((t0 + pd.Timedelta(hours=h)) in ts_set for h in (6, 12, 24))

    batch_map: dict[str, str] = {}

    # Batch 1: 10 unacquired Phase 3A catalog-verified sample targets + diverse representatives
    # across missing classes (DD, VSCS), INSAT-3DR (including 2024_12, 2025_09, 2025_14), and 2022/2023/2024/2025
    for rid in p3a_verified_ids:
        if rid in set(elig["imd_source_record_id"]):
            batch_map[rid] = "BATCH_1_REPRESENTATIVE"

    # Add 1 representative target per (cls, candidate_satellite) & key year/basin gaps if not already covered
    b1_candidates = elig[~elig["imd_source_record_id"].isin(batch_map)].sort_values(["year", "cyclone_id", "dt"])
    for (cls_name, sat_name), grp in b1_candidates.groupby(["cls", "candidate_satellite"]):
        already_in_b1 = elig[
            elig["imd_source_record_id"].isin(batch_map)
            & (elig["cls"] == cls_name)
            & (elig["candidate_satellite"] == sat_name)
        ]
        # Ensure at least 2 samples per class/satellite (when available) + 2 DD & VSCS representatives
        need = max(0, 2 - len(already_in_b1))
        for _, row in grp.head(need).iterrows():
            batch_map[str(row["imd_source_record_id"])] = "BATCH_1_REPRESENTATIVE"

    # Also ensure one peak/middle obs from key 2024/2025 INSAT-3DR systems not in Phase 3B.1 pilot
    for extra_cid in ("2024_06", "2024_12", "2024_13", "2025_09", "2025_14"):
        if not (elig["imd_source_record_id"].isin(batch_map) & (elig["cyclone_id"] == extra_cid)).any():
            sub = elig[(elig["cyclone_id"] == extra_cid) & (~elig["imd_source_record_id"].isin(batch_map))]
            if not sub.empty:
                mid_row = sub.sort_values("dt").iloc[len(sub) // 2]
                batch_map[str(mid_row["imd_source_record_id"])] = "BATCH_1_REPRESENTATIVE"

    # Batch 2: All remaining minority & missing-in-pilot classes (DD, VSCS, SCS, ESCS+)
    for _, r in elig.iterrows():
        rid = str(r["imd_source_record_id"])
        if rid in batch_map:
            continue
        if r["cls"] in {"DD", "VSCS", "SCS", "ESCS+"}:
            batch_map[rid] = "BATCH_2_MISSING_AND_RARE_CLASSES"

    # Batch 3: Remaining CS / D observations with verified sequential (+6h/+12h/+24h) track continuity
    for _, r in elig.iterrows():
        rid = str(r["imd_source_record_id"])
        if rid in batch_map:
            continue
        if has_seq.get(rid, False):
            batch_map[rid] = "BATCH_3_SEQUENTIAL_FORECASTING"

    # Batch 4: All remaining eligible observations (terminal/short-lived D & CS tails)
    for _, r in elig.iterrows():
        rid = str(r["imd_source_record_id"])
        if rid not in batch_map:
            batch_map[rid] = "BATCH_4_REMAINING_ELIGIBLE"

    return elig["imd_source_record_id"].map(batch_map)


def build_phase3b3_plan(
    out_audit_csv: Path = OUT_AUDIT_CSV,
    out_batch_csv: Path = OUT_BATCH_CSV,
    out_storage_json: Path = OUT_STORAGE_JSON,
) -> dict[str, Any]:
    """Build remaining target queue, batch schedule, and measured storage comparison."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    manifest_df = pd.read_csv(MANIFEST_CSV)
    bt_df = pd.read_csv(BEST_TRACK_CSV)
    splits_df = pd.read_csv(SPLITS_CSV)
    p3a_df = pd.read_csv(PHASE3A_RESULTS_CSV)
    dl_log_df = pd.read_csv(PHASE3B1_LOG_CSV)

    split_by_cid = {str(r["cyclone_id"]): str(r["proposed_split"]) for _, r in splits_df.iterrows()}
    p3a_by_id = {str(r["imd_source_record_id"]): r for _, r in p3a_df.iterrows()}

    orig_pilot_ids = set(
        manifest_df.loc[manifest_df["archive_availability_status"] == "AVAILABLE_VERIFIED", "imd_source_record_id"]
    )
    p3b1_ids = set(dl_log_df["imd_source_record_id"].astype(str))
    michaung_ambig_ids = set(
        manifest_df.loc[manifest_df["matching_status"] == "AMBIGUOUS", "imd_source_record_id"]
    )

    p3a_avail_ids = set(
        p3a_df.loc[p3a_df["final_availability_status"] == "AVAILABLE_VERIFIED", "imd_source_record_id"]
    )

    elig_df = manifest_df[
        ~manifest_df["imd_source_record_id"].isin(orig_pilot_ids | p3b1_ids | michaung_ambig_ids)
    ].copy()
    elig_df["acquisition_batch"] = _assign_batches(elig_df, bt_df, p3a_avail_ids)
    batch_by_rec = {str(r["imd_source_record_id"]): str(r["acquisition_batch"]) for _, r in elig_df.iterrows()}

    unacquired_df = manifest_df[~manifest_df["imd_source_record_id"].isin(orig_pilot_ids | p3b1_ids)].copy()

    queue_rows: list[dict[str, Any]] = []
    for _, row in unacquired_df.iterrows():
        rec_id = str(row["imd_source_record_id"])
        cid = str(row["cyclone_id"])
        target_ts = str(row["imd_timestamp_utc"])
        target_dt = pd.to_datetime(target_ts, utc=True)
        cand_sat = str(row["candidate_satellite"])
        prod_id = str(row["candidate_product_identifier"])
        orig_grade, cls_label, _ = map_imd_grade_to_class(row["imd_grade_raw"])

        is_michaung_ambig = rec_id in michaung_ambig_ids
        p3a_hit = p3a_by_id.get(rec_id)
        if is_michaung_ambig:
            cat_avail = "PENDING_MANUAL_REVIEW"
            req_status = "BLOCKED_IMD_AMBIGUITY"
            ambig_status = "IMD_DUPLICATE_TIMESTAMP_CONFLICT_EXCLUDED"
            batch_name = "EXCLUDED_AMBIGUOUS"
            candidates = [
                {
                    "nominal_dt": None,
                    "offset": None,
                    "role": "UNKNOWN_TEMPORAL_ROLE",
                    "policy_a_selected": False,
                    "policy_c_selected": False,
                    "policy_label": "EXCLUDED_AMBIGUOUS_MICHAUNG",
                }
            ]
        elif cand_sat == "INSAT-3D":
            cat_avail = (
                "CATALOG_AVAILABLE_VERIFIED"
                if (p3a_hit is not None and p3a_hit["final_availability_status"] == "AVAILABLE_VERIFIED")
                else "AVAILABILITY_NOT_CHECKED"
            )
            req_status = "PENDING_PHASE3B_APPROVAL"
            ambig_status = "CLEAR"
            batch_name = batch_by_rec[rec_id]
            candidates = [
                {
                    "nominal_dt": target_dt,
                    "offset": float(p3a_hit["time_offset_minutes"]) if p3a_hit is not None else 0.0,
                    "role": "EXACT_OR_NEAR_TARGET",
                    "policy_a_selected": True,
                    "policy_c_selected": True,
                    "policy_label": "UNAMBIGUOUS_INSAT3D_NEAREST",
                    "verified_fn": str(p3a_hit["result_filename"]) if p3a_hit is not None else "",
                }
            ]
        else:
            cat_avail = "AVAILABILITY_NOT_CHECKED"
            req_status = "PENDING_PHASE3B_APPROVAL"
            ambig_status = "EQUAL_OFFSET_TIE_MANAGED_BY_POLICY"
            batch_name = batch_by_rec[rec_id]
            candidates = [
                {
                    "nominal_dt": target_dt - pd.Timedelta(minutes=15),
                    "offset": -15.0,
                    "role": "BRACKETS_TARGET_TIME",
                    "policy_a_selected": True,
                    "policy_c_selected": True,
                    "policy_label": "POLICY_A_AND_C_PRIMARY_MINUS15",
                    "verified_fn": "",
                },
                {
                    "nominal_dt": target_dt + pd.Timedelta(minutes=15),
                    "offset": 15.0,
                    "role": "POST_TARGET",
                    "policy_a_selected": False,
                    "policy_c_selected": True,
                    "policy_label": "POLICY_C_SENSITIVITY_ONLY_PLUS15",
                    "verified_fn": "",
                },
            ]

        for c in candidates:
            nom_str = c["nominal_dt"].strftime("%Y-%m-%d %H:%M:%S UTC") if c["nominal_dt"] is not None else ""
            queue_rows.append(
                {
                    "cyclone_id": cid,
                    "cyclone_name": str(row["cyclone_name"]),
                    "proposed_split": split_by_cid[cid],
                    "imd_source_record_id": rec_id,
                    "imd_grade_original": orig_grade,
                    "classification_label": cls_label,
                    "target_time_utc": target_ts,
                    "satellite": cand_sat,
                    "product_identifier": prod_id,
                    "nominal_granule_time_utc": nom_str,
                    "planned_offset_minutes": c["offset"] if c["offset"] is not None else "",
                    "actual_archive_granule_identifier": c.get("verified_fn", ""),
                    "temporal_role": c["role"],
                    "candidate_selection_policy": c["policy_label"],
                    "policy_a_selected": bool(c["policy_a_selected"]),
                    "policy_c_selected": bool(c["policy_c_selected"]),
                    "eligible_for_automation": not is_michaung_ambig,
                    "acquisition_batch": batch_name,
                    "catalog_availability_status": cat_avail,
                    "request_approval_status": req_status,
                    "download_status": "NOT_DOWNLOADED",
                    "validation_status": "NOT_VALIDATED",
                    "ambiguity_status": ambig_status,
                    "provenance": (
                        "mosdac_manifest.csv + phase3a_availability_results.csv (Atom HTTP 200 search only)"
                        if cat_avail == "CATALOG_AVAILABLE_VERIFIED"
                        else "mosdac_manifest.csv (IMD source bt_row + era candidate rule)"
                    ),
                }
            )

    audit_df = pd.DataFrame(queue_rows)
    out_audit_csv.parent.mkdir(parents=True, exist_ok=True)
    audit_df.to_csv(out_audit_csv, index=False)

    # Measured sizes
    size_stats = _measured_size_stats()
    mean_3d_full = size_stats["full_granule_mdapi_measured"]["3DIMG_L1C_SGP"]["mean_bytes"]
    mean_3r_full = size_stats["full_granule_mdapi_measured"]["3RIMG_L1C_SGP"]["mean_bytes"]
    mean_3d_b346 = size_stats["uops_b346_subset_reference_measured"]["INSAT-3D"]["mean_bytes"]
    mean_3r_b346 = size_stats["uops_b346_subset_reference_measured"]["INSAT-3DR"]["mean_bytes"]
    mean_npz = size_stats["phase3b1_npz_crop_measured"]["mean_bytes"]

    # Build batch summary table
    batch_order = [
        "BATCH_1_REPRESENTATIVE",
        "BATCH_2_MISSING_AND_RARE_CLASSES",
        "BATCH_3_SEQUENTIAL_FORECASTING",
        "BATCH_4_REMAINING_ELIGIBLE",
        "EXCLUDED_AMBIGUOUS",
    ]
    batch_rows: list[dict[str, Any]] = []
    for bname in batch_order:
        sub_c = audit_df[audit_df["acquisition_batch"] == bname]
        sub_a = sub_c[sub_c["policy_a_selected"]]
        u_targets = sub_c.drop_duplicates(subset=["imd_source_record_id"])
        n_3d = int((u_targets["satellite"] == "INSAT-3D").sum())
        n_3dr = int((u_targets["satellite"] == "INSAT-3DR").sum())
        g_a = int(sub_a["policy_a_selected"].sum()) if bname != "EXCLUDED_AMBIGUOUS" else 0
        g_c = int(sub_c["policy_c_selected"].sum()) if bname != "EXCLUDED_AMBIGUOUS" else 0
        est_a_bytes = (n_3d * mean_3d_full + n_3dr * mean_3r_full) if bname != "EXCLUDED_AMBIGUOUS" else 0.0
        est_c_bytes = (n_3d * mean_3d_full + 2 * n_3dr * mean_3r_full) if bname != "EXCLUDED_AMBIGUOUS" else 0.0

        cls_cnts = {cls: int((u_targets["classification_label"] == cls).sum()) for cls in CLASS_ORDER}
        batch_rows.append(
            {
                "acquisition_batch": bname,
                "unique_imd_targets": int(len(u_targets)),
                "unique_cyclones": int(u_targets["cyclone_id"].nunique()),
                "insat3d_targets": n_3d,
                "insat3dr_targets": n_3dr,
                "policy_a_granules": g_a,
                "policy_c_granules": g_c,
                "est_mdapi_policy_a_gib": round(est_a_bytes / BYTES_PER_GIB, 3),
                "est_mdapi_policy_c_gib": round(est_c_bytes / BYTES_PER_GIB, 3),
                "est_mdapi_policy_a_gb": round(est_a_bytes / BYTES_PER_GB, 3),
                "est_mdapi_policy_c_gb": round(est_c_bytes / BYTES_PER_GB, 3),
                "targets_D": cls_cnts["D"],
                "targets_DD": cls_cnts["DD"],
                "targets_CS": cls_cnts["CS"],
                "targets_SCS": cls_cnts["SCS"],
                "targets_VSCS": cls_cnts["VSCS"],
                "targets_ESCS_plus": cls_cnts["ESCS+"],
            }
        )

    batch_df = pd.DataFrame(batch_rows)
    batch_df.to_csv(out_batch_csv, index=False)

    # Storage JSON report
    n_rem_3d = int((elig_df["candidate_satellite"] == "INSAT-3D").sum())
    n_rem_3dr = int((elig_df["candidate_satellite"] == "INSAT-3DR").sum())
    pol_a_bytes = n_rem_3d * mean_3d_full + n_rem_3dr * mean_3r_full
    pol_c_bytes = n_rem_3d * mean_3d_full + (2 * n_rem_3dr) * mean_3r_full
    b346_pol_a_bytes = n_rem_3d * mean_3d_b346 + n_rem_3dr * mean_3r_b346
    b346_pol_c_bytes = n_rem_3d * mean_3d_b346 + (2 * n_rem_3dr) * mean_3r_b346

    storage_summary = {
        "generated_at_utc": now_utc,
        "reconciliation": {
            "total_manifest_imd_rows": int(len(manifest_df)),
            "already_acquired_original_pilot_targets": int(len(orig_pilot_ids)),
            "already_acquired_phase3b1_targets": int(len(p3b1_ids)),
            "already_acquired_phase3b1_granules": int(len(dl_log_df)),
            "excluded_michaung_ambiguous_rows": int(len(michaung_ambig_ids)),
            "remaining_eligible_unique_imd_targets": int(len(elig_df)),
            "remaining_eligible_insat3d_targets": n_rem_3d,
            "remaining_eligible_insat3dr_targets": n_rem_3dr,
            "remaining_catalog_verified_not_downloaded": int((audit_df["catalog_availability_status"] == "CATALOG_AVAILABLE_VERIFIED").sum()),
        },
        "measured_unit_sizes": size_stats,
        "policy_comparison_mdapi_full_hdf5": {
            "policy_a": {
                "granule_count": n_rem_3d + n_rem_3dr,
                "insat3d_granules": n_rem_3d,
                "insat3dr_granules": n_rem_3dr,
                "estimated_bytes": round(pol_a_bytes),
                "estimated_gib": round(pol_a_bytes / BYTES_PER_GIB, 2),
                "estimated_gb": round(pol_a_bytes / BYTES_PER_GB, 2),
                "estimated_crops_npz_gb": round(((n_rem_3d + n_rem_3dr) * mean_npz) / BYTES_PER_GB, 3),
            },
            "policy_c": {
                "granule_count": n_rem_3d + 2 * n_rem_3dr,
                "insat3d_granules": n_rem_3d,
                "insat3dr_granules": 2 * n_rem_3dr,
                "estimated_bytes": round(pol_c_bytes),
                "estimated_gib": round(pol_c_bytes / BYTES_PER_GIB, 2),
                "estimated_gb": round(pol_c_bytes / BYTES_PER_GB, 2),
                "estimated_crops_npz_gb": round(((n_rem_3d + 2 * n_rem_3dr) * mean_npz) / BYTES_PER_GB, 3),
            },
            "incremental_delta_c_minus_a": {
                "extra_granules": n_rem_3dr,
                "extra_bytes": round(pol_c_bytes - pol_a_bytes),
                "extra_gib": round((pol_c_bytes - pol_a_bytes) / BYTES_PER_GIB, 2),
                "extra_gb": round((pol_c_bytes - pol_a_bytes) / BYTES_PER_GB, 2),
            },
        },
        "reference_uops_b346_subset_if_used": {
            "policy_a_gb": round(b346_pol_a_bytes / BYTES_PER_GB, 2),
            "policy_a_gib": round(b346_pol_a_bytes / BYTES_PER_GIB, 2),
            "policy_c_gb": round(b346_pol_c_bytes / BYTES_PER_GB, 2),
            "policy_c_gib": round(b346_pol_c_bytes / BYTES_PER_GIB, 2),
            "note": "Official mdapi.py does not support server-side B346 subsetting and retrieves full 6-band HDF5 files; B346 figures are shown strictly as manual-portal reference.",
        },
        "batch_breakdown": batch_rows,
    }
    out_storage_json.write_text(json.dumps(storage_summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    logger.info("Phase 3B.3 plan generated: %d remaining eligible targets (%d Policy A / %d Policy C granules).", len(elig_df), n_rem_3d + n_rem_3dr, n_rem_3d + 2 * n_rem_3dr)
    return storage_summary


def main() -> None:
    res = build_phase3b3_plan()
    print(json.dumps(res["reconciliation"], indent=2))


if __name__ == "__main__":
    main()
