"""Phase 4A Reproducible CycloneAI Inference Pipeline & Model Persistence.

Fits the approved six-class RandomForestClassifier (primary demonstration model)
and LogisticRegression (secondary comparison model) on the complete approved
Protocol A dataset (42 observations across 30 independent cyclones) using exact
Phase 3C.1 37-feature definitions and Phase 3C.2/3C.3 preprocessing pipelines.

CNN models are intentionally excluded from the primary inference path.
Full-dataset training is for research demonstration ONLY and does NOT constitute
independent external validation.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import logging
import tempfile
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

from src.data.build_phase3b4_splits import OUT_PRIMARY_42_CSV, REPO_ROOT
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.features.extract_kelvin_features import (
    CHANNELS,
    FEATURE_COLUMNS,
    OUT_FEATURE_MATRIX_42_CSV,
    extract_features_from_npz,
)
from src.models.analyze_phase3d_interpretation import OUT_PHASE3D_FEAT_STAB_CSV
from src.models.explore_phase3e_cnn import _snapshot_all_protected_through_phase3d
from src.models.train_classical_baselines import MODEL_SPECS, OUT_METRICS_42_JSON

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("inference_pipeline")

MODEL_DIR = REPO_ROOT / "models"
OUT_PHASE4A_BUNDLE_JOBLIB = MODEL_DIR / "cycloneai_phase4a_bundle.joblib"
OUT_PHASE4A_MANIFEST_JSON = MODEL_DIR / "cycloneai_phase4a_manifest.json"

MODEL_VERSION = "cycloneai-phase4a-rf-protoA-v1.0.0"
REQUIRED_NPZ_KEYS = ("TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask")
MIN_PHYSICAL_BT_K = 100.0
MAX_PHYSICAL_BT_K = 380.0
SUPPORTED_CENTRE_SOURCE_CATEGORIES = (
    "IMD_BEST_TRACK",
    "VERIFIED_SATELLITE_ANALYSIS",
    "OTHER_DOCUMENTED_SOURCE",
)
OUT_INFERENCE_AUDIT_LOG = REPO_ROOT / "reports" / "application" / "phase4d_inference_audit_log.jsonl"

RESEARCH_PROTOTYPE_WARNING = (
    "RESEARCH PROTOTYPE ONLY — NOT FOR OPERATIONAL FORECASTING OR CYCLONE WARNING. "
    "This model was fit on all 42 approved Protocol A observations (30 cyclones) strictly for "
    "academic demonstration and does NOT constitute independent external validation. "
    "Reference 3-fold cyclone-grouped CV Macro-F1 is 0.2108 (Random Forest) and 0.1967 "
    "(Logistic Regression). Random Forest outputs are raw averaged tree-vote proportions and "
    "Logistic Regression outputs are uncalibrated model probability estimates; neither are "
    "calibrated confidence estimates (no probability calibration has been performed)."
)


class InputValidationError(ValueError):
    """Raised cleanly when an input satellite NPZ or metadata fails strict Phase 4 validation."""


def validate_npz_input(
    npz_path: Path,
    centre_lat: float | None = None,
    centre_lon: float | None = None,
    centre_source_category: str | None = None,
    centre_source_reference: str | None = None,
    require_verified_centre: bool = True,
) -> dict[str, Any]:
    """Validate NPZ crop structure, physical Kelvin bounds, completeness, and storm-centre provenance.

    Strictly rejects missing channels, shape mismatches, NaN/Inf values, invalid masks
    (never silently substituting missing satellite measurements), forbidden 224x224 crops,
    uncalibrated non-Kelvin brightness temperatures, and (for classification) absent,
    out-of-bounds, or undocumented storm centre coordinates. Midpoint fallback is never
    permitted when require_verified_centre=True.
    """
    path = Path(npz_path)
    if not path.exists() or not path.is_file():
        raise InputValidationError(f"Satellite crop file does not exist: {path}")
    if path.suffix.lower() != ".npz":
        raise InputValidationError(
            f"Unsupported file format {path.suffix!r}; expected calibrated storm-centred '.npz' archive."
        )

    try:
        z = np.load(path, allow_pickle=False)
    except Exception as exc:
        raise InputValidationError(f"Unable to read '.npz' archive cleanly: {exc}") from exc

    with z:
        present_keys = set(z.keys())
        missing_keys = [k for k in REQUIRED_NPZ_KEYS if k not in present_keys]
        if missing_keys:
            raise InputValidationError(
                f"Incomplete satellite crop archive; missing required arrays: {missing_keys}."
            )

        tir1 = np.asarray(z["TIR1_BT"], dtype=np.float64)
        tir2 = np.asarray(z["TIR2_BT"], dtype=np.float64)
        wv = np.asarray(z["WV_BT"], dtype=np.float64)
        lat_1d = np.asarray(z["lat_1d"], dtype=np.float64)
        lon_1d = np.asarray(z["lon_1d"], dtype=np.float64)
        valid_mask = np.asarray(z["valid_mask"])

    if tir1.ndim != 2 or tir2.ndim != 2 or wv.ndim != 2 or valid_mask.ndim != 2:
        raise InputValidationError(
            "All three satellite channels (TIR1_BT, TIR2_BT, WV_BT) and valid_mask must be 2D arrays."
        )
    h, w = tir1.shape
    if (h, w) == (224, 224):
        raise InputValidationError("Forbidden 224x224 resized crop rejected; native Mercator grid required.")
    if h < 32 or w < 32:
        raise InputValidationError(f"Crop dimensions ({h}, {w}) are too small for storm-centred radial analysis.")
    if tir2.shape != (h, w) or wv.shape != (h, w) or valid_mask.shape != (h, w):
        raise InputValidationError(
            f"Shape mismatch across channels/mask: TIR1={tir1.shape}, TIR2={tir2.shape}, WV={wv.shape}, mask={valid_mask.shape}."
        )
    if lat_1d.ndim != 1 or lon_1d.ndim != 1 or len(lat_1d) != h or len(lon_1d) != w:
        raise InputValidationError(
            f"Coordinate vectors must match 2D crop axes: expected lat({h}), lon({w}); got lat={lat_1d.shape}, lon={lon_1d.shape}."
        )
    if not (np.all(np.isfinite(lat_1d)) and np.all(np.isfinite(lon_1d))):
        raise InputValidationError("Coordinate arrays lat_1d / lon_1d contain non-finite values.")
    if np.min(lat_1d) < -90.0 or np.max(lat_1d) > 90.0 or np.min(lon_1d) < -180.0 or np.max(lon_1d) > 360.0:
        raise InputValidationError("Coordinate arrays lat_1d / lon_1d fall outside valid geographic bounds.")

    # Never silently replace missing satellite measurements
    if valid_mask.dtype != bool:
        if not np.isin(valid_mask, [0, 1]).all():
            raise InputValidationError("valid_mask must contain boolean / binary (0/1) completeness flags.")
        valid_bool = valid_mask.astype(bool)
    else:
        valid_bool = valid_mask

    if not np.all(valid_bool):
        n_invalid = int(np.size(valid_bool) - np.sum(valid_bool))
        raise InputValidationError(
            f"Incomplete satellite coverage: valid_mask marks {n_invalid} missing/invalid pixels "
            "(silent imputation/masking of missing measurements is prohibited)."
        )

    for ch_name, arr in (("TIR1_BT", tir1), ("TIR2_BT", tir2), ("WV_BT", wv)):
        if not np.all(np.isfinite(arr)):
            n_bad = int(np.size(arr) - np.sum(np.isfinite(arr)))
            raise InputValidationError(
                f"Channel {ch_name} contains {n_bad} NaN/Inf values; missing measurements cannot be silently imputed."
            )
        ch_min = float(np.min(arr))
        ch_max = float(np.max(arr))
        if ch_min < MIN_PHYSICAL_BT_K or ch_max > MAX_PHYSICAL_BT_K:
            raise InputValidationError(
                f"Channel {ch_name} values [{ch_min:.2f}, {ch_max:.2f}] fall outside calibrated physical "
                f"Kelvin bounds [{MIN_PHYSICAL_BT_K:.0f} K, {MAX_PHYSICAL_BT_K:.0f} K]."
            )

    lat_min, lat_max = float(np.min(lat_1d)), float(np.max(lat_1d))
    lon_min, lon_max = float(np.min(lon_1d)), float(np.max(lon_1d))
    if centre_lat is None or centre_lon is None:
        if require_verified_centre:
            raise InputValidationError(
                "Storm centre latitude and longitude with documented provenance are required for classification; "
                "silent crop coordinate midpoint fallback is prohibited."
            )
        if (centre_lat is None) ^ (centre_lon is None):
            raise InputValidationError("Provide both centre_latitude and centre_longitude, or omit both for diagnostic midpoint.")
        centre_source = "crop_coordinate_midpoint_diagnostic_only"
        validated_category = None
        validated_reference = None
    else:
        if not (np.isfinite(centre_lat) and np.isfinite(centre_lon)):
            raise InputValidationError("Provided storm centre coordinates must be finite numbers.")
        if not (lat_min <= float(centre_lat) <= lat_max and lon_min <= float(centre_lon) <= lon_max):
            raise InputValidationError(
                f"Provided storm centre ({centre_lat}, {centre_lon}) lies outside crop bounds "
                f"lat=[{lat_min:.2f}, {lat_max:.2f}], lon=[{lon_min:.2f}, {lon_max:.2f}]."
            )
        if require_verified_centre:
            cat_clean = str(centre_source_category or "").strip()
            ref_clean = str(centre_source_reference or "").strip()
            if cat_clean not in SUPPORTED_CENTRE_SOURCE_CATEGORIES:
                raise InputValidationError(
                    "Documented storm centre source category is required for classification. "
                    f"Supported categories: {list(SUPPORTED_CENTRE_SOURCE_CATEGORIES)}."
                )
            if not ref_clean:
                raise InputValidationError(
                    "Documented storm centre source reference/description is required for classification; "
                    "midpoint fallback and undocumented user entries are rejected."
                )
            validated_category = cat_clean
            validated_reference = ref_clean
        else:
            validated_category = str(centre_source_category or "").strip() or None
            validated_reference = str(centre_source_reference or "").strip() or None
        centre_source = "documented_supplied_storm_centre"

    return {
        "validation_status": "PASSED",
        "crop_height_px": int(h),
        "crop_width_px": int(w),
        "total_pixels": int(h * w),
        "valid_pixel_pct": 100.0,
        "channels_verified": list(CHANNELS),
        "channel_ranges_k": {
            "TIR1_BT": [round(float(np.min(tir1)), 2), round(float(np.max(tir1)), 2)],
            "TIR2_BT": [round(float(np.min(tir2)), 2), round(float(np.max(tir2)), 2)],
            "WV_BT": [round(float(np.min(wv)), 2), round(float(np.max(wv)), 2)],
        },
        "geo_bounds": {
            "lat_min": round(lat_min, 5),
            "lat_max": round(lat_max, 5),
            "lon_min": round(lon_min, 5),
            "lon_max": round(lon_max, 5),
        },
        "centre_source": centre_source,
        "centre_source_category": validated_category,
        "centre_source_reference": validated_reference,
    }


def train_and_persist_phase4a_bundle() -> dict[str, Any]:
    """Fit approved RandomForest & LogisticRegression pipelines on full Protocol A (n=42) and persist."""
    snap_before = _snapshot_all_protected_through_phase3d()

    feat_df = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
    prim_df = pd.read_csv(OUT_PRIMARY_42_CSV)
    metrics_42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))

    if len(feat_df) != 42 or len(prim_df) != 42:
        raise AssertionError(f"Expected 42 Protocol A rows; found feat={len(feat_df)}, prim={len(prim_df)}")
    if not np.array_equal(feat_df["academic_sample_id"].to_numpy(), prim_df["academic_sample_id"].to_numpy()):
        raise AssertionError("Protocol A alignment mismatch between feature matrix and primary dataset CSV")

    # Compute exact class medians across Protocol A for descriptive feature context (never modifies features)
    class_medians = {
        cls: {
            col: round(float(feat_df.loc[feat_df["classification_label"] == cls, col].median()), 4)
            for col in FEATURE_COLUMNS
        }
        for cls in CLASS_ORDER
    }

    X_full = feat_df[FEATURE_COLUMNS].to_numpy(dtype=np.float64)
    y_full = feat_df["classification_label"].astype(str).to_numpy()
    if np.isnan(X_full).any():
        raise AssertionError("Protocol A feature matrix unexpectedly contains NaNs")

    spec_map = {name: (desc, fn, cfg) for name, desc, fn, cfg in MODEL_SPECS}
    rf_desc, rf_builder, rf_cfg = spec_map["RandomForestClassifier"]
    lr_desc, lr_builder, lr_cfg = spec_map["LogisticRegression"]

    rf_pipeline = rf_builder()
    rf_pipeline.fit(X_full, y_full)

    lr_pipeline = lr_builder()
    lr_pipeline.fit(X_full, y_full)

    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    cv_p6 = metrics_42["primary_6class"]["models"]

    bundle = {
        "model_version": MODEL_VERSION,
        "generated_at_utc": now_utc,
        "protocol_id": "PROTOCOL_A_PRIMARY",
        "n_observations": int(len(feat_df)),
        "n_cyclones": int(feat_df["cyclone_id"].nunique()),
        "class_order": list(CLASS_ORDER),
        "feature_columns": list(FEATURE_COLUMNS),
        "primary_model_name": "RandomForestClassifier",
        "primary_pipeline": rf_pipeline,
        "primary_config": rf_cfg,
        "secondary_model_name": "LogisticRegression",
        "secondary_pipeline": lr_pipeline,
        "secondary_config": lr_cfg,
        "cnn_included_in_inference": False,
        "training_dataset_sha256": compute_file_sha256(OUT_FEATURE_MATRIX_42_CSV),
        "approved_cv_reference_metrics": {
            "RandomForestClassifier": cv_p6["RandomForestClassifier"]["pooled_oof_metrics"],
            "LogisticRegression": cv_p6["LogisticRegression"]["pooled_oof_metrics"],
            "SVC": cv_p6["SVC"]["pooled_oof_metrics"],
            "DummyClassifier": cv_p6["DummyClassifier"]["pooled_oof_metrics"],
        },
        "class_feature_medians": class_medians,
        "research_prototype_warning": RESEARCH_PROTOTYPE_WARNING,
        "full_dataset_training_disclaimer": (
            "Persisted RandomForestClassifier and LogisticRegression pipelines were trained on all 42 "
            "Protocol A observations for academic research demonstration only. Full-dataset fitting "
            "does NOT constitute independent external validation; generalization expectations are "
            "governed by the 3-fold cyclone-grouped CV reference (RF Macro-F1 = 0.2108)."
        ),
    }

    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, OUT_PHASE4A_BUNDLE_JOBLIB, compress=3)

    manifest = {k: v for k, v in bundle.items() if k not in ("primary_pipeline", "secondary_pipeline", "class_feature_medians")}
    manifest["bundle_path"] = OUT_PHASE4A_BUNDLE_JOBLIB.relative_to(REPO_ROOT).as_posix()
    manifest["bundle_sha256"] = compute_file_sha256(OUT_PHASE4A_BUNDLE_JOBLIB)
    manifest["primary_description"] = rf_desc
    manifest["secondary_description"] = lr_desc
    OUT_PHASE4A_MANIFEST_JSON.write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    snap_after = _snapshot_all_protected_through_phase3d()
    if snap_before != snap_after:
        raise AssertionError("Protected research artifacts were unexpectedly modified!")

    logger.info("Persisted Phase 4A bundle -> %s (%d protected files untouched)", OUT_PHASE4A_BUNDLE_JOBLIB, len(snap_after))
    return manifest


def load_phase4a_bundle(bundle_path: Path = OUT_PHASE4A_BUNDLE_JOBLIB) -> dict[str, Any]:
    """Load persisted Phase 4A model bundle."""
    if not bundle_path.exists():
        train_and_persist_phase4a_bundle()
    return joblib.load(bundle_path)


def _format_predict_proba_outputs(pipeline: Any, X: np.ndarray, class_order: list[str]) -> dict[str, float]:
    """Extract normalized predict_proba() outputs ordered by CLASS_ORDER (uncalibrated)."""
    probs = pipeline.predict_proba(X)[0]
    cls_to_prob = {str(c): float(p) for c, p in zip(pipeline.classes_, probs)}
    return {c: round(cls_to_prob.get(c, 0.0), 4) for c in class_order}


def _append_audit_record(audit_log_path: Path, record: dict[str, Any]) -> None:
    """Append a structured inference provenance record cleanly as one JSONL line."""
    audit_log_path.parent.mkdir(parents=True, exist_ok=True)
    with audit_log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def predict_from_npz(
    npz_path: Path,
    centre_lat: float | None = None,
    centre_lon: float | None = None,
    bundle: dict[str, Any] | None = None,
    top_k_features: int = 8,
    evaluation_scope: str = "EXTERNAL INPUT",
    centre_source_category: str | None = None,
    centre_source_reference: str | None = None,
    centre_provenance: str | None = None,
    audit_log_path: Path | None = None,
) -> dict[str, Any]:
    """Validate an NPZ crop, enforce documented storm-centre provenance, extract 37 features, and classify."""
    if evaluation_scope not in ("IN-SAMPLE DEMONSTRATION", "EXTERNAL INPUT"):
        raise ValueError(f"Unsupported evaluation_scope: {evaluation_scope!r}")

    mdl = bundle if bundle is not None else load_phase4a_bundle()
    feature_cols: list[str] = mdl["feature_columns"]
    class_order: list[str] = mdl["class_order"]

    validation_summary = validate_npz_input(
        npz_path,
        centre_lat=centre_lat,
        centre_lon=centre_lon,
        centre_source_category=centre_source_category,
        centre_source_reference=centre_source_reference,
        require_verified_centre=True,
    )
    feats, extract_meta = extract_features_from_npz(
        Path(npz_path),
        centre_lat=centre_lat,
        centre_lon=centre_lon,
    )
    if extract_meta["radial_origin_method"] == "crop_coordinate_midpoint_fallback":
        raise InputValidationError("Crop coordinate midpoint fallback cannot enter primary classification inference.")

    if list(feature_cols) != list(FEATURE_COLUMNS):
        raise AssertionError("Persisted model feature column order mismatch")

    X_row = np.array([[feats[col] for col in feature_cols]], dtype=np.float64)
    if not np.all(np.isfinite(X_row)):
        raise InputValidationError("Extracted Kelvin feature vector contains non-finite values.")

    rf_pipe = mdl["primary_pipeline"]
    lr_pipe = mdl["secondary_pipeline"]

    rf_pred = str(rf_pipe.predict(X_row)[0])
    rf_tree_votes = _format_predict_proba_outputs(rf_pipe, X_row, class_order)

    lr_pred = str(lr_pipe.predict(X_row)[0])
    lr_uncal_probs = _format_predict_proba_outputs(lr_pipe, X_row, class_order)

    # Physical explanation highlights ranked by RF stability / physical salience
    rf_importances = rf_pipe.named_steps["clf"].feature_importances_
    rank_idx = np.argsort(rf_importances)[::-1][:top_k_features]
    feature_highlights = []
    class_medians = mdl.get("class_feature_medians", {})
    pred_medians = class_medians.get(rf_pred, {})
    for idx in rank_idx:
        cname = feature_cols[int(idx)]
        feature_highlights.append(
            {
                "feature": cname,
                "value": round(float(feats[cname]), 4),
                "rf_fullfit_gini_weight": round(float(rf_importances[int(idx)]), 4),
                "predicted_class_median": pred_medians.get(cname),
            }
        )

    is_in_sample = evaluation_scope == "IN-SAMPLE DEMONSTRATION"
    scope_notice = (
        "Demonstration prediction only. This observation was included in model fitting. "
        "It is not a held-out test result."
        if is_in_sample
        else "External input. Prediction accuracy is unknown until independently verified against ground truth."
    )
    cat_val = validation_summary["centre_source_category"]
    ref_val = validation_summary["centre_source_reference"]
    if is_in_sample:
        centre_verification_status = "VERIFIED_ACADEMIC_IMD_METADATA"
        provenance_label = centre_provenance or f"Verified IMD Best-Track metadata ({cat_val}: {ref_val})"
        radial_origin_out = "verified_imd_centre_metadata"
    else:
        # Never automatically label user-entered upload coordinates as independently verified
        centre_verification_status = "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED"
        provenance_label = centre_provenance or f"User-supplied documented source ({cat_val}: {ref_val}) — not independently verified"
        radial_origin_out = "user_supplied_documented_centre"

    cv_ref = mdl.get("approved_cv_reference_metrics", {})
    rf_cv = cv_ref.get("RandomForestClassifier", {})
    lr_cv = cv_ref.get("LogisticRegression", {})

    audit_record = {
        "timestamp_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "model_version": mdl["model_version"],
        "evaluation_scope": evaluation_scope,
        "input_validation_status": validation_summary["validation_status"],
        "predicted_class": rf_pred,
        "secondary_predicted_class": lr_pred,
        "centre_latitude": float(centre_lat),
        "centre_longitude": float(centre_lon),
        "centre_source_category": cat_val,
        "centre_source_reference": ref_val,
        "centre_verification_status": centre_verification_status,
        "centre_provenance": provenance_label,
        "midpoint_fallback_permitted": False,
    }
    if audit_log_path is not None:
        _append_audit_record(audit_log_path, audit_record)

    return {
        "model_version": mdl["model_version"],
        "primary_model": mdl["primary_model_name"],
        "predicted_class": rf_pred,
        "evaluation_scope": evaluation_scope,
        "is_in_sample": is_in_sample,
        "scope_notice": scope_notice,
        "grouped_cv_reference": {
            "label": "GROUPED CROSS-VALIDATION",
            "protocol": "Protocol A (42 observations, 30 cyclones, 3-fold StratifiedGroupKFold)",
            "random_forest_accuracy": rf_cv.get("overall_accuracy", 0.2143),
            "random_forest_accuracy_pct": round(100.0 * float(rf_cv.get("overall_accuracy", 0.2143)), 2),
            "random_forest_macro_f1": rf_cv.get("macro_f1", 0.2108),
            "logistic_regression_accuracy": lr_cv.get("overall_accuracy", 0.2143),
            "logistic_regression_accuracy_pct": round(100.0 * float(lr_cv.get("overall_accuracy", 0.2143)), 2),
            "logistic_regression_macro_f1": lr_cv.get("macro_f1", 0.1967),
        },
        "score_label": "Raw averaged tree-vote proportions",
        "raw_class_scores": rf_tree_votes,
        "raw_score_note": (
            "Raw averaged tree-vote proportions across the 6 IMD classes (via RandomForestClassifier.predict_proba; "
            "sum to 1.0). These are NOT calibrated confidence estimates; no probability calibration has been performed."
        ),
        "secondary_comparison": {
            "model_name": mdl["secondary_model_name"],
            "predicted_class": lr_pred,
            "score_label": "Uncalibrated model probability estimates",
            "uncalibrated_probability_estimates": lr_uncal_probs,
            "score_note": (
                "Uncalibrated model probability estimates across the 6 IMD classes (via LogisticRegression.predict_proba; "
                "sum to 1.0). No probability calibration has been performed; these are NOT calibrated confidence estimates."
            ),
        },
        "input_validation_status": validation_summary["validation_status"],
        "validation_details": validation_summary,
        "storm_centre_assumption": {
            "centre_latitude": float(centre_lat),
            "centre_longitude": float(centre_lon),
            "centre_source_category": cat_val,
            "centre_source_reference": ref_val,
            "centre_verification_status": centre_verification_status,
            "centre_provenance": provenance_label,
            "radial_origin_method": radial_origin_out,
            "midpoint_fallback_permitted": False,
            "assumption_note": (
                "CycloneAI requires explicit storm-centre coordinates with documented provenance for classification; "
                "automatic centre detection and silent midpoint fallback are disabled, and user-entered upload "
                "coordinates are not automatically labeled as independently verified."
            ),
        },
        "audit_record": audit_record,
        "feature_extraction_summary": {
            "n_features": len(feature_cols),
            "radial_counts_px": {
                "core_r2_px": extract_meta["core_r2_px"],
                "collar_r2_5_px": extract_meta["collar_r2_5_px"],
                "outer_r5_10_px": extract_meta["outer_r5_10_px"],
                "beyond_r10_excluded_px": extract_meta["beyond_r10_excluded_px"],
            },
            "key_physical_indicators": {
                "tir1_core_r2_mean_k": round(feats["tir1_core_r2_mean_k"], 2),
                "tir1_core_r2_min_k": round(feats["tir1_core_r2_min_k"], 2),
                "tir1_outer_r5_10_mean_k": round(feats["tir1_outer_r5_10_mean_k"], 2),
                "tir1_radial_contrast_outer_minus_core_k": round(feats["tir1_radial_contrast_outer_minus_core_k"], 2),
                "wv_core_r2_mean_k": round(feats["wv_core_r2_mean_k"], 2),
                "diff_tir1_minus_wv_core_r2_mean_k": round(feats["diff_tir1_minus_wv_core_r2_mean_k"], 2),
                "diff_tir1_minus_tir2_core_r2_mean_k": round(feats["diff_tir1_minus_tir2_core_r2_mean_k"], 2),
                "tir1_inner5_cold_fraction_220k": round(feats["tir1_inner5_cold_fraction_220k"], 4),
                "tir1_inner5_deep_cold_fraction_200k": round(feats["tir1_inner5_deep_cold_fraction_200k"], 4),
            },
            "top_feature_explanations": feature_highlights,
            "all_37_features": {k: round(float(feats[k]), 6) for k in feature_cols},
        },
        "research_prototype_warning": mdl["research_prototype_warning"],
    }


def predict_from_npz_bytes(
    raw_bytes: bytes,
    filename: str,
    centre_lat: float | None = None,
    centre_lon: float | None = None,
    centre_source_category: str | None = None,
    centre_source_reference: str | None = None,
    bundle: dict[str, Any] | None = None,
    evaluation_scope: str = "EXTERNAL INPUT",
    centre_provenance: str | None = None,
    audit_log_path: Path | None = None,
) -> dict[str, Any]:
    """Validate and classify uploaded NPZ bytes requiring documented storm-centre provenance."""
    if not raw_bytes:
        raise InputValidationError("Uploaded file is empty (0 bytes).")
    if centre_lat is None or centre_lon is None:
        raise InputValidationError(
            "Storm centre latitude and longitude with documented provenance are required for uploaded crop "
            "classification; crop coordinate midpoint fallback is not permitted."
        )
    suffix = Path(filename or "upload.npz").suffix.lower()
    if suffix != ".npz":
        raise InputValidationError(
            f"Unsupported upload extension {suffix!r}; please upload a processed storm-centred '.npz' crop."
        )
    with tempfile.NamedTemporaryFile(suffix=".npz", delete=False) as tmp:
        tmp.write(raw_bytes)
        tmp_path = Path(tmp.name)
    try:
        return predict_from_npz(
            tmp_path,
            centre_lat=centre_lat,
            centre_lon=centre_lon,
            centre_source_category=centre_source_category,
            centre_source_reference=centre_source_reference,
            bundle=bundle,
            evaluation_scope=evaluation_scope,
            centre_provenance=centre_provenance,
            audit_log_path=audit_log_path,
        )
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)


def main() -> None:
    manifest = train_and_persist_phase4a_bundle()
    logger.info("Phase 4A manifest written -> %s (version=%s)", OUT_PHASE4A_MANIFEST_JSON, manifest["model_version"])


if __name__ == "__main__":
    main()
