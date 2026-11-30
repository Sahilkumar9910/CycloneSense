"""Phase 3D Model Interpretation, Error Analysis, and Robustness Analysis.

Uses the approved Phase 3C.3 Protocol A (n=42, 30 cyclones) OOF predictions,
metrics, 37-feature Kelvin matrix, and 3-fold cyclone-grouped splits without
modifying any baseline models, reference metrics, feature matrices, or splits.
Feature importances and Logistic Regression coefficients are extracted strictly
from each training fold only (never from held-out test folds or OOF outputs).
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import accuracy_score, balanced_accuracy_score, confusion_matrix, f1_score

from src.data.build_phase3b4_splits import (
    DIAGNOSTIC_5CLASS_ORDER,
    MODEL_REPORTS_DIR,
    OUT_FOLDS_42_CSV,
    OUT_PRIMARY_42_CSV,
    REPO_ROOT,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.features.extract_kelvin_features import (
    FEATURE_COLUMNS,
    OUT_FEATURE_MATRIX_42_CSV,
    OUT_FEATURE_MATRIX_43_CSV,
    _snapshot_protected_including_phase3b4,
)
from src.models.train_classical_baselines import (
    MODEL_SPECS,
    OUT_BASELINE_REPORT_MD,
    OUT_CM_DIR,
    OUT_METRICS_42_JSON,
    OUT_METRICS_43_JSON,
    OUT_MODEL_CONFIGS_JSON,
    OUT_OOF_PREDS_42_CSV,
    OUT_OOF_PREDS_43_CSV,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("analyze_phase3d_interpretation")

OUT_PHASE3D_VIZ_DIR = MODEL_REPORTS_DIR / "phase3d_visualizations"
OUT_PHASE3D_MODEL_INTERP_MD = MODEL_REPORTS_DIR / "phase3d_model_interpretation.md"
OUT_PHASE3D_ERROR_ANALYSIS_MD = MODEL_REPORTS_DIR / "phase3d_error_analysis.md"
OUT_PHASE3D_FEAT_IMP_CSV = MODEL_REPORTS_DIR / "phase3d_feature_importance.csv"
OUT_PHASE3D_FEAT_STAB_CSV = MODEL_REPORTS_DIR / "phase3d_feature_importance_stability.csv"
OUT_PHASE3D_CYCLONE_ERR_CSV = MODEL_REPORTS_DIR / "phase3d_cyclone_error_analysis.csv"
OUT_PHASE3D_BASIN_PLAT_JSON = MODEL_REPORTS_DIR / "phase3d_basin_platform_analysis.json"

STAGE_RANK = {c: i for i, c in enumerate(CLASS_ORDER)}
MODEL_ORDER = ["DummyClassifier", "LogisticRegression", "RandomForestClassifier", "SVC"]
LEARNED_MODELS = ["LogisticRegression", "RandomForestClassifier", "SVC"]
SHORT_MODEL_NAMES = {
    "DummyClassifier": "Dummy",
    "LogisticRegression": "LogReg",
    "RandomForestClassifier": "RF",
    "SVC": "SVC",
}


def _snapshot_all_protected_through_phase3c3() -> dict[str, str]:
    """Hash all prior raw/crop/ledger/3B4 split files PLUS all Phase 3C outputs."""
    snap = _snapshot_protected_including_phase3b4()
    phase3c_files = [
        OUT_FEATURE_MATRIX_42_CSV,
        OUT_FEATURE_MATRIX_43_CSV,
        MODEL_REPORTS_DIR / "phase3c1_feature_extraction_report.md",
        OUT_OOF_PREDS_42_CSV,
        OUT_OOF_PREDS_43_CSV,
        OUT_METRICS_42_JSON,
        OUT_METRICS_43_JSON,
        OUT_MODEL_CONFIGS_JSON,
        OUT_BASELINE_REPORT_MD,
    ]
    if OUT_CM_DIR.exists():
        phase3c_files.extend(sorted(OUT_CM_DIR.glob("*")))
    for p in phase3c_files:
        if p.exists() and p.is_file():
            snap[p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(p)
    return snap


def compute_training_fold_importances(
    feat42: pd.DataFrame,
    folds42: pd.DataFrame,
    approved_oof_42: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    """
    Re-fit approved LogisticRegression and RandomForestClassifier pipelines strictly on
    Protocol A training folds to extract training-only feature importances and coefficients.
    Asserts 100% prediction identity against approved phase3c2_oof_predictions_42.csv.
    """
    feat_idx = feat42.set_index("academic_sample_id", drop=False)
    spec_map = {name: (desc, fn, cfg) for name, desc, fn, cfg in MODEL_SPECS}

    long_rows: list[dict[str, Any]] = []
    fold_vectors: dict[tuple[str, int], np.ndarray] = {}
    logreg_class_coefs: dict[int, pd.DataFrame] = {}

    for mname in ("RandomForestClassifier", "LogisticRegression"):
        _, build_pipe_fn, _ = spec_map[mname]
        approved_sub = approved_oof_42[
            (approved_oof_42["experiment_arm"] == "primary_6class")
            & (approved_oof_42["model_name"] == mname)
        ].set_index("academic_sample_id")

        for fnum in (1, 2, 3):
            fsub = folds42[folds42["fold_number"] == fnum]
            tr_ids = fsub[fsub["split_role"] == "train"]["academic_sample_id"].astype(str).tolist()
            te_ids = fsub[fsub["split_role"] == "test"]["academic_sample_id"].astype(str).tolist()

            tr_df = feat_idx.loc[tr_ids]
            te_df = feat_idx.loc[te_ids]
            X_train = tr_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
            y_train = tr_df["classification_label"].astype(str).to_numpy()
            X_test = te_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)

            pipe = build_pipe_fn()
            pipe.fit(X_train, y_train)

            # Verify predictions match approved OOF CSV identically (zero model drift)
            y_pred_check = pipe.predict(X_test).astype(str)
            approved_preds = approved_sub.loc[te_ids, "y_pred"].astype(str).to_numpy()
            if not np.array_equal(y_pred_check, approved_preds):
                raise AssertionError(f"Approved OOF mismatch for {mname} fold {fnum}")

            clf = pipe.named_steps["clf"]
            if mname == "RandomForestClassifier":
                imp = clf.feature_importances_.astype(float)
                metric_name = "gini_importance"
                extra_cols = [{c: np.nan for c in CLASS_ORDER} for _ in FEATURE_COLUMNS]
            else:
                # Standardized multinomial coef_ shape: (n_classes, n_features)
                coef_mat = clf.coef_.astype(float)
                cls_pos = {str(c): i for i, c in enumerate(clf.classes_)}
                imp = np.mean(np.abs(coef_mat), axis=0)
                metric_name = "mean_abs_std_coef"
                extra_cols = []
                for j in range(len(FEATURE_COLUMNS)):
                    extra_cols.append({c: round(float(coef_mat[cls_pos[c], j]), 6) for c in CLASS_ORDER})
                logreg_class_coefs[fnum] = pd.DataFrame(
                    coef_mat[[cls_pos[c] for c in CLASS_ORDER], :],
                    index=CLASS_ORDER,
                    columns=FEATURE_COLUMNS,
                )

            imp_sum = float(np.sum(imp))
            order_desc = np.argsort(-imp, kind="mergesort")
            ranks = np.empty(len(FEATURE_COLUMNS), dtype=int)
            ranks[order_desc] = np.arange(1, len(FEATURE_COLUMNS) + 1)
            fold_vectors[(mname, fnum)] = imp

            for j, fname in enumerate(FEATURE_COLUMNS):
                rec: dict[str, Any] = {
                    "model_name": mname,
                    "fold_number": fnum,
                    "n_train_obs": int(len(tr_df)),
                    "n_train_cyclones": int(tr_df["cyclone_id"].nunique()),
                    "importance_metric": metric_name,
                    "feature_name": fname,
                    "importance_value": round(float(imp[j]), 6),
                    "importance_share_pct": round(100.0 * float(imp[j]) / imp_sum if imp_sum > 0 else 0.0, 4),
                    "fold_rank": int(ranks[j]),
                }
                for c in CLASS_ORDER:
                    rec[f"coef_{c}"] = extra_cols[j][c]
                long_rows.append(rec)

    long_df = pd.DataFrame(long_rows)

    # Aggregate stability across the 3 training folds
    stab_rows: list[dict[str, Any]] = []
    model_corr_summary: dict[str, Any] = {}

    for mname in ("RandomForestClassifier", "LogisticRegression"):
        msub = long_df[long_df["model_name"] == mname]
        v1 = fold_vectors[(mname, 1)]
        v2 = fold_vectors[(mname, 2)]
        v3 = fold_vectors[(mname, 3)]
        rho12 = float(spearmanr(v1, v2).statistic)
        rho13 = float(spearmanr(v1, v3).statistic)
        rho23 = float(spearmanr(v2, v3).statistic)
        model_corr_summary[mname] = {
            "spearman_f1_f2": round(rho12, 4),
            "spearman_f1_f3": round(rho13, 4),
            "spearman_f2_f3": round(rho23, 4),
            "mean_pairwise_spearman": round(float(np.mean([rho12, rho13, rho23])), 4),
        }

        for fname, grp in msub.groupby("feature_name", sort=False):
            vals = grp.sort_values("fold_number")["importance_value"].to_numpy(dtype=float)
            rnks = grp.sort_values("fold_number")["fold_rank"].to_numpy(dtype=int)
            shares = grp.sort_values("fold_number")["importance_share_pct"].to_numpy(dtype=float)
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals, ddof=0))
            cv_v = float(std_v / mean_v) if mean_v > 1e-12 else 0.0
            rank_span = int(np.max(rnks) - np.min(rnks))

            if rank_span <= 5 and cv_v < 0.25:
                stab_cls = "HIGHLY_STABLE"
            elif rank_span <= 12 and cv_v < 0.50:
                stab_cls = "MODERATE_VARIANCE"
            else:
                stab_cls = "HIGHLY_UNSTABLE_FOLD_DEPENDENT"

            rec_s: dict[str, Any] = {
                "model_name": mname,
                "feature_name": str(fname),
                "importance_metric": str(grp["importance_metric"].iloc[0]),
                "fold1_importance": round(float(vals[0]), 6),
                "fold2_importance": round(float(vals[1]), 6),
                "fold3_importance": round(float(vals[2]), 6),
                "mean_importance": round(mean_v, 6),
                "std_importance": round(std_v, 6),
                "cv_importance": round(cv_v, 4),
                "min_importance": round(float(np.min(vals)), 6),
                "max_importance": round(float(np.max(vals)), 6),
                "mean_share_pct": round(float(np.mean(shares)), 4),
                "fold1_rank": int(rnks[0]),
                "fold2_rank": int(rnks[1]),
                "fold3_rank": int(rnks[2]),
                "mean_rank": round(float(np.mean(rnks)), 2),
                "rank_min": int(np.min(rnks)),
                "rank_max": int(np.max(rnks)),
                "rank_range": rank_span,
                "stability_classification": stab_cls,
            }
            if mname == "LogisticRegression":
                # Check sign consistency for extreme pole classes D vs ESCS+
                d_signs = [int(np.sign(logreg_class_coefs[f].loc["D", str(fname)])) for f in (1, 2, 3)]
                e_signs = [int(np.sign(logreg_class_coefs[f].loc["ESCS+", str(fname)])) for f in (1, 2, 3)]
                rec_s["coef_D_mean"] = round(float(np.mean([logreg_class_coefs[f].loc["D", str(fname)] for f in (1, 2, 3)])), 4)
                rec_s["coef_ESCS+_mean"] = round(float(np.mean([logreg_class_coefs[f].loc["ESCS+", str(fname)] for f in (1, 2, 3)])), 4)
                rec_s["coef_D_sign_consistent_3folds"] = len(set(d_signs)) == 1 and d_signs[0] != 0
                rec_s["coef_ESCS+_sign_consistent_3folds"] = len(set(e_signs)) == 1 and e_signs[0] != 0
            else:
                rec_s["coef_D_mean"] = np.nan
                rec_s["coef_ESCS+_mean"] = np.nan
                rec_s["coef_D_sign_consistent_3folds"] = np.nan
                rec_s["coef_ESCS+_sign_consistent_3folds"] = np.nan
            stab_rows.append(rec_s)

    stab_df = pd.DataFrame(stab_rows).sort_values(
        ["model_name", "mean_rank", "feature_name"]
    ).reset_index(drop=True)
    return long_df, stab_df, model_corr_summary


def analyze_errors_cyclones_basins_platforms(
    prim42: pd.DataFrame,
    oof42: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Compute per-cyclone, per-basin, per-platform, ordinal-error, and ESCS+ analyses on Protocol A."""
    p6_oof = oof42[oof42["experiment_arm"] == "primary_6class"].copy()
    p6_oof = p6_oof.merge(
        prim42[["academic_sample_id", "cyclone_name", "basin", "year", "satellite_platform", "assigned_test_fold"]],
        on="academic_sample_id",
        how="left",
    )
    p6_oof["true_rank"] = p6_oof["y_true"].map(STAGE_RANK)
    p6_oof["pred_rank"] = p6_oof["y_pred"].map(STAGE_RANK)
    p6_oof["abs_stage_error"] = (p6_oof["pred_rank"] - p6_oof["true_rank"]).abs()

    # 1. Cyclone-level error analysis table (30 cyclones x 4 models = 120 rows)
    cyc_rows: list[dict[str, Any]] = []
    for mname in MODEL_ORDER:
        msub = p6_oof[p6_oof["model_name"] == mname]
        for cid, grp in msub.groupby("cyclone_id", sort=True):
            grp_s = grp.sort_values("academic_sample_id")
            n_obs = int(len(grp_s))
            n_ok = int(grp_s["is_correct"].sum())
            true_cls = list(grp_s["y_true"].astype(str))
            pred_cls = list(grp_s["y_pred"].astype(str))
            err_sids = list(grp_s.loc[~grp_s["is_correct"], "academic_sample_id"].astype(str))
            cyc_rows.append(
                {
                    "model_name": mname,
                    "cyclone_id": str(cid),
                    "cyclone_name": str(grp_s["cyclone_name"].iloc[0]),
                    "basin": str(grp_s["basin"].iloc[0]),
                    "year": int(grp_s["year"].iloc[0]),
                    "satellite_platforms": ";".join(sorted(set(grp_s["satellite_platform"].astype(str)))),
                    "assigned_test_fold": int(grp_s["assigned_test_fold"].iloc[0]),
                    "n_observations": n_obs,
                    "is_multiclass_cyclone": bool(len(set(true_cls)) > 1),
                    "n_correct": n_ok,
                    "cyclone_accuracy": round(n_ok / n_obs, 4),
                    "mean_abs_stage_error": round(float(grp_s["abs_stage_error"].mean()), 4),
                    "sample_ids": ";".join(grp_s["academic_sample_id"].astype(str)),
                    "y_true_sequence": ";".join(true_cls),
                    "y_pred_sequence": ";".join(pred_cls),
                    "misclassified_sample_ids": ";".join(err_sids),
                }
            )
    cyc_df = pd.DataFrame(cyc_rows).sort_values(["model_name", "cyclone_id"]).reset_index(drop=True)

    # 2. Basin & platform subgroup metrics (reporting BOTH observation and independent cyclone support!)
    def _subgroup_eval(col_name: str, val: str) -> dict[str, Any]:
        meta_sub = prim42[prim42[col_name] == val]
        present_classes = [c for c in CLASS_ORDER if c in set(meta_sub["classification_label"])]
        class_obs = {c: int((meta_sub["classification_label"] == c).sum()) for c in CLASS_ORDER}
        class_cyc = {c: int(meta_sub.loc[meta_sub["classification_label"] == c, "cyclone_id"].nunique()) for c in CLASS_ORDER}
        models_out: dict[str, Any] = {}
        for mname in MODEL_ORDER:
            sub = p6_oof[(p6_oof["model_name"] == mname) & (p6_oof[col_name] == val)]
            yt = sub["y_true"].to_numpy()
            yp = sub["y_pred"].to_numpy()
            n_ok = int((yt == yp).sum())
            # Note: compute balanced_acc & macro_f1 ONLY over classes actually present in this subgroup
            models_out[mname] = {
                "n_observations": int(len(sub)),
                "n_independent_cyclones": int(sub["cyclone_id"].nunique()),
                "n_correct": n_ok,
                "accuracy": round(float(accuracy_score(yt, yp)), 4),
                "balanced_accuracy_present_classes": round(float(balanced_accuracy_score(yt, yp)), 4),
                "macro_f1_present_classes": round(
                    float(f1_score(yt, yp, labels=present_classes, average="macro", zero_division=0)), 4
                ),
                "mean_abs_stage_error": round(float(sub["abs_stage_error"].mean()), 4),
            }
        return {
            "subgroup_column": col_name,
            "subgroup_value": val,
            "n_observations": int(len(meta_sub)),
            "n_independent_cyclones": int(meta_sub["cyclone_id"].nunique()),
            "present_classes": present_classes,
            "missing_classes": [c for c in CLASS_ORDER if c not in present_classes],
            "class_support_observations": class_obs,
            "class_support_cyclones": class_cyc,
            "models": models_out,
        }

    basin_plat = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "protocol_id": "PROTOCOL_A_PRIMARY",
        "total_observations": int(len(prim42)),
        "total_independent_cyclones": int(prim42["cyclone_id"].nunique()),
        "basins": {b: _subgroup_eval("basin", b) for b in ("BOB", "AS")},
        "platforms": {p: _subgroup_eval("satellite_platform", p) for p in ("INSAT-3D", "INSAT-3DR")},
    }

    # 3. Confused class pairs, ordinal error distribution, & ESCS+ isolated summary
    confused_pairs: dict[str, list[dict[str, Any]]] = {}
    ordinal_dist: dict[str, dict[str, Any]] = {}
    for mname in MODEL_ORDER:
        sub = p6_oof[p6_oof["model_name"] == mname]
        errs = sub[~sub["is_correct"]]
        pair_cnts = errs.groupby(["y_true", "y_pred"]).size().sort_values(ascending=False)
        confused_pairs[mname] = [
            {"true_class": str(t), "pred_class": str(p), "count": int(cnt)}
            for (t, p), cnt in pair_cnts.items()
        ]
        vc = sub["abs_stage_error"].value_counts().sort_index()
        ordinal_dist[mname] = {
            "exact_0": int(vc.get(0, 0)),
            "adjacent_1": int(vc.get(1, 0)),
            "two_stages_2": int(vc.get(2, 0)),
            "three_plus_stages": int(sum(int(v) for k, v in vc.items() if int(k) >= 3)),
            "mean_abs_stage_error": round(float(sub["abs_stage_error"].mean()), 4),
        }

    # ESCS+ deep dive (5 obs across 3 cyclones)
    escs_rows = p6_oof[p6_oof["y_true"] == "ESCS+"].sort_values(["academic_sample_id", "model_name"])
    escs_samples: list[dict[str, Any]] = []
    for sid, grp in escs_rows.groupby("academic_sample_id", sort=True):
        r0 = grp.iloc[0]
        preds = {str(r["model_name"]): str(r["y_pred"]) for _, r in grp.iterrows()}
        escs_samples.append(
            {
                "academic_sample_id": str(sid),
                "cyclone_id": str(r0["cyclone_id"]),
                "cyclone_name": str(r0["cyclone_name"]),
                "basin": str(r0["basin"]),
                "fold_number": int(r0["fold_number"]),
                "predictions": preds,
            }
        )

    extra_analysis = {
        "confused_pairs": confused_pairs,
        "ordinal_error_distribution": ordinal_dist,
        "escs_plus_samples": escs_samples,
    }
    return cyc_df, basin_plat, extra_analysis


