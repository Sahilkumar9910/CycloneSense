# Phase 4A — Reproducible Inference Pipeline Report

## 1. Overview & Provenance

- **Module:** [inference_pipeline.py](file:///c:/vscode/projects/Supervised/src/models/inference_pipeline.py)
- **Persisted Bundle:** [cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib)
- **Manifest:** [cycloneai_phase4a_manifest.json](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_manifest.json)
- **Model Version:** `cycloneai-phase4a-rf-protoA-v1.0.0`

## 2. Exact Training Configuration & Persistence

The persisted bundle replicates the exact approved Phase 3C.2/3C.3 preprocessing and classifier pipelines from [train_classical_baselines.py](file:///c:/vscode/projects/Supervised/src/models/train_classical_baselines.py) without modification:

1. **Primary Demonstration Model (`RandomForestClassifier`):**
   - `SimpleImputer(strategy="median")` + `RandomForestClassifier(n_estimators=200, max_depth=4, min_samples_leaf=2, class_weight="balanced", random_state=42)`.
2. **Secondary Comparison Model (`LogisticRegression`):**
   - `SimpleImputer(strategy="median")` + `StandardScaler()` + `LogisticRegression(C=1.0, max_iter=2000, class_weight="balanced", random_state=42)`.
3. **Feature Contract:** Preserves exact 37-column Kelvin feature ordering (`FEATURE_COLUMNS`) from [extract_kelvin_features.py](file:///c:/vscode/projects/Supervised/src/features/extract_kelvin_features.py) across `TIR1_BT`, `TIR2_BT`, and `WV_BT`.
4. **CNN Exclusion Policy:** Per Phase 3E (`SmallCycloneCNN` Macro-F1 = `0.1376`, train-vs-val loss divergence and multi-seed instability), CNN models are strictly excluded from the inference pipeline.

## 3. Input Validation & Missing-Data Safeguards

`validate_npz_input()` enforces strict fail-fast rejection (`InputValidationError`) before feature extraction:
- Requires `.npz` format containing all 6 arrays: `TIR1_BT`, `TIR2_BT`, `WV_BT`, `lat_1d`, `lon_1d`, `valid_mask`.
- Rejects forbidden `(224, 224)` resized crops, small crops (`<32 px`), channel/coordinate shape mismatches, or invalid geographic coordinate bounds (`[-90, 90]`, `[-180, 360]`).
- **Zero Silent Missing-Measurement Replacement:** Rejects any crop containing `NaN`/`Inf` pixels or `False` entries in `valid_mask`, and rejects uncalibrated values outside `[100 K, 380 K]`.
- **Mandatory Documented Storm-Centre Provenance:** Requires storm centre latitude/longitude within crop bounds plus explicit `centre_source_category` (`IMD_BEST_TRACK`, `VERIFIED_SATELLITE_ANALYSIS`, `OTHER_DOCUMENTED_SOURCE`) and non-empty `centre_source_reference`. Coordinate midpoint fallback is blocked from entering classification inference, and user-entered upload coordinates are never labeled as verified.

## 4. Full-Dataset Fitting & Validation Caveat

- For demonstration interface completeness, both persisted pipelines are fit on all **`42` approved Protocol A observations (`30` cyclones)**.
- **Full-dataset fitting does NOT constitute independent external validation.** Expected generalization performance on unseen cyclone systems is governed strictly by the frozen 3-fold cyclone-grouped CV benchmarks (`RandomForestClassifier` Macro-F1 = **`0.2108`**, `LogisticRegression` Macro-F1 = **`0.1967`**, `SVC` = **`0.1500`**, `SmallCycloneCNN` = **`0.1376`**, `DummyClassifier` = **`0.0588`**).
- Random Forest `predict_proba()` outputs are labeled **raw averaged tree-vote proportions**, and Logistic Regression `predict_proba()` outputs are labeled **uncalibrated model probability estimates** (neither are calibrated confidence estimates; no probability calibration has been performed).
