# Phase 4D — Final Inference Semantics and Centre Provenance Report

## 1. Summary & Invariance Confirmation

Phase 4D finalizes storm-centre provenance validation and classifier score semantics without retraining any model, modifying datasets, or changing frozen Protocol A benchmarks:
- **Model Bundle Hash Unchanged:** [cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib) retains `SHA256 = c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc`.
- **Frozen Protocol A Six-Class Reference (`GROUPED CROSS-VALIDATION`, `n=42`, `30` cyclones):** `RandomForestClassifier` Macro-F1 = `0.2108` (`21.43%` Acc), `LogisticRegression` = `0.1967` (`21.43%` Acc), `SVC` = `0.1500`, `SmallCycloneCNN` = `0.1376`, `DummyClassifier` = `0.0588`. All `210` prior protected research artifacts remain untouched.

## 2. Task 1 — Storm-Centre Provenance Enforcement

Updated [inference_pipeline.py](file:///c:/vscode/projects/Supervised/src/models/inference_pipeline.py), [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py), and [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js):
- **Required Upload Provenance Fields (`EXTERNAL INPUT`):** Uploaded `.npz` classifications require ALL four fields:
  1. `centre_lat` (finite coordinate inside crop `lat_1d` bounds)
  2. `centre_lon` (finite coordinate inside crop `lon_1d` bounds)
  3. `centre_source_category` in `{"IMD_BEST_TRACK", "VERIFIED_SATELLITE_ANALYSIS", "OTHER_DOCUMENTED_SOURCE"}`
  4. `centre_source_reference` (non-empty documented source reference / description)
- **Strict Rejection Policy:** Requests missing coordinates, missing/unsupported source category, or blank reference are rejected (`InputValidationError` / HTTP `400`); crop coordinate midpoint fallback is never permitted in classification inference (`midpoint_fallback_permitted=False`).
- **Non-Auto-Verification Guarantee:** User-entered upload coordinates with documented provenance are tagged `centre_verification_status = "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED"` and never automatically labeled as verified. Academic sample demonstrations continue using verified IMD Best-Track metadata (`centre_verification_status = "VERIFIED_ACADEMIC_IMD_METADATA"`, `centre_source_category = "IMD_BEST_TRACK"`).
- **Audit Record Persistence:** Every prediction response embeds a structured `audit_record` with full centre provenance and verification status, with optional JSONL audit logging supported via `audit_log_path`.

## 3. Task 2 — Consistent Score Semantics

Replaced ambiguous `raw model scores` wording across [inference_pipeline.py](file:///c:/vscode/projects/Supervised/src/models/inference_pipeline.py), [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js), and Phase 4 living documentation:
- **Random Forest (`predict_proba()`):** Labeled **`"Raw averaged tree-vote proportions"`**, explicitly noting these are not calibrated confidence estimates and no probability calibration has been performed.
- **Logistic Regression (`predict_proba()`):** Labeled **`"Uncalibrated model probability estimates"`** (API dict field `uncalibrated_probability_estimates`, removing `raw_class_scores` from `secondary_comparison`), explicitly noting no probability calibration has been performed and they are not calibrated confidence estimates.
