# Phase 4C — Inference Integrity & Dashboard Corrections Audit

## 1. Scope & Bundle Immutability

Phase 4C preserves the persisted Phase 4A model artifacts, frozen Phase 3C.3/3E Protocol A metrics, and Phase 3B.4 cyclone-grouped splits without retraining or altering model parameters:
- **Persisted Bundle ([cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib)):** Unchanged (`SHA256 = c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc`).
- **Frozen Six-Class `GROUPED CROSS-VALIDATION` Metrics (`n = 42`, `30` cyclones, 3 folds):**
  - `RandomForestClassifier`: Accuracy = **`21.43%`**, Macro-F1 = **`0.2108`**
  - `LogisticRegression`: Accuracy = **`21.43%`**, Macro-F1 = **`0.1967`**
  - `SVC`: Macro-F1 = **`0.1500`**
  - `SmallCycloneCNN` (excluded from inference): Macro-F1 = **`0.1376`**
  - `DummyClassifier`: Macro-F1 = **`0.0588`**

## 2. Corrections Applied

### Task 1 & 4 — Distinguishing Demonstration, Grouped CV, and External Input
- Updated [inference_pipeline.py](file:///c:/vscode/projects/Supervised/src/models/inference_pipeline.py), [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py), and [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js) so every dashboard overview, benchmark view, and prediction card displays explicit evaluation-scope badges:
  - **`IN-SAMPLE DEMONSTRATION`** (for the 42 fitted Protocol A observations): *"Demonstration prediction only. This observation was included in model fitting. It is not a held-out test result."*
  - **`GROUPED CROSS-VALIDATION`** (for the frozen 3-fold metrics): displays `Random Forest: 21.43% Acc / 0.2108 Macro-F1` and `Logistic Regression: 21.43% Acc / 0.1967 Macro-F1`.
  - **`EXTERNAL INPUT`** (for uploaded `.npz` crops): *"External input. Prediction accuracy is unknown until independently verified against ground truth."*
- Every prediction payload and UI result card displays predicted class, model version (`cycloneai-phase4a-rf-protoA-v1.0.0`), input validation status (`PASSED`), verified storm-centre coordinates and provenance, in-sample vs external indicator, grouped CV reference metrics, and the research-prototype warning.

### Task 2 — Verified Storm Centre Enforcement (No Midpoint Fallback in Classification)
- Tightened `validate_npz_input()`, `predict_from_npz()`, and `predict_from_npz_bytes()` in [inference_pipeline.py](file:///c:/vscode/projects/Supervised/src/models/inference_pipeline.py) (`require_verified_centre=True`) plus `/api/predict/upload` in [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py) and Module 3 UI inputs in [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js):
  - Uploaded `.npz` classifications strictly reject missing/blank storm centres (`InputValidationError` / HTTP `400`) and out-of-crop coordinates (`lat` / `lon` outside `lat_1d` / `lon_1d` bounds).
  - `crop_coordinate_midpoint_fallback` is explicitly blocked from entering primary inference (`midpoint_fallback_permitted=False`).
  - Existing academic samples pass verified IMD Best-Track metadata (`centre_latitude`, `centre_longitude`, `imd_source_record_id`, `imd_source_timestamp_utc`).

### Task 3 — Score Semantics
- Random Forest outputs are labeled strictly as **raw uncalibrated tree-vote scores**, and Logistic Regression comparison outputs are labeled strictly as **raw uncalibrated model scores**, explicitly stating they are **not** calibrated probabilities, confidence estimates, or certainty.