def _generate_phase3d_visualizations(
    prim42: pd.DataFrame,
    oof42: pd.DataFrame,
    metrics42: dict[str, Any],
    stab_df: pd.DataFrame,
    basin_plat: dict[str, Any],
    extra: dict[str, Any],
) -> list[str]:
    """Generate all 6 required Phase 3D visual outputs with explicit sample/cyclone support."""
    OUT_PHASE3D_VIZ_DIR.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    p6_models = metrics42["primary_6class"]["models"]
    p5_models = metrics42["secondary_5class_diagnostic"]["models"]

    obs_sup = {c: int((prim42["classification_label"] == c).sum()) for c in CLASS_ORDER}
    cyc_sup = {c: int(prim42.loc[prim42["classification_label"] == c, "cyclone_id"].nunique()) for c in CLASS_ORDER}
    cls_labels_with_support = [f"{c}\n(n={obs_sup[c]}, c={cyc_sup[c]})" for c in CLASS_ORDER]

    # 1. Pooled OOF Confusion Matrix Grid (All 4 Models, Protocol A 6-class, n=42)
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 11.2), dpi=160)
    for ax, mname in zip(axes.flat, MODEL_ORDER):
        mres = p6_models[mname]["pooled_oof_metrics"]
        cm_arr = np.asarray(mres["confusion_matrix"], dtype=int)
        im = ax.imshow(cm_arr, interpolation="nearest", cmap="Blues", vmin=0, vmax=max(9, cm_arr.max()))
        ax.set_xticks(np.arange(len(CLASS_ORDER)))
        ax.set_yticks(np.arange(len(CLASS_ORDER)))
        ax.set_xticklabels(CLASS_ORDER, fontsize=8.5)
        ax.set_yticklabels([f"{c} (n={obs_sup[c]})" for c in CLASS_ORDER], fontsize=8.5)
        ax.set_xlabel("Predicted Class", fontsize=9)
        ax.set_ylabel("True IMD Class (obs support)", fontsize=9)
        ax.set_title(
            f"{mname}\nAcc={mres['overall_accuracy']:.3f} | BalAcc={mres['balanced_accuracy']:.3f} | Macro-F1={mres['macro_f1']:.3f}",
            fontsize=9.5,
            pad=8,
        )
        thresh = cm_arr.max() / 2.0 if cm_arr.max() > 0 else 0.5
        for i in range(cm_arr.shape[0]):
            for j in range(cm_arr.shape[1]):
                ax.text(
                    j,
                    i,
                    str(cm_arr[i, j]),
                    ha="center",
                    va="center",
                    color="white" if cm_arr[i, j] > thresh else "black",
                    fontsize=8.5,
                    fontweight="bold" if i == j else "normal",
                )
    fig.suptitle(
        "Phase 3D — Protocol A Pooled OOF 6-Class Confusion Matrices (n=42 obs, 30 cyclones)",
        fontsize=12.5,
        y=0.98,
    )
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.95])
    p1 = OUT_PHASE3D_VIZ_DIR / "phase3d_pooled_oof_confusion_matrices.png"
    fig.savefig(p1, bbox_inches="tight")
    plt.close(fig)
    generated.append(p1.relative_to(REPO_ROOT).as_posix())

    # 2. Per-Class Precision / Recall / F1 Visualization with support labels
    fig, axes = plt.subplots(1, 3, figsize=(16.5, 5.4), dpi=160, sharey=True)
    x = np.arange(len(CLASS_ORDER))
    width = 0.25
    colors = {"LogisticRegression": "#1f77b4", "RandomForestClassifier": "#2ca02c", "SVC": "#d95f02"}
    for ax, metric_key, title_txt in (
        (axes[0], "precision", "Per-Class Precision"),
        (axes[1], "recall", "Per-Class Recall"),
        (axes[2], "f1_score", "Per-Class F1-Score"),
    ):
        for offset_i, mname in enumerate(LEARNED_MODELS):
            vals = [p6_models[mname]["pooled_oof_metrics"]["per_class"][c][metric_key] for c in CLASS_ORDER]
            bars = ax.bar(
                x + (offset_i - 1) * width,
                vals,
                width=width,
                label=SHORT_MODEL_NAMES[mname],
                color=colors[mname],
                alpha=0.88,
            )
            for b in bars:
                h_val = b.get_height()
                if h_val > 0:
                    ax.text(
                        b.get_x() + b.get_width() / 2.0,
                        h_val + 0.015,
                        f"{h_val:.2f}",
                        ha="center",
                        va="bottom",
                        fontsize=7,
                        rotation=90,
                    )
        ax.set_xticks(x)
        ax.set_xticklabels(cls_labels_with_support, fontsize=8)
        ax.set_ylim(0.0, 0.85)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.set_title(title_txt, fontsize=10.5)
        ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("Score (Pooled OOF, Protocol A n=42)", fontsize=9.5)
    fig.suptitle(
        "Phase 3D — Per-Class Precision, Recall & F1 with Observation (n) and Cyclone (c) Support",
        fontsize=12,
        y=1.01,
    )
    fig.tight_layout()
    p2 = OUT_PHASE3D_VIZ_DIR / "phase3d_per_class_prf1.png"
    fig.savefig(p2, bbox_inches="tight")
    plt.close(fig)
    generated.append(p2.relative_to(REPO_ROOT).as_posix())

    # 3. Fold-Wise Performance Comparison (Folds 1..3 + Pooled OOF, with train/test support labels)
    fig, axes = plt.subplots(1, 2, figsize=(14.0, 5.2), dpi=160, sharey=True)
    fold_x_labels = [
        f"Fold {fd['fold_number']}\n(tr={fd['train_obs']}/{fd['train_cyclones']}c\nte={fd['test_obs']}/{fd['test_cyclones']}c)"
        for fd in p6_models["LogisticRegression"]["fold_metrics"]
    ] + ["Pooled OOF\n(n=42, 30c)"]
    fx = np.arange(len(fold_x_labels))
    fw = 0.20
    all_colors = {"DummyClassifier": "#7f7f7f", **colors}
    for ax, met_key, met_title in (
        (axes[0], "overall_accuracy", "Accuracy by Fold vs. Pooled OOF"),
        (axes[1], "macro_f1", "Macro-F1 by Fold vs. Pooled OOF"),
    ):
        for idx_m, mname in enumerate(MODEL_ORDER):
            f_vals = [fd[met_key] for fd in p6_models[mname]["fold_metrics"]]
            f_vals.append(p6_models[mname]["pooled_oof_metrics"][met_key])
            ax.bar(
                fx + (idx_m - 1.5) * fw,
                f_vals,
                width=fw,
                label=SHORT_MODEL_NAMES[mname],
                color=all_colors[mname],
                alpha=0.88,
            )
        ax.axvline(2.5, color="black", linestyle="--", linewidth=0.9, alpha=0.6)
        ax.set_xticks(fx)
        ax.set_xticklabels(fold_x_labels, fontsize=8.5)
        ax.set_ylim(0.0, 0.42)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.set_title(met_title, fontsize=10.5)
        ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("Score (Protocol A, 6-Class Primary)", fontsize=9.5)
    fig.suptitle(
        "Phase 3D — Fold-Wise Performance Variance vs. Pooled OOF (Train/Test Support Annotated)",
        fontsize=12,
        y=1.01,
    )
    fig.tight_layout()
    p3 = OUT_PHASE3D_VIZ_DIR / "phase3d_fold_performance_comparison.png"
    fig.savefig(p3, bbox_inches="tight")
    plt.close(fig)
    generated.append(p3.relative_to(REPO_ROOT).as_posix())

    # 4. Feature Importance Stability Plot (Top 15 RF Gini + Top 15 LogReg |coef| across 3 training folds)
    fig, axes = plt.subplots(1, 2, figsize=(15.5, 7.0), dpi=160)
    for ax, mname, xlabel, col_hex in (
        (axes[0], "RandomForestClassifier", "RF Training-Fold Gini Importance (mean ± range)", "#2ca02c"),
        (axes[1], "LogisticRegression", "LogReg Mean |Std. Coef| Across Classes (mean ± range)", "#1f77b4"),
    ):
        top15 = (
            stab_df[stab_df["model_name"] == mname]
            .sort_values("mean_importance", ascending=False)
            .head(15)
            .iloc[::-1]
        )
        y_pos = np.arange(len(top15))
        means = top15["mean_importance"].to_numpy()
        low_err = means - top15["min_importance"].to_numpy()
        high_err = top15["max_importance"].to_numpy() - means
        ax.barh(y_pos, means, xerr=[low_err, high_err], color=col_hex, alpha=0.65, capsize=3, height=0.65)
        for fk, mk, mc in (("fold1_importance", "o", "#111111"), ("fold2_importance", "s", "#d62728"), ("fold3_importance", "^", "#9467bd")):
            ax.scatter(top15[fk].to_numpy(), y_pos, marker=mk, s=26, color=mc, zorder=4, label=fk.replace("_importance", "").title())
        ylabels = [
            f"{row['feature_name']} (r={int(row['rank_min'])}..{int(row['rank_max'])})"
            for _, row in top15.iterrows()
        ]
        ax.set_yticks(y_pos)
        ax.set_yticklabels(ylabels, fontsize=8)
        ax.set_xlabel(xlabel, fontsize=9)
        ax.grid(axis="x", linestyle=":", alpha=0.5)
        ax.set_title(f"{mname} Top-15 Features (n_train=27–29/fold)", fontsize=10)
        ax.legend(fontsize=8, loc="lower right")
    fig.suptitle(
        "Phase 3D — Training-Fold-Only Feature Importance Stability Across Folds 1–3 (Protocol A)",
        fontsize=12,
        y=0.99,
    )
    fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.96])
    p4 = OUT_PHASE3D_VIZ_DIR / "phase3d_feature_importance_stability.png"
    fig.savefig(p4, bbox_inches="tight")
    plt.close(fig)
    generated.append(p4.relative_to(REPO_ROOT).as_posix())

    # 5. Basin and Platform Performance Summaries (with obs/cyclone support + class coverage)
    fig, axes = plt.subplots(1, 2, figsize=(14.2, 5.2), dpi=160, sharey=True)
    bob = basin_plat["basins"]["BOB"]
    as_b = basin_plat["basins"]["AS"]
    d3 = basin_plat["platforms"]["INSAT-3D"]
    d3r = basin_plat["platforms"]["INSAT-3DR"]

    subgroups_panels = [
        (
            axes[0],
            [bob, as_b],
            [
                f"Bay of Bengal (BOB)\nn={bob['n_observations']} obs, c={bob['n_independent_cyclones']} cyc\n(6/6 classes)",
                f"Arabian Sea (AS)\nn={as_b['n_observations']} obs, c={as_b['n_independent_cyclones']} cyc\n(6/6 classes)",
            ],
            "Performance by Ocean Basin (Accuracy)",
        ),
        (
            axes[1],
            [d3, d3r],
            [
                f"INSAT-3D (2016–2023)\nn={d3['n_observations']} obs, c={d3['n_independent_cyclones']} cyc\n(6/6 classes)",
                f"INSAT-3DR (2024–2025)\nn={d3r['n_observations']} obs, c={d3r['n_independent_cyclones']} cyc\n(D..SCS only; 0 VSCS/ESCS+)",
            ],
            "Performance by Satellite Platform (Accuracy)",
        ),
    ]
    for ax, sgs, xlbls, ptitle in subgroups_panels:
        sx = np.arange(len(sgs))
        sw = 0.19
        for idx_m, mname in enumerate(MODEL_ORDER):
            vals = [sg["models"][mname]["accuracy"] for sg in sgs]
            bars = ax.bar(
                sx + (idx_m - 1.5) * sw,
                vals,
                width=sw,
                label=SHORT_MODEL_NAMES[mname],
                color=all_colors[mname],
                alpha=0.88,
            )
            for b in bars:
                hv = b.get_height()
                ax.text(b.get_x() + b.get_width() / 2.0, hv + 0.01, f"{hv:.2f}", ha="center", va="bottom", fontsize=7.5)
        ax.set_xticks(sx)
        ax.set_xticklabels(xlbls, fontsize=8.5)
        ax.set_ylim(0.0, 0.55)
        ax.grid(axis="y", linestyle=":", alpha=0.5)
        ax.set_title(ptitle, fontsize=10.5)
        ax.legend(fontsize=8, loc="upper left")
    axes[0].set_ylabel("Subgroup OOF Accuracy (Protocol A, n=42)", fontsize=9.5)
    fig.suptitle(
        "Phase 3D — Subgroup Generalization by Basin & Satellite Platform (with Observation & Cyclone Support)",
        fontsize=11.5,
        y=1.01,
    )
    fig.tight_layout()
    p5 = OUT_PHASE3D_VIZ_DIR / "phase3d_basin_platform_performance.png"
    fig.savefig(p5, bbox_inches="tight")
    plt.close(fig)
    generated.append(p5.relative_to(REPO_ROOT).as_posix())

    # 6. Misclassification Ordinal Distance & 6-Class vs 5-Class Diagnostic Comparison
    fig, axes = plt.subplots(1, 2, figsize=(14.5, 5.2), dpi=160)
    ord_cats = ["exact_0", "adjacent_1", "two_stages_2", "three_plus_stages"]
    ord_labels = ["Exact (0)", "±1 Stage", "±2 Stages", ">=3 Stages"]
    ox = np.arange(len(MODEL_ORDER))
    bottom = np.zeros(len(MODEL_ORDER))
    ord_colors = ["#2ca02c", "#6baed6", "#fd8d3c", "#d62728"]
    for oc_key, oc_lbl, oc_col in zip(ord_cats, ord_labels, ord_colors):
        cnts = np.array([extra["ordinal_error_distribution"][m][oc_key] for m in MODEL_ORDER], dtype=float)
        bars = axes[0].bar(ox, cnts, bottom=bottom, label=oc_lbl, color=oc_col, width=0.52, alpha=0.88)
        for i, cval in enumerate(cnts):
            if cval >= 3:
                axes[0].text(ox[i], bottom[i] + cval / 2.0, f"{int(cval)}", ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
        bottom += cnts
    axes[0].set_xticks(ox)
    axes[0].set_xticklabels([f"{SHORT_MODEL_NAMES[m]}\n(mean |Δ|={extra['ordinal_error_distribution'][m]['mean_abs_stage_error']:.2f})" for m in MODEL_ORDER], fontsize=8.5)
    axes[0].set_ylim(0.0, 52.0)
    axes[0].set_ylabel("Observation Count (out of n=42)", fontsize=9.5)
    axes[0].set_title("Ordinal Severity of OOF Classification Errors (6-Class)", fontsize=10.5)
    axes[0].legend(fontsize=8, loc="upper center", ncol=4)
    axes[0].grid(axis="y", linestyle=":", alpha=0.5)

    # Panel B: 6-Class Primary vs 5-Class Secondary Diagnostic Macro-F1
    f1_6 = [p6_models[m]["pooled_oof_metrics"]["macro_f1"] for m in MODEL_ORDER]
    f1_5 = [p5_models[m]["pooled_oof_metrics"]["macro_f1"] for m in MODEL_ORDER]
    bw = 0.34
    b6 = axes[1].bar(ox - bw / 2, f1_6, width=bw, label="Primary 6-Class (ESCS+: n=5, c=3)", color="#4c72b0", alpha=0.88)
    b5 = axes[1].bar(ox + bw / 2, f1_5, width=bw, label="Diagnostic 5-Class (VSCS+: n=12, c=7)", color="#dd8452", alpha=0.88)
    for b in list(b6) + list(b5):
        hv = b.get_height()
        axes[1].text(b.get_x() + b.get_width() / 2.0, hv + 0.01, f"{hv:.3f}", ha="center", va="bottom", fontsize=8)
    axes[1].set_xticks(ox)
    axes[1].set_xticklabels([SHORT_MODEL_NAMES[m] for m in MODEL_ORDER], fontsize=9)
    axes[1].set_ylim(0.0, 0.48)
    axes[1].set_ylabel("Pooled OOF Macro-F1 (n=42)", fontsize=9.5)
    axes[1].set_title("Primary 6-Class vs. Diagnostic 5-Class Macro-F1 (n=42)", fontsize=10.5)
    axes[1].legend(fontsize=8, loc="upper left")
    axes[1].grid(axis="y", linestyle=":", alpha=0.5)

    fig.suptitle("Phase 3D — Misclassification Structure & 6-Class vs. 5-Class Comparison (Protocol A, n=42)", fontsize=11.5, y=1.01)
    fig.tight_layout()
    p6 = OUT_PHASE3D_VIZ_DIR / "phase3d_misclassification_analysis.png"
    fig.savefig(p6, bbox_inches="tight")
    plt.close(fig)
    generated.append(p6.relative_to(REPO_ROOT).as_posix())

    return generated


def _write_phase3d_markdown_reports(
    prim42: pd.DataFrame,
    metrics42: dict[str, Any],
    metrics43: dict[str, Any],
    stab_df: pd.DataFrame,
    model_corr_summary: dict[str, Any],
    cyc_df: pd.DataFrame,
    basin_plat: dict[str, Any],
    extra: dict[str, Any],
    viz_paths: list[str],
) -> None:
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    p6 = metrics42["primary_6class"]["models"]
    p5 = metrics42["secondary_5class_diagnostic"]["models"]
    p6_43 = metrics43["primary_6class"]["models"]

    # 1. Model Interpretation & Robustness Report
    interp_lines: list[str] = [
        "# CycloneAI — Phase 3D Model Interpretation & Robustness Report",
        "",
        f"- **Generated (UTC):** `{now_utc}`",
        "- **Fixed Primary Reference (Protocol A):** `42` observations across `30` independent cyclones, 6-class (`D, DD, CS, SCS, VSCS, ESCS+`), `37` non-leaky Kelvin features, unmodified Phase 3B.4 3-fold cyclone-grouped splits.",
        "- **Reference Macro-F1 Baselines Preserved:** `RandomForestClassifier = 0.2108`, `LogisticRegression = 0.1967`, `SVC = 0.1500`, `DummyClassifier = 0.0588`.",
        "- **Leakage Guard:** Training-fold-only model fits matched Phase 3C.2/3C.3 OOF predictions 100%; held-out test labels and OOF outputs were NEVER used for feature importance, scaling, or coefficient estimation. `SVC` (`kernel='rbf', probability=False`) has no linear coefficients and is excluded from feature-weight plots.",
        "",
        "## 1. Training-Fold-Only Feature Importance & Cross-Fold Stability",
        "",
        "### Cross-Fold Rank Correlation (Pairwise Spearman $\\rho$ Across Training Folds 1–3)",
        "",
        "| Model | Spearman(F1, F2) | Spearman(F1, F3) | Spearman(F2, F3) | Mean Pairwise Spearman |",
        "|---|---:|---:|---:|---:|",
    ]
    for mname in ("RandomForestClassifier", "LogisticRegression"):
        sc = model_corr_summary[mname]
        interp_lines.append(
            f"| `{mname}` | `{sc['spearman_f1_f2']:.4f}` | `{sc['spearman_f1_f3']:.4f}` | `{sc['spearman_f2_f3']:.4f}` | `{sc['mean_pairwise_spearman']:.4f}` |"
        )

    for mname, lbl in (("RandomForestClassifier", "Gini Importance"), ("LogisticRegression", "Mean |Std. Coef|")):
        sub = stab_df[stab_df["model_name"] == mname].sort_values("mean_importance", ascending=False)
        interp_lines.extend(
            [
                "",
                f"### Top-10 Features & Fold Stability — `{mname}` (`{lbl}`)",
                "",
                "| Feature | Mean Imp | Std | CV | Fold Ranks (`F1/F2/F3`) | Rank Range | Stability |",
                "|---|---:|---:|---:|---|---:|---|",
            ]
        )
        for _, r in sub.head(10).iterrows():
            interp_lines.append(
                f"| `{r['feature_name']}` | `{r['mean_importance']:.4f}` | `{r['std_importance']:.4f}` | `{r['cv_importance']:.2f}` | "
                f"`{int(r['fold1_rank'])}/{int(r['fold2_rank'])}/{int(r['fold3_rank'])}` | `{int(r['rank_range'])}` | `{r['stability_classification']}` |"
            )

        unstable = sub[sub["stability_classification"] == "HIGHLY_UNSTABLE_FOLD_DEPENDENT"].sort_values("rank_range", ascending=False)
        interp_lines.extend(
            [
                "",
                f"- **High-Variance / Fold-Dependent Features (`{mname}`):** `{len(unstable)}/37` features show high rank swing or fold CV (`rank_range > 12` or `CV >= 0.50`). Top examples by rank swing: "
                + ", ".join(
                    f"`{r['feature_name']}` (ranks `{int(r['fold1_rank'])}/{int(r['fold2_rank'])}/{int(r['fold3_rank'])}`, span `{int(r['rank_range'])}`)"
                    for _, r in unstable.head(5).iterrows()
                )
                + ".",
            ]
        )

    # Logistic Regression directional sign consistency D vs ESCS+
    lr_sub = stab_df[stab_df["model_name"] == "LogisticRegression"].sort_values("mean_importance", ascending=False)
    consistent_lr = lr_sub[(lr_sub["coef_D_sign_consistent_3folds"] == True) & (lr_sub["coef_ESCS+_sign_consistent_3folds"] == True)].head(8)
    interp_lines.extend(
        [
            "",
            "### Logistic Regression Directional Coef Check (`D` vs `ESCS+` Across All 3 Training Folds)",
            "",
            "Features whose standardized coefficients keep the **same sign across all 3 training folds** for both `D` and `ESCS+`:",
            "",
            "| Feature | Mean Coef `D` | Mean Coef `ESCS+` | Mean `|Coef|` Rank |",
            "|---|---:|---:|---:|",
        ]
    )
    for _, r in consistent_lr.iterrows():
        interp_lines.append(
            f"| `{r['feature_name']}` | `{r['coef_D_mean']:+.4f}` | `{r['coef_ESCS+_mean']:+.4f}` | `{r['mean_rank']:.1f}` |"
        )

    # Section 2: Small cyclone sample effect & ESCS+
    interp_lines.extend(
        [
            "",
            "## 2. Small Cyclone Sample Size Effect & Dedicated `ESCS+` Analysis",
            "",
            "- **Observation vs. Independent Cyclone Distinction:** Although Protocol A has `42` observations, they arise from only **`30` independent cyclone systems** (`8` systems are multi-observation & multi-class). Removing 1 cyclone (`1–3` observations) shifts training-fold class priors and boundary geometry noticeably (`n_train = 27–29`, `19–21` cyclones).",
            "- **`ESCS+` Bottleneck (`5` observations across ONLY `3` independent cyclones):**",
            "  - In every CV fold, **only `2` `ESCS+` cyclones (`3–4` observations)** exist in training (`2019_02 Fani`, `2019_07 KYAAR`, `2020_01 AMPHAN` rotate 1 in test / 2 in train).",
            "  - **Held-out OOF behavior on all 5 `ESCS+` observations:**",
            "",
            "| Sample ID | Cyclone | Basin | Test Fold | Dummy | LogReg | RF | SVC |",
            "|---|---|---|---:|---|---|---|---|",
        ]
    )
    for es in extra["escs_plus_samples"]:
        pr = es["predictions"]
        interp_lines.append(
            f"| `{es['academic_sample_id']}` | `{es['cyclone_id']} {es['cyclone_name']}` | `{es['basin']}` | `{es['fold_number']}` | "
            f"`{pr['DummyClassifier']}` | `{pr['LogisticRegression']}` | `{pr['RandomForestClassifier']}` | `{pr['SVC']}` |"
        )
    interp_lines.extend(
        [
            "",
            "- Notice `LogisticRegression` predicts **`VSCS` on `4/5` `ESCS+` cases** (adjacent intensity band, `0.0000` recall on exact `ESCS+`), whereas `RandomForestClassifier` recovers **`2/5` (`0.4000` recall)** by splitting on sharp core temperature thresholds—highlighting severe fold sensitivity when `n_test(ESCS+) = 1` cyclone.",
            "",
            "## 3. Primary Six-Class vs. Secondary Five-Class Diagnostic Comparison (`Protocol A, n=42`)",
            "",
            "| Model | 6-Class Acc | 5-Class Acc | Δ Acc | 6-Class Macro-F1 | 5-Class Macro-F1 | Δ Macro-F1 | `VSCS+` (5-Class) F1 (`n=12, c=7`) |",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for mname in MODEL_ORDER:
        m6 = p6[mname]["pooled_oof_metrics"]
        m5 = p5[mname]["pooled_oof_metrics"]
        v5_f1 = m5["per_class"]["VSCS+"]["f1_score"]
        interp_lines.append(
            f"| `{mname}` | `{m6['overall_accuracy']:.4f}` | `{m5['overall_accuracy']:.4f}` | `{m5['overall_accuracy'] - m6['overall_accuracy']:+.4f}` | "
            f"`{m6['macro_f1']:.4f}` | `{m5['macro_f1']:.4f}` | `{m5['macro_f1'] - m6['macro_f1']:+.4f}` | `{v5_f1:.4f}` |"
        )
    interp_lines.extend(
        [
            "",
            "- Merging rare `ESCS+` (`5` obs / `3` cyc) with adjacent `VSCS` (`7` obs / `6` cyc) into `VSCS+` (`12` obs / `7` independent cyc) resolves the extreme tail-split boundary (`VSCS+` F1 jumps to `0.6364` in `LogisticRegression` and `0.6087` in `RandomForestClassifier`, doubling overall Macro-F1 from `0.1967` -> `0.3798`).",
            "- *(Protocol B `n=43` sensitivity note kept strictly separate: `RF` Macro-F1 `0.2905`, `LogReg` `0.2667`, `SVC` `0.2325` — differs due to both `ACAD_05` and separate fold allocation.)*",
            "",
            "## 4. Generated Visualizations",
            "",
        ]
    )
    for vp in viz_paths:
        interp_lines.append(f"- [{Path(vp).name}](file:///c:/vscode/projects/Supervised/{vp})")

    OUT_PHASE3D_MODEL_INTERP_MD.write_text("\n".join(interp_lines) + "\n", encoding="utf-8")

    # 2. Detailed Error Analysis Report
    err_lines: list[str] = [
        "# CycloneAI — Phase 3D Detailed Error Analysis Report (Protocol A, `n=42`)",
        "",
        f"- **Generated (UTC):** `{now_utc}`",
        "- **Scope:** Genuine OOF predictions from Protocol A (`n=42` obs across `30` independent cyclones, 6-class primary target).",
        "",
        "## 1. Per-Class Error & Support Breakdown",
        "",
        "| Class | Obs (`n`) | Indep. Cyc (`c`) | Dummy F1 | LogReg P / R / F1 | RF P / R / F1 | SVC P / R / F1 |",
        "|---|---:|---:|---:|---|---|---|",
    ]
    for c in CLASS_ORDER:
        n_obs = int((prim42["classification_label"] == c).sum())
        n_cyc = int(prim42.loc[prim42["classification_label"] == c, "cyclone_id"].nunique())
        df1 = p6["DummyClassifier"]["pooled_oof_metrics"]["per_class"][c]["f1_score"]
        lr_c = p6["LogisticRegression"]["pooled_oof_metrics"]["per_class"][c]
        rf_c = p6["RandomForestClassifier"]["pooled_oof_metrics"]["per_class"][c]
        sv_c = p6["SVC"]["pooled_oof_metrics"]["per_class"][c]
        err_lines.append(
            f"| `{c}` | `{n_obs}` | `{n_cyc}` | `{df1:.3f}` | "
            f"`{lr_c['precision']:.2f} / {lr_c['recall']:.2f} / {lr_c['f1_score']:.2f}` | "
            f"`{rf_c['precision']:.2f} / {rf_c['recall']:.2f} / {rf_c['f1_score']:.2f}` | "
            f"`{sv_c['precision']:.2f} / {sv_c['recall']:.2f} / {sv_c['f1_score']:.2f}` |"
        )

    err_lines.extend(
        [
            "",
            "## 2. Ordinal Error Severity & Top Confused Class Pairs",
            "",
            "| Model | Exact (`0`) | ±1 Stage | ±2 Stages | >=3 Stages | Mean `|Stage Diff|` | Top Confused Pairs (`True -> Pred: Count`) |",
            "|---|---:|---:|---:|---:|---:|---|",
        ]
    )
    for mname in MODEL_ORDER:
        od = extra["ordinal_error_distribution"][mname]
        top_pairs = ", ".join(
            f"`{cp['true_class']}->{cp['pred_class']}: {cp['count']}`"
            for cp in extra["confused_pairs"][mname][:4]
        )
        err_lines.append(
            f"| `{mname}` | `{od['exact_0']}` | `{od['adjacent_1']}` | `{od['two_stages_2']}` | `{od['three_plus_stages']}` | `{od['mean_abs_stage_error']:.2f}` | {top_pairs} |"
        )

    err_lines.extend(
        [
            "",
            "## 3. Subgroup Generalization: Ocean Basin & Satellite Platform",
            "",
            "| Subgroup | Obs (`n`) | Indep. Cyc (`c`) | Classes Covered | Dummy Acc | LogReg Acc / BalAcc | RF Acc / BalAcc | SVC Acc / BalAcc |",
            "|---|---:|---:|---|---:|---|---|---|",
        ]
    )
    for sg in (
        basin_plat["basins"]["BOB"],
        basin_plat["basins"]["AS"],
        basin_plat["platforms"]["INSAT-3D"],
        basin_plat["platforms"]["INSAT-3DR"],
    ):
        md = sg["models"]
        err_lines.append(
            f"| `{sg['subgroup_column']}={sg['subgroup_value']}` | `{sg['n_observations']}` | `{sg['n_independent_cyclones']}` | "
            f"`{','.join(sg['present_classes'])}` | `{md['DummyClassifier']['accuracy']:.3f}` | "
            f"`{md['LogisticRegression']['accuracy']:.3f} / {md['LogisticRegression']['balanced_accuracy_present_classes']:.3f}` | "
            f"`{md['RandomForestClassifier']['accuracy']:.3f} / {md['RandomForestClassifier']['balanced_accuracy_present_classes']:.3f}` | "
            f"`{md['SVC']['accuracy']:.3f} / {md['SVC']['balanced_accuracy_present_classes']:.3f}` |"
        )

    err_lines.extend(
        [
            "",
            "- **Platform Composition Confound (`INSAT-3D` vs `INSAT-3DR`):** `INSAT-3DR` (`2024–2025`, `9` obs across `7` cyclones) covers **only** `{D, DD, CS, SCS}` with `0` `VSCS` or `ESCS+` samples, whereas `INSAT-3D` (`2016–2023`, `33` obs across `23` cyclones) contains all `VSCS` and `ESCS+` cases. Platform accuracy differences therefore confound sensor calibration differences with post-2023 intensity class coverage.",
            "",
            "## 4. Cyclone-Level Error Highlight (`RandomForestClassifier` & `LogisticRegression`)",
            "",
            "Full 30-cyclone × 4-model error table saved in [phase3d_cyclone_error_analysis.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3d_cyclone_error_analysis.csv).",
            "",
            "| Model | Cyclones with `>=1` Correct (`c/30`) | Cyclones `100%` Correct (`c/30`) | Cyclones `0%` Correct (`c/30`) |",
            "|---|---:|---:|---:|",
        ]
    )
    for mname in MODEL_ORDER:
        mc = cyc_df[cyc_df["model_name"] == mname]
        any_ok = int((mc["n_correct"] > 0).sum())
        all_ok = int((mc["cyclone_accuracy"] == 1.0).sum())
        zero_ok = int((mc["n_correct"] == 0).sum())
        err_lines.append(f"| `{mname}` | `{any_ok}/30` | `{all_ok}/30` | `{zero_ok}/30` |")

    OUT_PHASE3D_ERROR_ANALYSIS_MD.write_text("\n".join(err_lines) + "\n", encoding="utf-8")


def run_phase3d_interpretation() -> dict[str, Any]:
    """Execute complete Phase 3D error, stability, and robustness analysis (read-only on 3B.4/3C)."""
    MODEL_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    snap_before = _snapshot_all_protected_through_phase3c3()
    logger.info("Protected snapshot before Phase 3D: %d files", len(snap_before))

    prim42 = pd.read_csv(OUT_PRIMARY_42_CSV)
    folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
    feat42 = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
    oof42 = pd.read_csv(OUT_OOF_PREDS_42_CSV)
    metrics42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
    metrics43 = json.loads(OUT_METRICS_43_JSON.read_text(encoding="utf-8"))

    # Verify exact fixed Protocol A baseline reference values
    p6_models = metrics42["primary_6class"]["models"]
    assert p6_models["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"] == 0.2108
    assert p6_models["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"] == 0.1967
    assert p6_models["SVC"]["pooled_oof_metrics"]["macro_f1"] == 0.1500
    assert p6_models["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"] == 0.0588

    imp_df, stab_df, model_corr_summary = compute_training_fold_importances(feat42, folds42, oof42)
    cyc_df, basin_plat, extra = analyze_errors_cyclones_basins_platforms(prim42, oof42)
    viz_paths = _generate_phase3d_visualizations(prim42, oof42, metrics42, stab_df, basin_plat, extra)

    imp_df.to_csv(OUT_PHASE3D_FEAT_IMP_CSV, index=False)
    stab_df.to_csv(OUT_PHASE3D_FEAT_STAB_CSV, index=False)
    cyc_df.to_csv(OUT_PHASE3D_CYCLONE_ERR_CSV, index=False)
    OUT_PHASE3D_BASIN_PLAT_JSON.write_text(json.dumps(basin_plat, indent=2), encoding="utf-8")

    _write_phase3d_markdown_reports(
        prim42=prim42,
        metrics42=metrics42,
        metrics43=metrics43,
        stab_df=stab_df,
        model_corr_summary=model_corr_summary,
        cyc_df=cyc_df,
        basin_plat=basin_plat,
        extra=extra,
        viz_paths=viz_paths,
    )

    snap_after = _snapshot_all_protected_through_phase3c3()
    if snap_before != snap_after:
        raise RuntimeError("Protected Phase 3B.4 splits, Phase 3C features/metrics, crops, or raw files changed!")

    logger.info(
        "Phase 3D complete: %d viz PNGs, %d importance rows, %d stability rows, %d cyclone rows, %d protected files unchanged.",
        len(viz_paths),
        len(imp_df),
        len(stab_df),
        len(cyc_df),
        len(snap_after),
    )
    return {
        "viz_count": len(viz_paths),
        "importance_rows": len(imp_df),
        "stability_rows": len(stab_df),
        "cyclone_error_rows": len(cyc_df),
        "protected_files_verified": len(snap_after),
    }


def main() -> None:
    run_phase3d_interpretation()


if __name__ == "__main__":
    main()
