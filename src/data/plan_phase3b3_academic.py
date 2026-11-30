"""Phase 3B.3 Academic Acquisition Redesign: <=5 GB / ~4 GB balanced 6-class selector & budget validator."""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.build_pilot_dataset_index import CLASS_ORDER, map_imd_grade_to_class
from src.data.generate_full_manifest import extract_clean_cyclone_name

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("plan_phase3b3_academic")

MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
SELECTION_CSV = Path("data/interim/selected_cyclones_classification_identity_checked.csv")
SPLITS_CSV = Path("data/interim/cycloneai_proposed_group_splits.csv")
PHASE3A_RESULTS_CSV = Path("reports/mosdac/phase3a_availability_results.csv")
PHASE3B1_LOG_CSV = Path("reports/mosdac/phase3b1_download_log.csv")
STORAGE_EST_JSON = Path("reports/mosdac/phase3b3_storage_estimate.json")

OUT_SELECTION_CSV = Path("reports/mosdac/phase3b3_academic_candidate_selection.csv")
OUT_BATCHES_CSV = Path("reports/mosdac/phase3b3_acquisition_batches.csv")
OUT_BUDGET_JSON = Path("reports/mosdac/phase3b3_storage_budget.json")

HARD_BUDGET_BYTES = 5_000_000_000  # Strict 5.0 GB ceiling
TARGET_BUDGET_BYTES = 4_000_000_000  # ~4.0 GB planned acquisition (~1.0 GB contingency)
BYTES_PER_GB = 1e9
BYTES_PER_GIB = float(1024**3)


def _lifecycle_bucket(idx_pos: int, total_obs: int) -> str:
    if total_obs <= 2:
        return "single_or_short"
    frac = idx_pos / max(1, total_obs - 1)
    if frac <= 0.33:
        return "early"
    if frac <= 0.67:
        return "middle"
    return "late"


def _prepare_eligible_pool() -> tuple[pd.DataFrame, pd.DataFrame, dict[str, dict[str, Any]]]:
    """Load untouched manifest + existing 16 acquired primary targets + measured HDF5 sizes."""
    manifest_df = pd.read_csv(MANIFEST_CSV)
    splits_df = pd.read_csv(SPLITS_CSV)
    p3a_df = pd.read_csv(PHASE3A_RESULTS_CSV)
    dl_log_df = pd.read_csv(PHASE3B1_LOG_CSV)
    est_json = json.loads(STORAGE_EST_JSON.read_text(encoding="utf-8"))

    size_by_prod = est_json["measured_unit_sizes"]["full_granule_mdapi_measured"]
    split_by_cid = {str(r["cyclone_id"]): str(r["proposed_split"]) for _, r in splits_df.iterrows()}

    manifest_df["dt"] = pd.to_datetime(manifest_df["imd_timestamp_utc"], utc=True)
    manifest_df["year"] = manifest_df["dt"].dt.year
    manifest_df["cls"] = manifest_df["imd_grade_raw"].map(lambda g: map_imd_grade_to_class(g)[1])
    manifest_df["proposed_split"] = manifest_df["cyclone_id"].map(split_by_cid)

    # Compute deterministic lifecycle rank within each cyclone
    manifest_df = manifest_df.sort_values(["cyclone_id", "dt", "imd_source_record_id"]).reset_index(drop=True)
    lc_map: dict[str, str] = {}
    for _, grp in manifest_df.groupby("cyclone_id"):
        n_c = len(grp)
        for pos, (_, r) in enumerate(grp.iterrows()):
            lc_map[str(r["imd_source_record_id"])] = _lifecycle_bucket(pos, n_c)
    manifest_df["lifecycle_phase"] = manifest_df["imd_source_record_id"].map(lc_map)

    p3a_map = {str(r["imd_source_record_id"]): r for _, r in p3a_df.iterrows()}
    manifest_df["catalog_verified_filename"] = manifest_df["imd_source_record_id"].map(
        lambda rid: str(p3a_map[rid]["result_filename"])
        if (rid in p3a_map and p3a_map[rid]["final_availability_status"] == "AVAILABLE_VERIFIED")
        else ""
    )
    manifest_df["catalog_availability_status"] = manifest_df["imd_source_record_id"].map(
        lambda rid: "CATALOG_AVAILABLE_VERIFIED"
        if (rid in p3a_map and p3a_map[rid]["final_availability_status"] == "AVAILABLE_VERIFIED")
        else "AVAILABILITY_NOT_CHECKED"
    )

    orig_ids = set(manifest_df.loc[manifest_df["archive_availability_status"] == "AVAILABLE_VERIFIED", "imd_source_record_id"])
    p3b1_ids = set(dl_log_df["imd_source_record_id"].astype(str))
    existing_16_df = manifest_df[manifest_df["imd_source_record_id"].isin(orig_ids | p3b1_ids)].copy()

    # Strictly exclude original 8, Phase 3B.1 8, and entire 2023_09 MICHAUNG system pending ambiguity resolution
    excluded_ids = orig_ids | p3b1_ids
    elig_df = manifest_df[
        (~manifest_df["imd_source_record_id"].isin(excluded_ids)) & (manifest_df["cyclone_id"] != "2023_09")
    ].copy()
    return elig_df, existing_16_df, size_by_prod


