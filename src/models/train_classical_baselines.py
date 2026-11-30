"""Phase 3C.2 classical ML baseline training and leakage-safe OOF evaluation.

Trains DummyClassifier, LogisticRegression, RandomForestClassifier, and SVC
using exact Phase 3B.4 three-fold cyclone-grouped CV assignments for:
  - Protocol A (n=42 strict primary)
  - Protocol B (n=43 temporal sensitivity)
Each protocol evaluates primary 6-class and secondary 5-class diagnostic arms
completely separately, fitting all preprocessing strictly on each fold's training set.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any, Callable

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from src.data.build_phase3b4_splits import (
    DIAGNOSTIC_5CLASS_ORDER,
    MODEL_REPORTS_DIR,
    OUT_FOLDS_42_CSV,
    OUT_FOLDS_43_CSV,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.features.extract_kelvin_features import (
    FEATURE_COLUMNS,
    OUT_FEATURE_MATRIX_42_CSV,
    OUT_FEATURE_MATRIX_43_CSV,
    _snapshot_protected_including_phase3b4,
    assert_non_leaky_feature_schema,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("train_classical_baselines")

RANDOM_STATE = 42

OUT_CM_DIR = MODEL_REPORTS_DIR / "phase3c2_confusion_matrices"
OUT_MODEL_CONFIGS_JSON = MODEL_REPORTS_DIR / "phase3c2_model_configurations.json"
OUT_OOF_PREDS_42_CSV = MODEL_REPORTS_DIR / "phase3c2_oof_predictions_42.csv"
OUT_OOF_PREDS_43_CSV = MODEL_REPORTS_DIR / "phase3c2_oof_predictions_43.csv"
OUT_METRICS_42_JSON = MODEL_REPORTS_DIR / "phase3c2_metrics_42.json"
OUT_METRICS_43_JSON = MODEL_REPORTS_DIR / "phase3c2_metrics_43.json"
OUT_BASELINE_REPORT_MD = MODEL_REPORTS_DIR / "phase3c2_baseline_experiment_report.md"

MODEL_SPECS: list[tuple[str, str, Callable[[], Pipeline], dict[str, Any]]] = [
    (
        "DummyClassifier",
        "Majority-class reference baseline",
        lambda: Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("clf", DummyClassifier(strategy="most_frequent", random_state=RANDOM_STATE)),
            ]
        ),
        {
            "estimator": "sklearn.dummy.DummyClassifier",
            "preprocessing": ["SimpleImputer(strategy='median')"],
            "hyperparameters": {"strategy": "most_frequent", "random_state": RANDOM_STATE},
        },
    ),
    (
        "LogisticRegression",
        "Multinomial standardized linear baseline",
        lambda: Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "clf",
                    LogisticRegression(
                        C=1.0,
                        max_iter=2000,
                        class_weight="balanced",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        {
            "estimator": "sklearn.linear_model.LogisticRegression",
            "preprocessing": ["SimpleImputer(strategy='median')", "StandardScaler()"],
            "hyperparameters": {
                "C": 1.0,
                "max_iter": 2000,
                "class_weight": "balanced",
                "random_state": RANDOM_STATE,
            },
        },
    ),
    (
        "RandomForestClassifier",
        "Shallow balanced tree ensemble (regularized for small N)",
        lambda: Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                (
                    "clf",
                    RandomForestClassifier(
                        n_estimators=200,
                        max_depth=4,
                        min_samples_leaf=2,
                        class_weight="balanced",
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        {
            "estimator": "sklearn.ensemble.RandomForestClassifier",
            "preprocessing": ["SimpleImputer(strategy='median')"],
            "hyperparameters": {
                "n_estimators": 200,
                "max_depth": 4,
                "min_samples_leaf": 2,
                "class_weight": "balanced",
                "random_state": RANDOM_STATE,
            },
        },
    ),
    (
        "SVC",
        "RBF-kernel standardized Support Vector Machine (hard-label predictions only; probability calibration disabled)",
        lambda: Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
                (
                    "clf",
                    SVC(
                        C=1.0,
                        kernel="rbf",
                        gamma="scale",
                        class_weight="balanced",
                        probability=False,
                        random_state=RANDOM_STATE,
                    ),
                ),
            ]
        ),
        {
            "estimator": "sklearn.svm.SVC",
            "preprocessing": ["SimpleImputer(strategy='median')", "StandardScaler()"],
            "emits_probabilities": False,
            "probability_policy_note": (
                "probability=False so SVC emits hard-label predictions only; internal Platt-scaling CV "
                "is disabled because it is not grouped by cyclone_id."
            ),
            "hyperparameters": {
                "C": 1.0,
                "kernel": "rbf",
                "gamma": "scale",
                "class_weight": "balanced",
                "probability": False,
                "random_state": RANDOM_STATE,
            },
        },
    ),
]


def _compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels_order: list[str],
) -> dict[str, Any]:
    """Compute exact confusion matrix, overall/balanced acc, macro/weighted F1, and per-class stats."""
    cm = confusion_matrix(y_true, y_pred, labels=labels_order)
    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true,
        y_pred,
        labels=labels_order,
        zero_division=0,
    )
    per_class: dict[str, dict[str, Any]] = {}
    for idx, cname in enumerate(labels_order):
        per_class[cname] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1_score": round(float(f1[idx]), 4),
            "support": int(sup[idx]),
        }

    return {
        "n_samples": int(len(y_true)),
        "overall_accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=labels_order, average="macro", zero_division=0)), 4),
        "weighted_f1": round(
            float(f1_score(y_true, y_pred, labels=labels_order, average="weighted", zero_division=0)), 4
        ),
        "labels_order": list(labels_order),
        "confusion_matrix": cm.tolist(),
        "per_class": per_class,
    }


def _save_confusion_matrix_artifacts(
    cm: list[list[int]],
    labels_order: list[str],
    protocol_slug: str,
    arm_slug: str,
    model_name: str,
    macro_f1: float,
    accuracy: float,
) -> dict[str, str]:
    """Write CSV and clean heatmap PNG for a model's pooled OOF confusion matrix."""
    OUT_CM_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"{protocol_slug}_{arm_slug}_{model_name}_cm"
    csv_path = OUT_CM_DIR / f"{stem}.csv"
    png_path = OUT_CM_DIR / f"{stem}.png"

    cm_arr = np.asarray(cm, dtype=int)
    cm_df = pd.DataFrame(
        cm_arr,
        index=[f"true_{c}" for c in labels_order],
        columns=[f"pred_{c}" for c in labels_order],
    )
    cm_df.to_csv(csv_path)

    fig, ax = plt.subplots(figsize=(6.4, 5.2), dpi=160)
    im = ax.imshow(cm_arr, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04, label="Sample Count")

    ax.set_xticks(np.arange(len(labels_order)))
    ax.set_yticks(np.arange(len(labels_order)))
    ax.set_xticklabels(labels_order, fontsize=9)
    ax.set_yticklabels(labels_order, fontsize=9)
    ax.set_xlabel("Predicted Class", fontsize=10)
    ax.set_ylabel("True IMD Class", fontsize=10)
    ax.set_title(
        f"{model_name} — {protocol_slug.upper()} ({arm_slug})\n"
        f"Pooled OOF Accuracy={accuracy:.3f} | Macro-F1={macro_f1:.3f}",
        fontsize=10.5,
        pad=10,
    )

    thresh = cm_arr.max() / 2.0 if cm_arr.size and cm_arr.max() > 0 else 0.5
    for i in range(cm_arr.shape[0]):
        for j in range(cm_arr.shape[1]):
            ax.text(
                j,
                i,
                str(cm_arr[i, j]),
                ha="center",
                va="center",
                color="white" if cm_arr[i, j] > thresh else "black",
                fontsize=9.5,
                fontweight="bold" if i == j else "normal",
            )

    fig.tight_layout()
    fig.savefig(png_path, bbox_inches="tight")
    plt.close(fig)

    return {
        "csv_path": csv_path.relative_to(OUT_CM_DIR.parents[2]).as_posix(),
        "png_path": png_path.relative_to(OUT_CM_DIR.parents[2]).as_posix(),
    }


