"""Phase 3B.4 final leakage-safe dataset manifests and StratifiedGroupKFold split construction.

Constructs Protocol A (42 observations, strict non-post-target) and Protocol B
(43 observations, including ACAD_05 temporal sensitivity) using actual
``sklearn.model_selection.StratifiedGroupKFold`` grouped by ``cyclone_id``.
Does NOT train models, generate predictions, or alter source data/prior reports.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import platform
import sys
from pathlib import Path
from typing import Any

import h5py
import matplotlib
import numpy as np
import pandas as pd
import scipy
import sklearn
from sklearn.model_selection import StratifiedGroupKFold

from src.data.audit_phase3b3_final_dataset import (
    B1_CROP_LEDGER_CSV,
    B2_CROP_LEDGER_CSV,
    B3_CROP_LEDGER_CSV,
    BEST_TRACK_CSV,
    MANIFEST_CSV,
    MODEL_REPORTS_DIR,
    OUT_CLASS_SUPPORT_JSON,
    OUT_CYCLONE_GROUPING_CSV,
    OUT_FINAL_AUDIT_MD,
    OUT_GROUPED_CV_JSON,
    OUT_TEMPORAL_AUDIT_CSV,
    REPO_ROOT,
    _snapshot_protected_assets_for_final_audit,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.crop_phase3b3_batch1 import ACADEMIC_SEL_CSV
from src.data.download_phase3b3_batch1 import VERIFICATION_CSV as CATALOG_VERIF_CSV, compute_file_sha256
from src.data.generate_full_manifest import extract_clean_cyclone_name

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("build_phase3b4_splits")

N_SPLITS = 3
RANDOM_STATE = 42
SHUFFLE = True

DIAGNOSTIC_5CLASS_ORDER = ["D", "DD", "CS", "SCS", "VSCS+"]
DIAGNOSTIC_5CLASS_MAP = {
    "D": "D",
    "DD": "DD",
    "CS": "CS",
    "SCS": "SCS",
    "VSCS": "VSCS+",
    "ESCS+": "VSCS+",
}

MULTICLASS_CYCLONE_IDS = (
    "2018_13",
    "2019_02",
    "2019_03",
    "2019_07",
    "2019_10",
    "2021_03",
    "2024_12",
    "2025_14",
)

OUT_PRIMARY_42_CSV = MODEL_REPORTS_DIR / "phase3b4_primary_dataset_42.csv"
OUT_SENSITIVITY_43_CSV = MODEL_REPORTS_DIR / "phase3b4_temporal_sensitivity_dataset_43.csv"
OUT_FOLDS_42_CSV = MODEL_REPORTS_DIR / "phase3b4_grouped_cv_folds_42.csv"
OUT_FOLDS_43_CSV = MODEL_REPORTS_DIR / "phase3b4_grouped_cv_folds_43.csv"
OUT_OOF_INDEX_CSV = MODEL_REPORTS_DIR / "phase3b4_oof_evaluation_index.csv"
OUT_FOLD_SUPPORT_JSON = MODEL_REPORTS_DIR / "phase3b4_fold_class_support.json"
OUT_SPLIT_DESIGN_MD = MODEL_REPORTS_DIR / "phase3b4_split_design_report.md"
OUT_ENV_VERSIONS_JSON = MODEL_REPORTS_DIR / "phase3b4_environment_versions.json"


def _snapshot_all_protected_for_phase3b4() -> dict[str, str]:
    """Hash all Phase 3B.3 protected raw/crop/ledger files PLUS Phase 3B.3 audit reports."""
    snap = _snapshot_protected_assets_for_final_audit()
    for p in (
        OUT_FINAL_AUDIT_MD,
        OUT_TEMPORAL_AUDIT_CSV,
        OUT_CYCLONE_GROUPING_CSV,
        OUT_CLASS_SUPPORT_JSON,
        OUT_GROUPED_CV_JSON,
    ):
        if p.exists():
            snap[p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(p)
    return snap


def collect_environment_versions() -> dict[str, Any]:
    """Record authoritative runtime package and splitter configuration metadata."""
    return {
        "recorded_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "python_version": platform.python_version(),
        "python_full_version": sys.version,
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "packages": {
            "scikit_learn": sklearn.__version__,
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "h5py": h5py.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "splitter": {
            "class": "sklearn.model_selection.StratifiedGroupKFold",
            "n_splits": N_SPLITS,
            "shuffle": SHUFFLE,
            "random_state": RANDOM_STATE,
            "grouping_column": "cyclone_id",
            "stratification_column": "classification_label",
        },
    }


def _load_authoritative_base_table() -> tuple[pd.DataFrame, list[dict[str, Any]]]:
    """Load audited 43 rows enriched with crop geolocation bounds and best-track verification."""
    tdf = pd.read_csv(OUT_TEMPORAL_AUDIT_CSV).sort_values("academic_sample_id").reset_index(drop=True)
    b1 = pd.read_csv(B1_CROP_LEDGER_CSV)
    b2 = pd.read_csv(B2_CROP_LEDGER_CSV)
    b3 = pd.read_csv(B3_CROP_LEDGER_CSV)
    crop_all = pd.concat([b1, b2, b3], ignore_index=True)

    assert len(tdf) == 43
    assert len(crop_all) == 43
    assert set(tdf["academic_sample_id"]) == set(crop_all["academic_sample_id"])

    geo_cols = [
        "academic_sample_id",
        "centre_latitude",
        "centre_longitude",
        "geo_lat_min",
        "geo_lat_max",
        "geo_lon_min",
        "geo_lon_max",
        "visual_qc_png_count",
    ]
    merged = tdf.merge(crop_all[geo_cols], on="academic_sample_id", how="left")

    # Sanity cross-check against best_track coordinates (zero training leakage columns added)
    bt_df = pd.read_csv(BEST_TRACK_CSV, low_memory=False)
    for _, row in merged.iterrows():
        bt_idx = int(str(row["imd_source_record_id"]).replace("bt_row_", ""))
        bt_row = bt_df.iloc[bt_idx]
        assert str(bt_row["cyclone_id"]).strip() == str(row["cyclone_id"])
        assert abs(float(bt_row["latitude"]) - float(row["centre_latitude"])) < 1e-6
        assert abs(float(bt_row["longitude"]) - float(row["centre_longitude"])) < 1e-6

    merged["diagnostic_5class_label"] = merged["classification_label"].map(DIAGNOSTIC_5CLASS_MAP)
    assert not merged["diagnostic_5class_label"].isna().any()

    # Load unresolved exclusions (ACAD_10, ACAD_31) from academic selection + catalog verification
    acad_df = pd.read_csv(ACADEMIC_SEL_CSV)
    cat_df = pd.read_csv(CATALOG_VERIF_CSV).set_index("academic_seq_id")
    included_ids = set(merged["academic_sample_id"].astype(str))
    excluded_unresolved: list[dict[str, Any]] = []
    for _, arow in acad_df.iterrows():
        sid = str(arow["academic_seq_id"])
        if sid not in included_ids:
            crow = cat_df.loc[sid]
            excluded_unresolved.append(
                {
                    "academic_sample_id": sid,
                    "imd_source_record_id": str(arow["imd_source_record_id"]),
                    "cyclone_id": str(arow["cyclone_id"]),
                    "cyclone_name": extract_clean_cyclone_name(arow["cyclone_name"]),
                    "classification_label": str(arow["classification_label"]),
                    "diagnostic_5class_label": DIAGNOSTIC_5CLASS_MAP[str(arow["classification_label"])],
                    "batch": str(arow["acquisition_batch"]),
                    "basin": str(arow["basin"]),
                    "year": int(arow["year"]),
                    "satellite_platform": str(arow["satellite_platform"]),
                    "temporal_role": str(crow["temporal_role"]),
                    "exclusion_reason": f"{crow['matching_status']}: {crow['unresolved_reason']}",
                }
            )
    assert {e["academic_sample_id"] for e in excluded_unresolved} == {"ACAD_10", "ACAD_31"}
    return merged, excluded_unresolved


def run_sklearn_stratified_group_kfold(
    df: pd.DataFrame,
    protocol_id: str,
    n_splits: int = N_SPLITS,
    shuffle: bool = SHUFFLE,
    random_state: int = RANDOM_STATE,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """Run actual ``sklearn.model_selection.StratifiedGroupKFold`` and verify invariants."""
    work_df = df.sort_values("academic_sample_id").reset_index(drop=True).copy()
    y = work_df["classification_label"].to_numpy()
    groups = work_df["cyclone_id"].to_numpy()

    splitter = StratifiedGroupKFold(n_splits=n_splits, shuffle=shuffle, random_state=random_state)

    assigned_fold = np.full(len(work_df), -1, dtype=int)
    seen_test_indices: list[int] = []
    fold_long_frames: list[pd.DataFrame] = []
    fold_summaries: list[dict[str, Any]] = []

    fold_cols = [
        "academic_sample_id",
        "imd_source_record_id",
        "cyclone_id",
        "cyclone_name",
        "basin",
        "year",
        "acquisition_batch",
        "classification_label",
        "diagnostic_5class_label",
        "satellite_platform",
        "crop_npz_path",
        "physical_temporal_role_recomputed",
        "offset_minutes_recomputed",
        "anomaly_flag",
    ]

    for fold_idx_zero, (train_idx, test_idx) in enumerate(splitter.split(work_df, y, groups)):
        fold_num = fold_idx_zero + 1
        train_df = work_df.iloc[train_idx].copy()
        test_df = work_df.iloc[test_idx].copy()

        # Invariant 1: Zero cyclone leakage
        overlap_cyclones = sorted(set(train_df["cyclone_id"]).intersection(set(test_df["cyclone_id"])))
        if overlap_cyclones:
            raise AssertionError(f"{protocol_id} Fold {fold_num} leaked cyclones: {overlap_cyclones}")

        # Invariant 2: Disjoint index coverage
        if set(train_idx).intersection(set(test_idx)):
            raise AssertionError(f"{protocol_id} Fold {fold_num} sample index overlap")
        if len(train_idx) + len(test_idx) != len(work_df):
            raise AssertionError(f"{protocol_id} Fold {fold_num} incomplete sample partition")

        assigned_fold[test_idx] = fold_num
        seen_test_indices.extend(test_idx.tolist())

        # Record long-format fold assignment rows (test first or train+test cleanly tagged)
        for split_role, sub_df in (("train", train_df), ("test", test_df)):
            out_sub = sub_df[fold_cols].copy()
            out_sub.insert(0, "protocol_id", protocol_id)
            out_sub.insert(1, "fold_number", fold_num)
            out_sub.insert(2, "split_role", split_role)
            fold_long_frames.append(out_sub)

        # Support tables (Primary 6-class & Diagnostic 5-class)
        test_6_obs = {c: int((test_df["classification_label"] == c).sum()) for c in CLASS_ORDER}
        train_6_obs = {c: int((train_df["classification_label"] == c).sum()) for c in CLASS_ORDER}
        test_6_cyc = {c: int(test_df.loc[test_df["classification_label"] == c, "cyclone_id"].nunique()) for c in CLASS_ORDER}
        train_6_cyc = {c: int(train_df.loc[train_df["classification_label"] == c, "cyclone_id"].nunique()) for c in CLASS_ORDER}

        test_5_obs = {c: int((test_df["diagnostic_5class_label"] == c).sum()) for c in DIAGNOSTIC_5CLASS_ORDER}
        train_5_obs = {c: int((train_df["diagnostic_5class_label"] == c).sum()) for c in DIAGNOSTIC_5CLASS_ORDER}
        test_5_cyc = {c: int(test_df.loc[test_df["diagnostic_5class_label"] == c, "cyclone_id"].nunique()) for c in DIAGNOSTIC_5CLASS_ORDER}
        train_5_cyc = {c: int(train_df.loc[train_df["diagnostic_5class_label"] == c, "cyclone_id"].nunique()) for c in DIAGNOSTIC_5CLASS_ORDER}

        missing_test_6 = [c for c, v in test_6_obs.items() if v == 0]
        missing_train_6 = [c for c, v in train_6_obs.items() if v == 0]
        missing_test_5 = [c for c, v in test_5_obs.items() if v == 0]
        missing_train_5 = [c for c, v in train_5_obs.items() if v == 0]

        fold_summaries.append(
            {
                "fold_number": fold_num,
                "train_obs_count": int(len(train_df)),
                "test_obs_count": int(len(test_df)),
                "train_unique_cyclones": int(train_df["cyclone_id"].nunique()),
                "test_unique_cyclones": int(test_df["cyclone_id"].nunique()),
                "cyclone_overlap_count": len(overlap_cyclones),
                "test_cyclone_ids": sorted(test_df["cyclone_id"].astype(str).unique()),
                "train_cyclone_ids": sorted(train_df["cyclone_id"].astype(str).unique()),
                "primary_6class": {
                    "test_obs": test_6_obs,
                    "train_obs": train_6_obs,
                    "test_cyclones": test_6_cyc,
                    "train_cyclones": train_6_cyc,
                    "missing_test_classes": missing_test_6,
                    "missing_train_classes": missing_train_6,
                },
                "diagnostic_5class": {
                    "test_obs": test_5_obs,
                    "train_obs": train_5_obs,
                    "test_cyclones": test_5_cyc,
                    "train_cyclones": train_5_cyc,
                    "missing_test_classes": missing_test_5,
                    "missing_train_classes": missing_train_5,
                },
                "basin_distribution": {
                    "test_obs": {k: int(v) for k, v in test_df["basin"].value_counts().sort_index().items()},
                    "train_obs": {k: int(v) for k, v in train_df["basin"].value_counts().sort_index().items()},
                    "test_cyclones": {
                        k: int(v)
                        for k, v in test_df[["cyclone_id", "basin"]].drop_duplicates()["basin"].value_counts().sort_index().items()
                    },
                    "train_cyclones": {
                        k: int(v)
                        for k, v in train_df[["cyclone_id", "basin"]].drop_duplicates()["basin"].value_counts().sort_index().items()
                    },
                },
                "platform_distribution": {
                    "test_obs": {k: int(v) for k, v in test_df["satellite_platform"].value_counts().sort_index().items()},
                    "train_obs": {k: int(v) for k, v in train_df["satellite_platform"].value_counts().sort_index().items()},
                    "test_cyclones": {
                        k: int(v)
                        for k, v in test_df[["cyclone_id", "satellite_platform"]].drop_duplicates()["satellite_platform"].value_counts().sort_index().items()
                    },
                    "train_cyclones": {
                        k: int(v)
                        for k, v in train_df[["cyclone_id", "satellite_platform"]].drop_duplicates()["satellite_platform"].value_counts().sort_index().items()
                    },
                },
            }
        )

    # Invariant 3: Every observation assigned to exactly one test fold across 3 folds
    if len(seen_test_indices) != len(work_df) or set(seen_test_indices) != set(range(len(work_df))):
        raise AssertionError(f"{protocol_id}: OOF index coverage failed")
    if (assigned_fold < 1).any() or (assigned_fold > n_splits).any():
        raise AssertionError(f"{protocol_id}: Invalid fold number assigned")

    work_df["assigned_test_fold"] = assigned_fold
    folds_long_df = pd.concat(fold_long_frames, ignore_index=True)

    # Verify all 8 multi-class cyclone groups remain unsplit and document complete membership per fold
    multiclass_checks: dict[str, Any] = {}
    for mcid in MULTICLASS_CYCLONE_IDS:
        sub = work_df[work_df["cyclone_id"] == mcid].sort_values("academic_sample_id")
        unique_folds = sorted(int(x) for x in sub["assigned_test_fold"].unique())
        assert len(unique_folds) == 1, f"{protocol_id}: Multi-class cyclone {mcid} split across folds {unique_folds}"
        fold_num = unique_folds[0]
        # Verify complete presence in test split of fold_num and train splits of the other 2 folds
        test_ids_in_fold = set(
            folds_long_df[
                (folds_long_df["fold_number"] == fold_num)
                & (folds_long_df["split_role"] == "test")
                & (folds_long_df["cyclone_id"] == mcid)
            ]["academic_sample_id"]
        )
        assert test_ids_in_fold == set(sub["academic_sample_id"])
        for other_f in range(1, n_splits + 1):
            if other_f != fold_num:
                train_ids_in_other = set(
                    folds_long_df[
                        (folds_long_df["fold_number"] == other_f)
                        & (folds_long_df["split_role"] == "train")
                        & (folds_long_df["cyclone_id"] == mcid)
                    ]["academic_sample_id"]
                )
                assert train_ids_in_other == set(sub["academic_sample_id"])

        multiclass_checks[mcid] = {
            "cyclone_name": str(sub["cyclone_name"].iloc[0]),
            "basin": str(sub["basin"].iloc[0]),
            "observation_count": int(len(sub)),
            "academic_sample_ids": list(sub["academic_sample_id"].astype(str)),
            "classification_labels": list(sub["classification_label"].astype(str)),
            "diagnostic_5class_labels": list(sub["diagnostic_5class_label"].astype(str)),
            "assigned_test_fold": fold_num,
            "train_folds": [f for f in range(1, n_splits + 1) if f != fold_num],
            "group_intact_across_all_folds": True,
        }

    all_6_present_all_folds = all(
        not fs["primary_6class"]["missing_test_classes"] and not fs["primary_6class"]["missing_train_classes"]
        for fs in fold_summaries
    )
    all_5_present_all_folds = all(
        not fs["diagnostic_5class"]["missing_test_classes"] and not fs["diagnostic_5class"]["missing_train_classes"]
        for fs in fold_summaries
    )

    summary = {
        "protocol_id": protocol_id,
        "observation_count": int(len(work_df)),
        "unique_cyclone_count": int(work_df["cyclone_id"].nunique()),
        "splitter": f"sklearn.model_selection.StratifiedGroupKFold(n_splits={n_splits}, shuffle={shuffle}, random_state={random_state})",
        "all_folds_have_all_6_primary_classes": all_6_present_all_folds,
        "all_folds_have_all_5_diagnostic_classes": all_5_present_all_folds,
        "zero_cyclone_overlap_verified": all(fs["cyclone_overlap_count"] == 0 for fs in fold_summaries),
        "multiclass_cyclones_verified_intact": multiclass_checks,
        "folds": fold_summaries,
    }
    return work_df, folds_long_df, summary


def _build_oof_evaluation_index(
    primary_42: pd.DataFrame,
    sensitivity_43: pd.DataFrame,
    excluded_unresolved: list[dict[str, Any]],
) -> pd.DataFrame:
    """Build combined OOF evaluation slot index covering Protocol A, Protocol B, and explicit exclusions."""
    rows: list[dict[str, Any]] = []

    def _row_dict(
        r: pd.Series,
        protocol: str,
        fold_num: int | str,
        included: bool,
        exclusion_reason: str,
    ) -> dict[str, Any]:
        return {
            "oof_slot_id": f"{protocol}__{r['academic_sample_id']}",
            "protocol": protocol,
            "included_in_protocol": included,
            "academic_sample_id": str(r["academic_sample_id"]),
            "imd_source_record_id": str(r["imd_source_record_id"]),
            "cyclone_id": str(r["cyclone_id"]),
            "cyclone_name": str(r["cyclone_name"]),
            "basin": str(r["basin"]),
            "classification_label": str(r["classification_label"]),
            "diagnostic_5class_label": str(r["diagnostic_5class_label"]),
            "batch": str(r["acquisition_batch"]),
            "satellite_platform": str(r["satellite_platform"]),
            "crop_path": str(r["crop_npz_path"]),
            "fold_number": fold_num,
            "protocol_membership": str(r["protocol_membership"]),
            "temporal_role": str(r["physical_temporal_role_recomputed"]),
            "temporal_role_catalog": str(r["temporal_role_catalog"]),
            "offset_minutes": float(r["offset_minutes_recomputed"]),
            "exclusion_reason": exclusion_reason,
        }

    # Protocol A (42 included OOF slots + 1 explicit ACAD_05 exclusion row)
    for _, r in primary_42.iterrows():
        rows.append(
            _row_dict(
                r,
                protocol="PROTOCOL_A_PRIMARY",
                fold_num=int(r["assigned_test_fold"]),
                included=True,
                exclusion_reason="",
            )
        )
    acad05_row = sensitivity_43[sensitivity_43["academic_sample_id"] == "ACAD_05"].iloc[0]
    rows.append(
        _row_dict(
            acad05_row,
            protocol="PROTOCOL_A_PRIMARY",
            fold_num="",
            included=False,
            exclusion_reason="TEMPORAL_POST_TARGET_ANOMALY_PLUS30: Physical scan 21:30:03-21:56:53 UTC occurs strictly after IMD T0 21:00:00 UTC.",
        )
    )

    # Protocol B (43 included OOF slots)
    for _, r in sensitivity_43.iterrows():
        rows.append(
            _row_dict(
                r,
                protocol="PROTOCOL_B_TEMPORAL_SENSITIVITY",
                fold_num=int(r["assigned_test_fold"]),
                included=True,
                exclusion_reason="",
            )
        )

    # Unresolved exclusions (ACAD_10, ACAD_31)
    for ex in excluded_unresolved:
        rows.append(
            {
                "oof_slot_id": f"EXCLUDED__{ex['academic_sample_id']}",
                "protocol": "EXCLUDED_UNRESOLVED",
                "included_in_protocol": False,
                "academic_sample_id": ex["academic_sample_id"],
                "imd_source_record_id": ex["imd_source_record_id"],
                "cyclone_id": ex["cyclone_id"],
                "cyclone_name": ex["cyclone_name"],
                "basin": ex["basin"],
                "classification_label": ex["classification_label"],
                "diagnostic_5class_label": ex["diagnostic_5class_label"],
                "batch": ex["batch"],
                "satellite_platform": ex["satellite_platform"],
                "crop_path": "",
                "fold_number": "",
                "protocol_membership": "EXCLUDED_UNRESOLVED",
                "temporal_role": ex["temporal_role"],
                "temporal_role_catalog": ex["temporal_role"],
                "offset_minutes": np.nan,
                "exclusion_reason": ex["exclusion_reason"],
            }
        )

    return pd.DataFrame(rows)


def _format_manifest_columns(df: pd.DataFrame, protocol_id: str) -> pd.DataFrame:
    """Select clean leakage-free manifest columns for Protocol A / B dataset CSVs."""
    cols = [
        "academic_sample_id",
        "imd_source_record_id",
        "cyclone_id",
        "cyclone_name",
        "year",
        "basin",
        "acquisition_batch",
        "imd_grade_original",
        "classification_label",
        "diagnostic_5class_label",
        "satellite_platform",
        "product_identifier",
        "archive_granule_id",
        "mosdac_metaid",
        "raw_hdf5_relpath",
        "raw_sha256",
        "crop_npz_path",
        "crop_height_px",
        "crop_width_px",
        "channel_names",
        "units",
        "overall_valid_pct",
        "crop_status",
        "centre_latitude",
        "centre_longitude",
        "geo_lat_min",
        "geo_lat_max",
        "geo_lon_min",
        "geo_lon_max",
        "imd_source_timestamp_utc",
        "hdf5_nominal_timestamp_utc",
        "hdf5_scan_start_utc",
        "hdf5_scan_end_utc",
        "offset_minutes_recomputed",
        "temporal_role_catalog",
        "physical_temporal_role_recomputed",
        "anomaly_flag",
        "protocol_membership",
        "assigned_test_fold",
    ]
    out = df[cols].copy()
    out.insert(0, "protocol_id", protocol_id)
    return out


def _write_split_design_report(
    env_info: dict[str, Any],
    fold_support: dict[str, Any],
    oof_df: pd.DataFrame,
    excluded_unresolved: list[dict[str, Any]],
) -> None:
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    pkgs = env_info["packages"]
    pa = fold_support["protocol_a_primary_42"]
    pb = fold_support["protocol_b_temporal_sensitivity_43"]

    lines: list[str] = [
        "# CycloneAI — Phase 3B.4 Final Leakage-Safe Dataset Split Design Report",
        "",
        f"- **Generated (UTC):** `{now_utc}`",
        "- **Scope:** Dataset construction, split generation, and validation only. **Zero models trained; zero performance metrics or predictions generated.**",
        "",
        "## 1. Verified Runtime Environment & Actual `scikit-learn` Configuration",
        "",
        f"- **Python:** `{env_info['python_version']}` (`{env_info['python_executable']}`)",
        f"- **scikit-learn:** `{pkgs['scikit_learn']}` (actual `sklearn.model_selection.StratifiedGroupKFold` installed and executed)",
        f"- **NumPy:** `{pkgs['numpy']}` | **pandas:** `{pkgs['pandas']}` | **SciPy:** `{pkgs['scipy']}` | **h5py:** `{pkgs['h5py']}` | **matplotlib:** `{pkgs['matplotlib']}`",
        f"- **Splitter Parameters:** `StratifiedGroupKFold(n_splits={N_SPLITS}, shuffle={SHUFFLE}, random_state={RANDOM_STATE})`, `groups=cyclone_id`.",
        "",
        "## 2. Experimental Dataset Protocols",
        "",
        f"- **Protocol A (`PROTOCOL_A_PRIMARY` — Strict Primary Dataset):** **`{pa['observation_count']}` observations** across **`{pa['unique_cyclone_count']}` independent cyclones** ([phase3b4_primary_dataset_42.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_primary_dataset_42.csv)).",
        "  - **Excluded:** `ACAD_05` (`bt_row_5229`, `2019_02` `Fani`, `VSCS`), whose physical INSAT-3D scan (`2019-04-29 21:30:03–21:56:53 UTC`) occurred `+30.0` min strictly after IMD $T_0$ (`2019-04-29 21:00:00 UTC`).",
        f"- **Protocol B (`PROTOCOL_B_TEMPORAL_SENSITIVITY` — Temporal Sensitivity Dataset):** **`{pb['observation_count']}` observations** across **`{pb['unique_cyclone_count']}` independent cyclones** ([phase3b4_temporal_sensitivity_dataset_43.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_temporal_sensitivity_dataset_43.csv)).",
        "  - Includes `ACAD_05` explicitly tagged `TEMPORAL_POST_TARGET_ANOMALY_PLUS30` strictly for post-target sensitivity comparison; never mixed with Protocol A.",
        "- **Permanently Excluded Ambiguous Archive Records:**",
    ]
    for ex in excluded_unresolved:
        lines.append(
            f"  - `{ex['academic_sample_id']}` (`{ex['imd_source_record_id']}`, `{ex['cyclone_id']}` `{ex['cyclone_name']}`, `{ex['classification_label']}`): `{ex['exclusion_reason']}`."
        )

    def _add_protocol_tables(title: str, pdata: dict[str, Any]) -> None:
        lines.extend(
            [
                "",
                f"## {title}",
                "",
                f"- **Splitter Output Summary:** All 6 primary classes covered in train & test of every fold = `{pdata['all_folds_have_all_6_primary_classes']}`; all 5 diagnostic classes covered = `{pdata['all_folds_have_all_5_diagnostic_classes']}`; zero cyclone overlap verified = `{pdata['zero_cyclone_overlap_verified']}`.",
                "",
                "### Primary Six-Class Support (`D / DD / CS / SCS / VSCS / ESCS+`)",
                "",
                "| Fold | Train Obs (Cyc) | Test Obs (Cyc) | Test 6-Class Obs | Test 6-Class Cyclones | Train 6-Class Obs | Missing Test/Train | Test Basin (`BOB / AS`) | Test Platform (`3D / 3DR`) |",
                "|---|---:|---:|---|---|---|---|---|---|",
            ]
        )
        for fd in pdata["folds"]:
            p6 = fd["primary_6class"]
            te6 = " / ".join(str(p6["test_obs"][c]) for c in CLASS_ORDER)
            te6_c = " / ".join(str(p6["test_cyclones"][c]) for c in CLASS_ORDER)
            tr6 = " / ".join(str(p6["train_obs"][c]) for c in CLASS_ORDER)
            miss = (
                f"{','.join(p6['missing_test_classes']) or 'None'} / "
                f"{','.join(p6['missing_train_classes']) or 'None'}"
            )
            bd = fd["basin_distribution"]["test_obs"]
            pd_ = fd["platform_distribution"]["test_obs"]
            lines.append(
                f"| Fold {fd['fold_number']} | `{fd['train_obs_count']} ({fd['train_unique_cyclones']})` | "
                f"`{fd['test_obs_count']} ({fd['test_unique_cyclones']})` | `{te6}` | `{te6_c}` | `{tr6}` | `{miss}` | "
                f"`{bd.get('BOB', 0)} / {bd.get('AS', 0)}` | `{pd_.get('INSAT-3D', 0)} / {pd_.get('INSAT-3DR', 0)}` |"
            )

        lines.extend(
            [
                "",
                "### Secondary Five-Class Diagnostic Support (`D / DD / CS / SCS / VSCS+`, merging `VSCS` + `ESCS+`)",
                "",
                "| Fold | Test 5-Class Obs | Test 5-Class Cyclones | Train 5-Class Obs | Missing Test/Train |",
                "|---|---|---|---|---|",
            ]
        )
        for fd in pdata["folds"]:
            d5 = fd["diagnostic_5class"]
            te5 = " / ".join(str(d5["test_obs"][c]) for c in DIAGNOSTIC_5CLASS_ORDER)
            te5_c = " / ".join(str(d5["test_cyclones"][c]) for c in DIAGNOSTIC_5CLASS_ORDER)
            tr5 = " / ".join(str(d5["train_obs"][c]) for c in DIAGNOSTIC_5CLASS_ORDER)
            miss5 = (
                f"{','.join(d5['missing_test_classes']) or 'None'} / "
                f"{','.join(d5['missing_train_classes']) or 'None'}"
            )
            lines.append(f"| Fold {fd['fold_number']} | `{te5}` | `{te5_c}` | `{tr5}` | `{miss5}` |")

    _add_protocol_tables("3. Protocol A (42 Observations) — Three-Fold StratifiedGroupKFold", pa)
    _add_protocol_tables("4. Protocol B (43 Observations) — Three-Fold StratifiedGroupKFold Sensitivity", pb)

    lines.extend(
        [
            "",
            "## 5. Multi-Class Cyclone Group Preservation Check (8 Systems)",
            "",
            "All 8 cyclones spanning multiple intensity classes were verified unsplit across all 3 folds in both Protocol A and Protocol B (labels remain strictly observation-level):",
            "",
            "| `cyclone_id` | Name | Basin | Obs (`P_A` / `P_B`) | Classes (`P_A` / `P_B`) | `P_A` Test Fold | `P_B` Test Fold | Intact |",
            "|---|---|---|---:|---|---:|---:|---|",
        ]
    )
    for mcid in MULTICLASS_CYCLONE_IDS:
        ma = pa["multiclass_cyclones_verified_intact"][mcid]
        mb = pb["multiclass_cyclones_verified_intact"][mcid]
        lines.append(
            f"| `{mcid}` | `{ma['cyclone_name']}` | `{ma['basin']}` | "
            f"`{ma['observation_count']} / {mb['observation_count']}` | "
            f"`{';'.join(ma['classification_labels'])} / {';'.join(mb['classification_labels'])}` | "
            f"`{ma['assigned_test_fold']}` | `{mb['assigned_test_fold']}` | `True` |"
        )

    lines.extend(
        [
            "",
            "## 6. Secondary Five-Class Diagnostic Mapping Note",
            "",
            "- Primary experiment remains strictly six-class (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`) per project specification.",
            "- Secondary diagnostic column `diagnostic_5class_label` adds `{VSCS, ESCS+} -> VSCS+` alongside unmodified `classification_label` to address `ESCS+` small-sample variance (`3` cyclones, `1` test cyclone per fold).",
            "",
            "## 7. Out-of-Fold Index Summary",
            "",
            f"- Combined OOF index ([phase3b4_oof_evaluation_index.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_oof_evaluation_index.csv)): `{len(oof_df)}` rows (`42` Protocol A OOF slots + `1` `ACAD_05` Protocol A exclusion row + `43` Protocol B OOF slots + `2` unresolved exclusion rows `ACAD_10`, `ACAD_31`). Zero prediction or metric columns present.",
        ]
    )

    OUT_SPLIT_DESIGN_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_phase3b4_split_construction() -> dict[str, Any]:
    """Generate and validate all Phase 3B.4 split manifests, folds, OOF index, and reports."""
    MODEL_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    snap_before = _snapshot_all_protected_for_phase3b4()
    logger.info("Protected snapshot before Phase 3B.4 split build: %d files", len(snap_before))

    env_info = collect_environment_versions()
    OUT_ENV_VERSIONS_JSON.write_text(json.dumps(env_info, indent=2), encoding="utf-8")

    base_43, excluded_unresolved = _load_authoritative_base_table()

    # Protocol B: all 43 observations (ACAD_05 explicitly marked TEMPORAL_POST_TARGET_ANOMALY_PLUS30)
    sens_43_raw = base_43.copy()
    sens_43_raw["protocol_membership"] = np.where(
        sens_43_raw["academic_sample_id"] == "ACAD_05",
        "PROTOCOL_B_ONLY",
        "PROTOCOL_A_AND_B",
    )

    # Protocol A: 42 observations strictly excluding ACAD_05
    prim_42_raw = sens_43_raw[sens_43_raw["academic_sample_id"] != "ACAD_05"].reset_index(drop=True).copy()
    assert len(prim_42_raw) == 42
    assert len(sens_43_raw) == 43

    prim_42_split, folds_42_df, summary_42 = run_sklearn_stratified_group_kfold(
        prim_42_raw,
        protocol_id="PROTOCOL_A_PRIMARY",
    )
    sens_43_split, folds_43_df, summary_43 = run_sklearn_stratified_group_kfold(
        sens_43_raw,
        protocol_id="PROTOCOL_B_TEMPORAL_SENSITIVITY",
    )

    prim_42_out = _format_manifest_columns(prim_42_split, "PROTOCOL_A_PRIMARY")
    sens_43_out = _format_manifest_columns(sens_43_split, "PROTOCOL_B_TEMPORAL_SENSITIVITY")
    oof_df = _build_oof_evaluation_index(prim_42_out, sens_43_out, excluded_unresolved)

    fold_support = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "environment": env_info["packages"],
        "splitter": env_info["splitter"],
        "secondary_5class_diagnostic_mapping": {
            "primary_classes": CLASS_ORDER,
            "diagnostic_classes": DIAGNOSTIC_5CLASS_ORDER,
            "mapping": DIAGNOSTIC_5CLASS_MAP,
        },
        "excluded_unresolved": excluded_unresolved,
        "protocol_a_primary_42": summary_42,
        "protocol_b_temporal_sensitivity_43": summary_43,
    }

    prim_42_out.to_csv(OUT_PRIMARY_42_CSV, index=False)
    sens_43_out.to_csv(OUT_SENSITIVITY_43_CSV, index=False)
    folds_42_df.to_csv(OUT_FOLDS_42_CSV, index=False)
    folds_43_df.to_csv(OUT_FOLDS_43_CSV, index=False)
    oof_df.to_csv(OUT_OOF_INDEX_CSV, index=False)
    OUT_FOLD_SUPPORT_JSON.write_text(json.dumps(fold_support, indent=2), encoding="utf-8")
    _write_split_design_report(env_info, fold_support, oof_df, excluded_unresolved)

    snap_after = _snapshot_all_protected_for_phase3b4()
    if snap_before != snap_after:
        raise RuntimeError("Protected source files, crops, ledgers, or Phase 3B.3 reports were altered!")

    logger.info(
        "Phase 3B.4 splits ready: Protocol A=42 (6-class all folds=%s), Protocol B=43 (6-class all folds=%s), protected=%d unchanged.",
        summary_42["all_folds_have_all_6_primary_classes"],
        summary_43["all_folds_have_all_6_primary_classes"],
        len(snap_after),
    )
    return {
        "protocol_a_rows": len(prim_42_out),
        "protocol_b_rows": len(sens_43_out),
        "protected_files_verified": len(snap_after),
        "protocol_a_all_6_classes_ok": summary_42["all_folds_have_all_6_primary_classes"],
        "protocol_b_all_6_classes_ok": summary_43["all_folds_have_all_6_primary_classes"],
    }


def main() -> None:
    run_phase3b4_split_construction()


if __name__ == "__main__":
    main()