def _select_academic_targets(
    elig_df: pd.DataFrame,
    existing_16_df: pd.DataFrame,
    size_by_prod: dict[str, Any],
) -> pd.DataFrame:
    """Select 45 new Policy A targets (~3.95 GB) maximizing 6-class balance & 36-cyclone diversity."""
    covered_cyclones = set(existing_16_df["cyclone_id"].astype(str))
    selected_rows: list[dict[str, Any]] = []
    chosen_ids: set[str] = set()
    obs_count_per_cyc: dict[str, int] = existing_16_df["cyclone_id"].value_counts().to_dict()

    def _pick(row: pd.Series, batch: str, priority: int, rationale: str) -> None:
        rid = str(row["imd_source_record_id"])
        if rid in chosen_ids:
            return
        chosen_ids.add(rid)
        cid = str(row["cyclone_id"])
        covered_cyclones.add(cid)
        obs_count_per_cyc[cid] = obs_count_per_cyc.get(cid, 0) + 1

        sat = str(row["candidate_satellite"])
        prod = str(row["candidate_product_identifier"])
        t0 = row["dt"]
        if sat == "INSAT-3D":
            nom_dt = t0
            off = 0.0
            t_role = "EXACT_OR_NEAR_TARGET"
            pol = "UNAMBIGUOUS_INSAT3D_NEAREST"
        else:
            nom_dt = t0 - pd.Timedelta(minutes=15)
            off = -15.0
            t_role = "BRACKETS_TARGET_TIME"
            pol = "POLICY_A_PRIMARY_MINUS15"

        mean_b = float(size_by_prod[prod]["mean_bytes"])
        max_b = float(size_by_prod[prod]["max_bytes"])
        selected_rows.append(
            {
                "imd_source_record_id": rid,
                "cyclone_id": cid,
                "cyclone_name": extract_clean_cyclone_name(row["cyclone_name"]),
                "year": int(row["year"]),
                "basin": str(row["basin"]),
                "lifecycle_phase": str(row["lifecycle_phase"]),
                "imd_grade_original": str(row["imd_grade_raw"]),
                "classification_label": str(row["cls"]),
                "target_time_utc": str(row["imd_timestamp_utc"]),
                "satellite_platform": sat,
                "product_identifier": prod,
                "archive_candidate_granule_id": str(row["catalog_verified_filename"]),
                "catalog_availability_status": str(row["catalog_availability_status"]),
                "nominal_timestamp_utc": nom_dt.strftime("%Y-%m-%d %H:%M:%S UTC"),
                "planned_offset_minutes": off,
                "temporal_role": t_role,
                "candidate_selection_policy": pol,
                "estimated_file_size_bytes": round(mean_b),
                "worst_case_max_bytes": round(max_b),
                "proposed_split": str(row["proposed_split"]),
                "acquisition_batch": batch,
                "acquisition_priority": priority,
                "selection_rationale": rationale,
                "download_status": "NOT_DOWNLOADED",
                "validation_status": "NOT_VALIDATED",
            }
        )

    def _pick_best_for_class(
        target_cls: str,
        quota: int,
        batch: str,
        priority: int,
        prefer_new_cyclones: bool = True,
        prefer_raw_grade: str | None = None,
    ) -> int:
        added = 0
        while added < quota:
            pool = elig_df[(elig_df["cls"] == target_cls) & (~elig_df["imd_source_record_id"].isin(chosen_ids))].copy()
            if pool.empty:
                break
            pool["is_uncovered_cyc"] = ~pool["cyclone_id"].isin(covered_cyclones)
            pool["cyc_load"] = pool["cyclone_id"].map(lambda c: obs_count_per_cyc.get(str(c), 0))
            pool["is_p3a_cat"] = pool["catalog_availability_status"] == "CATALOG_AVAILABLE_VERIFIED"
            pool["raw_pref"] = (pool["imd_grade_raw"] == prefer_raw_grade) if prefer_raw_grade else False
            pool["is_3dr"] = pool["candidate_satellite"] == "INSAT-3DR"
            pool["lc_rank"] = pool["lifecycle_phase"].map({"middle": 0, "late": 1, "early": 2, "single_or_short": 3}).fillna(4)
            sort_cols = (
                ["raw_pref", "is_uncovered_cyc", "is_p3a_cat", "cyc_load", "is_3dr", "lc_rank", "year", "cyclone_id", "dt"]
                if prefer_new_cyclones
                else ["raw_pref", "cyc_load", "is_p3a_cat", "lc_rank", "year", "cyclone_id", "dt"]
            )
            asc = [False, False, False, True, False, True, True, True, True] if prefer_new_cyclones else [False, True, False, True, True, True, True]
            best = pool.sort_values(sort_cols, ascending=asc).iloc[0]
            rat = (
                f"{batch}: balances {target_cls} ({best['imd_grade_raw']}) | "
                f"{'uncovered cyclone' if best['is_uncovered_cyc'] else 'low-load cyclone'} {best['cyclone_id']} "
                f"({best['year']} {best['basin']}, {best['lifecycle_phase']})"
            )
            _pick(best, batch, priority, rat)
            added += 1
        return added

    # Batch 1 (16 granules): Fix missing VSCS (9 -> all 9 VSCS cyclones) and DD (7 -> combined DD=9)
    _pick_best_for_class("VSCS", quota=9, batch="BATCH_1_MISSING_CLASSES", priority=1)
    _pick_best_for_class("DD", quota=7, batch="BATCH_1_MISSING_CLASSES", priority=1)

    # Batch 2 (12 granules): Expand rare SCS (7) and ESCS+ (5, explicitly preserving SuCS + ESCS across systems)
    _pick_best_for_class("SCS", quota=7, batch="BATCH_2_RARE_AND_BASIN", priority=2)
    _pick_best_for_class("ESCS+", quota=2, batch="BATCH_2_RARE_AND_BASIN", priority=2, prefer_raw_grade="SuCS")
    _pick_best_for_class("ESCS+", quota=3, batch="BATCH_2_RARE_AND_BASIN", priority=2, prefer_raw_grade="ESCS")

    # Batch 3 (17 granules): Expand uncovered D-only & CS cyclones + balance CS (7) and D (10)
    _pick_best_for_class("CS", quota=7, batch="BATCH_3_CYCLONE_DIVERSITY", priority=3)
    _pick_best_for_class("D", quota=10, batch="BATCH_3_CYCLONE_DIVERSITY", priority=3)

    sel_df = pd.DataFrame(selected_rows).sort_values(["acquisition_priority", "year", "cyclone_id", "target_time_utc"]).reset_index(drop=True)
    sel_df.insert(0, "academic_seq_id", [f"ACAD_{i + 1:02d}" for i in range(len(sel_df))])

    cum_bytes = sel_df["estimated_file_size_bytes"].cumsum()
    sel_df["cumulative_storage_bytes"] = cum_bytes
    sel_df["cumulative_storage_gb"] = (cum_bytes / BYTES_PER_GB).round(4)
    sel_df["cumulative_storage_gib"] = (cum_bytes / BYTES_PER_GIB).round(4)
    return sel_df