def _evaluate_protocol_arm(
    feature_df: pd.DataFrame,
    folds_df: pd.DataFrame,
    protocol_id: str,
    protocol_slug: str,
    arm_name: str,
    target_col: str,
    labels_order: list[str],
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Run strictly isolated 3-fold CV for all 4 classical baselines on one protocol & target arm."""
    assert_non_leaky_feature_schema(FEATURE_COLUMNS)
    feat_indexed = feature_df.set_index("academic_sample_id", drop=False)
    fold_numbers = sorted(int(f) for f in folds_df["fold_number"].unique())
    if fold_numbers != [1, 2, 3]:
        raise ValueError(f"Expected folds [1, 2, 3], found {fold_numbers}")

    # Pre-verify strict fold invariants from Phase 3B.4 fold assignments
    test_seen_global: list[str] = []
    for fnum in fold_numbers:
        fsub = folds_df[folds_df["fold_number"] == fnum]
        tr_sub = fsub[fsub["split_role"] == "train"]
        te_sub = fsub[fsub["split_role"] == "test"]
        tr_cids = set(tr_sub["cyclone_id"].astype(str))
        te_cids = set(te_sub["cyclone_id"].astype(str))
        overlap = tr_cids.intersection(te_cids)
        if overlap:
            raise AssertionError(f"Cyclone leakage in {protocol_id} Fold {fnum}: {overlap}")
        if set(tr_sub["academic_sample_id"]).intersection(set(te_sub["academic_sample_id"])):
            raise AssertionError(f"Sample leakage in {protocol_id} Fold {fnum}")
        test_seen_global.extend(te_sub["academic_sample_id"].astype(str).tolist())

    if len(test_seen_global) != len(feature_df) or set(test_seen_global) != set(feature_df["academic_sample_id"]):
        raise AssertionError(f"Incomplete or duplicate test fold assignment in {protocol_id}")

    model_results: dict[str, Any] = {}
    oof_frames: list[pd.DataFrame] = []

    for model_name, description, build_pipeline_fn, spec_cfg in MODEL_SPECS:
        oof_rows: list[dict[str, Any]] = []
        fold_metrics_list: list[dict[str, Any]] = []

        for fnum in fold_numbers:
            fsub = folds_df[folds_df["fold_number"] == fnum]
            tr_ids = fsub[fsub["split_role"] == "train"]["academic_sample_id"].astype(str).tolist()
            te_ids = fsub[fsub["split_role"] == "test"]["academic_sample_id"].astype(str).tolist()

            tr_df = feat_indexed.loc[tr_ids]
            te_df = feat_indexed.loc[te_ids]

            X_train = tr_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
            y_train = tr_df[target_col].astype(str).to_numpy()
            X_test = te_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
            y_test = te_df[target_col].astype(str).to_numpy()

            # Fit preprocessing (imputer/scaler) + model ONLY on training fold
            pipe = build_pipeline_fn()
            pipe.fit(X_train, y_train)
            y_pred = pipe.predict(X_test).astype(str)

            # Align predict_proba only for models configured to emit probabilities (not SVC probability=False)
            supports_proba = bool(spec_cfg.get("emits_probabilities", True)) and hasattr(pipe, "predict_proba")
            aligned_probs: np.ndarray | None = None
            if supports_proba:
                probs_raw = pipe.predict_proba(X_test)
                cls_to_pos = {str(c): i for i, c in enumerate(pipe.classes_)}
                aligned_probs = np.zeros((len(te_df), len(labels_order)), dtype=float)
                for j, cname in enumerate(labels_order):
                    if cname in cls_to_pos:
                        aligned_probs[:, j] = probs_raw[:, cls_to_pos[cname]]

            f_met = _compute_classification_metrics(y_test, y_pred, labels_order)
            f_met["fold_number"] = fnum
            f_met["train_obs"] = int(len(tr_df))
            f_met["test_obs"] = int(len(te_df))
            f_met["train_cyclones"] = int(tr_df["cyclone_id"].nunique())
            f_met["test_cyclones"] = int(te_df["cyclone_id"].nunique())
            fold_metrics_list.append(f_met)

            for i, (_, r) in enumerate(te_df.iterrows()):
                rec: dict[str, Any] = {
                    "protocol": protocol_id,
                    "experiment_arm": arm_name,
                    "model_name": model_name,
                    "fold_number": fnum,
                    "academic_sample_id": str(r["academic_sample_id"]),
                    "imd_source_record_id": str(r["imd_source_record_id"]),
                    "cyclone_id": str(r["cyclone_id"]),
                    "acquisition_batch": str(r["acquisition_batch"]),
                    "anomaly_flag": str(r["anomaly_flag"]),
                    "y_true": str(y_test[i]),
                    "y_pred": str(y_pred[i]),
                    "is_correct": bool(y_test[i] == y_pred[i]),
                    "has_probabilities": supports_proba,
                }
                for j, cname in enumerate(labels_order):
                    rec[f"prob_{cname}"] = (
                        round(float(aligned_probs[i, j]), 6) if aligned_probs is not None else np.nan
                    )
                oof_rows.append(rec)

        model_oof_df = pd.DataFrame(oof_rows).sort_values("academic_sample_id").reset_index(drop=True)
        oof_frames.append(model_oof_df)

        pooled_metrics = _compute_classification_metrics(
            model_oof_df["y_true"].to_numpy(),
            model_oof_df["y_pred"].to_numpy(),
            labels_order,
        )
        mean_fold = {
            "overall_accuracy_mean": round(float(np.mean([fm["overall_accuracy"] for fm in fold_metrics_list])), 4),
            "overall_accuracy_std": round(float(np.std([fm["overall_accuracy"] for fm in fold_metrics_list], ddof=0)), 4),
            "balanced_accuracy_mean": round(float(np.mean([fm["balanced_accuracy"] for fm in fold_metrics_list])), 4),
            "balanced_accuracy_std": round(float(np.std([fm["balanced_accuracy"] for fm in fold_metrics_list], ddof=0)), 4),
            "macro_f1_mean": round(float(np.mean([fm["macro_f1"] for fm in fold_metrics_list])), 4),
            "macro_f1_std": round(float(np.std([fm["macro_f1"] for fm in fold_metrics_list], ddof=0)), 4),
            "weighted_f1_mean": round(float(np.mean([fm["weighted_f1"] for fm in fold_metrics_list])), 4),
            "weighted_f1_std": round(float(np.std([fm["weighted_f1"] for fm in fold_metrics_list], ddof=0)), 4),
        }

        cm_paths = _save_confusion_matrix_artifacts(
            cm=pooled_metrics["confusion_matrix"],
            labels_order=labels_order,
            protocol_slug=protocol_slug,
            arm_slug=arm_name,
            model_name=model_name,
            macro_f1=pooled_metrics["macro_f1"],
            accuracy=pooled_metrics["overall_accuracy"],
        )

        model_results[model_name] = {
            "description": description,
            "emits_probabilities": bool(spec_cfg.get("emits_probabilities", True)),
            "pooled_oof_metrics": pooled_metrics,
            "mean_of_fold_metrics": mean_fold,
            "fold_metrics": fold_metrics_list,
            "confusion_matrix_files": cm_paths,
        }

    return (
        {
            "protocol": protocol_id,
            "experiment_arm": arm_name,
            "target_column": target_col,
            "labels_order": list(labels_order),
            "n_observations": int(len(feature_df)),
            "n_cyclones": int(feature_df["cyclone_id"].nunique()),
            "n_features": len(FEATURE_COLUMNS),
            "models": model_results,
        },
        pd.concat(oof_frames, ignore_index=True),
    )


def _write_model_configurations_json() -> dict[str, Any]:
    cfg = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "scikit_learn_version": sklearn.__version__,
        "random_state": RANDOM_STATE,
        "feature_count": len(FEATURE_COLUMNS),
        "feature_columns": FEATURE_COLUMNS,
        "leakage_prevention": {
            "grouping_column": "cyclone_id",
            "fold_sources": {
                "protocol_a_42": OUT_FOLDS_42_CSV.name,
                "protocol_b_43": OUT_FOLDS_43_CSV.name,
            },
            "in_fold_pipeline_fit_only": True,
            "hyperparameter_search_performed": False,
        },
        "models": {
            name: {"description": desc, **spec}
            for name, desc, _, spec in MODEL_SPECS
        },
    }
    OUT_MODEL_CONFIGS_JSON.write_text(json.dumps(cfg, indent=2), encoding="utf-8")
    return cfg


def _format_arm_markdown_section(title: str, arm_res: dict[str, Any]) -> list[str]:
    labels_order = arm_res["labels_order"]
    lines: list[str] = [
        f"## {title}",
        "",
        f"- **Target Column:** `{arm_res['target_column']}` | **Classes:** `{', '.join(labels_order)}` | **Samples:** `{arm_res['n_observations']}` (`{arm_res['n_cyclones']}` cyclones) | **Features:** `{arm_res['n_features']}`.",
        "",
        "### Pooled OOF vs. Mean Fold-Level Summary",
        "",
        "| Model | Pooled OOF Acc | Pooled Bal Acc | Pooled Macro-F1 | Pooled Weighted-F1 | Mean Fold Acc ± Std | Mean Fold Macro-F1 ± Std |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mname, mres in arm_res["models"].items():
        p = mres["pooled_oof_metrics"]
        mf = mres["mean_of_fold_metrics"]
        lines.append(
            f"| `{mname}` | `{p['overall_accuracy']:.4f}` | `{p['balanced_accuracy']:.4f}` | "
            f"`{p['macro_f1']:.4f}` | `{p['weighted_f1']:.4f}` | "
            f"`{mf['overall_accuracy_mean']:.4f} ± {mf['overall_accuracy_std']:.4f}` | "
            f"`{mf['macro_f1_mean']:.4f} ± {mf['macro_f1_std']:.4f}` |"
        )

    lines.extend(["", "### Per-Class Support, Precision, Recall & F1 (Pooled OOF)", ""])
    lines.append("| Model | Class | Support | Precision | Recall | F1-Score |")
    lines.append("|---|---|---:|---:|---:|---:|")
    for mname, mres in arm_res["models"].items():
        pc = mres["pooled_oof_metrics"]["per_class"]
        for cname in labels_order:
            st = pc[cname]
            lines.append(
                f"| `{mname}` | `{cname}` | `{st['support']}` | `{st['precision']:.4f}` | `{st['recall']:.4f}` | `{st['f1_score']:.4f}` |"
            )

    lines.extend(["", "### Individual Fold Results (Cyclone-Grouped 3-Fold)", ""])
    lines.append("| Model | Fold | Train / Test Obs (Cyc) | Fold Acc | Fold Bal Acc | Fold Macro-F1 |")
    lines.append("|---|---:|---|---:|---:|---:|")
    for mname, mres in arm_res["models"].items():
        for fm in mres["fold_metrics"]:
            lines.append(
                f"| `{mname}` | `{fm['fold_number']}` | `{fm['train_obs']} ({fm['train_cyclones']}) / {fm['test_obs']} ({fm['test_cyclones']})` | "
                f"`{fm['overall_accuracy']:.4f}` | `{fm['balanced_accuracy']:.4f}` | `{fm['macro_f1']:.4f}` |"
            )
    lines.append("")
    return lines


def _write_baseline_experiment_report(metrics_42: dict[str, Any], metrics_43: dict[str, Any]) -> None:
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines: list[str] = [
        "# CycloneAI — Phase 3C.2 Classical ML Baseline Experiment Report",
        "",
        f"- **Generated (UTC):** `{now_utc}`",
        "- **Scope:** Genuine 3-fold cyclone-grouped classical ML baselines (`DummyClassifier`, `LogisticRegression`, `RandomForestClassifier`, `SVC`) on `37` physical Kelvin image features. **No hyperparameter grid tuning, no random row splitting, no CNN training, no fabricated predictions.**",
        "- **Pooled OOF vs Mean-of-Fold Distinction:** Pooled OOF metrics evaluate all concatenated held-out predictions together across the full dataset (`n=42` or `n=43`), preventing distortion from tiny fold-level denominators (such as `1` test `ESCS+` sample per fold). Mean-of-fold metrics summarize fold-to-fold variance separately.",
        "",
    ]
    lines.extend(_format_arm_markdown_section("1. Protocol A — Primary Six-Class Results (`n=42`, Excludes `ACAD_05`)", metrics_42["primary_6class"]))
    lines.extend(_format_arm_markdown_section("2. Protocol A — Secondary Five-Class Diagnostic (`n=42`, `VSCS+ESCS+ -> VSCS+`)", metrics_42["secondary_5class_diagnostic"]))
    lines.extend(_format_arm_markdown_section("3. Protocol B — Temporal Sensitivity Six-Class (`n=43`, Includes `ACAD_05 +30m`)", metrics_43["primary_6class"]))
    lines.extend(_format_arm_markdown_section("4. Protocol B — Temporal Sensitivity Five-Class Diagnostic (`n=43`)", metrics_43["secondary_5class_diagnostic"]))

    # Explicit sensitivity delta table: Protocol A (42) vs Protocol B (43) on primary 6-class
    lines.extend(
        [
            "## 5. Temporal Sensitivity Comparison (Protocol A `42` vs. Protocol B `43`, Primary Six-Class)",
            "",
            "| Model | `P_A` OOF Acc | `P_B` OOF Acc | Delta Acc (`B - A`) | `P_A` Macro-F1 | `P_B` Macro-F1 | Delta Macro-F1 (`B - A`) |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for mname, _, _, _ in MODEL_SPECS:
        pa_p = metrics_42["primary_6class"]["models"][mname]["pooled_oof_metrics"]
        pb_p = metrics_43["primary_6class"]["models"][mname]["pooled_oof_metrics"]
        d_acc = pb_p["overall_accuracy"] - pa_p["overall_accuracy"]
        d_f1 = pb_p["macro_f1"] - pa_p["macro_f1"]
        lines.append(
            f"| `{mname}` | `{pa_p['overall_accuracy']:.4f}` | `{pb_p['overall_accuracy']:.4f}` | `{d_acc:+.4f}` | "
            f"`{pa_p['macro_f1']:.4f}` | `{pb_p['macro_f1']:.4f}` | `{d_f1:+.4f}` |"
        )

    lines.extend(
        [
            "",
            "## 6. Temporal Sensitivity Caveat & Model Probability Policy",
            "",
            "- **Protocol A vs. Protocol B Fold-Allocation Confounding:** Protocol A (`42` observations) and Protocol B (`43` observations) have **separately constructed grouped fold assignments**. Therefore, differences in their metrics may reflect **both the inclusion of `ACAD_05` and changes in fold allocation** across the 30 cyclones. Do **not** attribute metric differences exclusively to `ACAD_05`, and do **not** claim that `ACAD_05` improves model performance.",
            "- **SVC Hard-Label Policy (`probability=False`):** `SVC` is configured with `probability=False` so it generates hard-label predictions only and leaves `prob_*` columns unpopulated (`NaN`) in the combined OOF CSV. Internal Platt-scaling CV (`probability=True`) is intentionally disabled because it is not cyclone-grouped.",
            "- **Small-Sample Constraint (`n=42` across `30` cyclones, `~27–29` training samples per fold):** With `37` features and only `3–4` `ESCS+` training samples (`2` cyclones) per fold, variance on individual held-out classes is expected and clearly exposed by the per-class tables.",
            "- **Protocol Isolation Preserved:** Protocol A (`42`) remains the authoritative primary baseline; Protocol B (`43`) isolates `ACAD_05` (`+30m` post-target scan) cleanly without mixing samples.",
            "- **Confusion Matrices Saved:** Full CSV and PNG heatmaps for all protocols, arms, and models are stored in [phase3c2_confusion_matrices/](file:///c:/vscode/projects/Supervised/reports/model/phase3c2_confusion_matrices).",
        ]
    )

    OUT_BASELINE_REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_phase3c2_classical_baselines() -> dict[str, Any]:
    """Execute Protocol A (42) & Protocol B (43) classical ML baselines and write reports."""
    MODEL_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    snap_before = _snapshot_protected_including_phase3b4()
    logger.info("Protected snapshot before Phase 3C.2 training: %d files", len(snap_before))

    _write_model_configurations_json()

    feat42 = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
    feat43 = pd.read_csv(OUT_FEATURE_MATRIX_43_CSV)
    folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
    folds43 = pd.read_csv(OUT_FOLDS_43_CSV)

    # Protocol A (Primary 42): Six-class primary + separate 5-class diagnostic
    pa_6, pa_6_oof = _evaluate_protocol_arm(
        feature_df=feat42,
        folds_df=folds42,
        protocol_id="PROTOCOL_A_PRIMARY",
        protocol_slug="protocol_a_42",
        arm_name="primary_6class",
        target_col="classification_label",
        labels_order=list(CLASS_ORDER),
    )
    pa_5, pa_5_oof = _evaluate_protocol_arm(
        feature_df=feat42,
        folds_df=folds42,
        protocol_id="PROTOCOL_A_PRIMARY",
        protocol_slug="protocol_a_42",
        arm_name="secondary_5class_diagnostic",
        target_col="diagnostic_5class_label",
        labels_order=list(DIAGNOSTIC_5CLASS_ORDER),
    )

    # Protocol B (Temporal Sensitivity 43): Six-class + separate 5-class diagnostic
    pb_6, pb_6_oof = _evaluate_protocol_arm(
        feature_df=feat43,
        folds_df=folds43,
        protocol_id="PROTOCOL_B_TEMPORAL_SENSITIVITY",
        protocol_slug="protocol_b_43",
        arm_name="primary_6class",
        target_col="classification_label",
        labels_order=list(CLASS_ORDER),
    )
    pb_5, pb_5_oof = _evaluate_protocol_arm(
        feature_df=feat43,
        folds_df=folds43,
        protocol_id="PROTOCOL_B_TEMPORAL_SENSITIVITY",
        protocol_slug="protocol_b_43",
        arm_name="secondary_5class_diagnostic",
        target_col="diagnostic_5class_label",
        labels_order=list(DIAGNOSTIC_5CLASS_ORDER),
    )

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    metrics_42 = {
        "generated_at_utc": now_utc,
        "protocol_id": "PROTOCOL_A_PRIMARY",
        "primary_6class": pa_6,
        "secondary_5class_diagnostic": pa_5,
    }
    metrics_43 = {
        "generated_at_utc": now_utc,
        "protocol_id": "PROTOCOL_B_TEMPORAL_SENSITIVITY",
        "primary_6class": pb_6,
        "secondary_5class_diagnostic": pb_5,
    }

    oof_42 = pd.concat([pa_6_oof, pa_5_oof], ignore_index=True)
    oof_43 = pd.concat([pb_6_oof, pb_5_oof], ignore_index=True)

    oof_42.to_csv(OUT_OOF_PREDS_42_CSV, index=False)
    oof_43.to_csv(OUT_OOF_PREDS_43_CSV, index=False)
    OUT_METRICS_42_JSON.write_text(json.dumps(metrics_42, indent=2), encoding="utf-8")
    OUT_METRICS_43_JSON.write_text(json.dumps(metrics_43, indent=2), encoding="utf-8")
    _write_baseline_experiment_report(metrics_42, metrics_43)

    snap_after = _snapshot_protected_including_phase3b4()
    if snap_before != snap_after:
        raise RuntimeError("Protected raw files, crops, ledgers, or Phase 3B.4 splits were mutated!")

    logger.info("Phase 3C.2 complete: %d protected files verified unchanged.", len(snap_after))
    return {
        "protocol_a_oof_rows": len(oof_42),
        "protocol_b_oof_rows": len(oof_43),
        "protected_files_verified": len(snap_after),
    }


def main() -> None:
    run_phase3c2_classical_baselines()


if __name__ == "__main__":
    main()