def validate_academic_storage_budget(
    selection_df: pd.DataFrame,
    hard_limit_bytes: int = HARD_BUDGET_BYTES,
) -> dict[str, Any]:
    """Validate strict <= 5 GB budget compliance across both expected mean and worst-case max estimates."""
    expected_total_bytes = int(selection_df["estimated_file_size_bytes"].sum())
    worst_case_total_bytes = int(selection_df["worst_case_max_bytes"].sum())
    within_hard_limit = expected_total_bytes <= hard_limit_bytes
    worst_case_within_limit = worst_case_total_bytes <= hard_limit_bytes

    if not within_hard_limit:
        raise ValueError(
            f"Academic budget exceeded hard 5 GB limit: {expected_total_bytes} > {hard_limit_bytes} bytes."
        )
    return {
        "hard_limit_bytes": hard_limit_bytes,
        "target_budget_bytes": TARGET_BUDGET_BYTES,
        "expected_new_bytes": expected_total_bytes,
        "expected_new_gb": round(expected_total_bytes / BYTES_PER_GB, 4),
        "expected_new_gib": round(expected_total_bytes / BYTES_PER_GIB, 4),
        "contingency_remaining_bytes": hard_limit_bytes - expected_total_bytes,
        "contingency_remaining_gb": round((hard_limit_bytes - expected_total_bytes) / BYTES_PER_GB, 4),
        "worst_case_max_bytes": worst_case_total_bytes,
        "worst_case_max_gb": round(worst_case_total_bytes / BYTES_PER_GB, 4),
        "within_hard_5gb_limit": within_hard_limit,
        "worst_case_within_5gb_limit": worst_case_within_limit,
    }


def build_academic_acquisition_plan(
    out_selection_csv: Path = OUT_SELECTION_CSV,
    out_batches_csv: Path = OUT_BATCHES_CSV,
    out_budget_json: Path = OUT_BUDGET_JSON,
) -> dict[str, Any]:
    """Generate and validate the <=5 GB (~4 GB) balanced 6-class academic acquisition plan."""
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    elig_df, existing_16_df, size_by_prod = _prepare_eligible_pool()

    sel_df = _select_academic_targets(elig_df, existing_16_df, size_by_prod)
    budget_check = validate_academic_storage_budget(sel_df)

    out_selection_csv.parent.mkdir(parents=True, exist_ok=True)
    sel_df.to_csv(out_selection_csv, index=False)
    sel_df.to_csv(out_batches_csv, index=False)

    # Combined primary dataset (16 existing Policy A targets + 45 new planned targets = 61)
    combined_df = pd.concat(
        [
            existing_16_df[["cyclone_id", "basin", "year", "cls", "imd_grade_raw", "candidate_satellite", "proposed_split"]].assign(source="EXISTING_VERIFIED_PILOT"),
            sel_df[["cyclone_id", "basin", "year", "classification_label", "imd_grade_original", "satellite_platform", "proposed_split"]].rename(
                columns={"classification_label": "cls", "imd_grade_original": "imd_grade_raw", "satellite_platform": "candidate_satellite"}
            ).assign(source="PLANNED_NEW_ACADEMIC"),
        ],
        ignore_index=True,
    )

    batch_summary = []
    for batch_name, grp in sel_df.groupby("acquisition_batch", sort=False):
        b_bytes = int(grp["estimated_file_size_bytes"].sum())
        batch_summary.append(
            {
                "acquisition_batch": str(batch_name),
                "new_granules": int(len(grp)),
                "unique_cyclones_in_batch": int(grp["cyclone_id"].nunique()),
                "insat3d_granules": int((grp["satellite_platform"] == "INSAT-3D").sum()),
                "insat3dr_granules": int((grp["satellite_platform"] == "INSAT-3DR").sum()),
                "estimated_gb": round(b_bytes / BYTES_PER_GB, 4),
                "estimated_gib": round(b_bytes / BYTES_PER_GIB, 4),
                "class_counts": {c: int((grp["classification_label"] == c).sum()) for c in CLASS_ORDER},
            }
        )

    split_summary = {}
    for s_name in ("train", "val", "test"):
        sub = combined_df[combined_df["proposed_split"] == s_name]
        split_summary[s_name] = {
            "total_samples": int(len(sub)),
            "unique_cyclones": int(sub["cyclone_id"].nunique()),
            "class_counts": {c: int((sub["cls"] == c).sum()) for c in CLASS_ORDER},
        }

    budget_doc = {
        "generated_at_utc": now_utc,
        "phase": "3B.3_ACADEMIC_REDESIGN",
        "budget": budget_check,
        "counts": {
            "existing_primary_targets_verified": int(len(existing_16_df)),
            "planned_new_granules": int(len(sel_df)),
            "combined_primary_samples": int(len(combined_df)),
            "combined_unique_cyclones": int(combined_df["cyclone_id"].nunique()),
            "total_audited_pool_cyclones": 37,
            "michaung_2023_09_excluded": True,
        },
        "new_selection_breakdown": {
            "class_counts": {c: int((sel_df["classification_label"] == c).sum()) for c in CLASS_ORDER},
            "raw_escs_vs_sucs": sel_df.loc[sel_df["classification_label"] == "ESCS+", "imd_grade_original"].value_counts().to_dict(),
            "basin_counts": sel_df["basin"].value_counts().to_dict(),
            "platform_counts": sel_df["satellite_platform"].value_counts().to_dict(),
            "year_counts": {str(k): int(v) for k, v in sel_df["year"].value_counts().sort_index().items()},
            "temporal_role_counts": sel_df["temporal_role"].value_counts().to_dict(),
            "catalog_verified_reuse_count": int((sel_df["catalog_availability_status"] == "CATALOG_AVAILABLE_VERIFIED").sum()),
        },
        "combined_dataset_coverage": {
            "class_counts": {c: int((combined_df["cls"] == c).sum()) for c in CLASS_ORDER},
            "cyclones_per_class": {c: int(combined_df.loc[combined_df["cls"] == c, "cyclone_id"].nunique()) for c in CLASS_ORDER},
            "basin_counts": combined_df["basin"].value_counts().to_dict(),
            "platform_counts": combined_df["candidate_satellite"].value_counts().to_dict(),
            "phase3b2_reference_split_coverage": split_summary,
        },
        "batches": batch_summary,
    }
    out_budget_json.write_text(json.dumps(budget_doc, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    logger.info(
        "Built 4GB academic plan: %d new granules (%.3f GB, worst-case %.3f GB), %d combined primary samples across %d cyclones.",
        len(sel_df),
        budget_check["expected_new_gb"],
        budget_check["worst_case_max_gb"],
        len(combined_df),
        combined_df["cyclone_id"].nunique(),
    )
    return budget_doc


def main() -> None:
    doc = build_academic_acquisition_plan()
    print(json.dumps(doc["budget"], indent=2))
    print(json.dumps(doc["counts"], indent=2))
    print(json.dumps(doc["combined_dataset_coverage"], indent=2))


if __name__ == "__main__":
    main()
