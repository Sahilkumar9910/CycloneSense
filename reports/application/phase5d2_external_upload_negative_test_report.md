# Phase 5D.2 — External Upload Negative Testing Report

## 1. Test Scope & Research Invariance

All `12` test cases were executed against `POST /api/predict/upload` on the running CycloneAI dashboard server (`http://127.0.0.1:8501`) and also automated inside [test_phase5d2_external_upload_negative.py](file:///c:/vscode/projects/Supervised/tests/test_phase5d2_external_upload_negative.py). Negative cases 10–12 used temporary `.npz` files created inside `tempfile.TemporaryDirectory()`, leaving all source datasets, models, and metrics untouched:
- **Reference Fixture ([2021_02_20210517_000000_INSAT3D_20x20.npz](file:///c:/vscode/projects/Supervised/data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz)):** `SHA256 = c0573a38a1f23df6ea85c2eacac3ab2e6437c3cba2d1292683d652657ef6db04` (unchanged).
- **Persisted Model Bundle ([cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib)):** `SHA256 = c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc` (unchanged).
- **Frozen Protocol A Six-Class Metrics:** `RandomForestClassifier` Macro-F1 = `0.2108`, `LogisticRegression` = `0.1967`, `SVC` = `0.1500`, `SmallCycloneCNN` = `0.1376`, `DummyClassifier` = `0.0588`; all `210` protected prior files remain untouched.

---

## 2. Case-by-Case Execution Results (`http://127.0.0.1:8501`)

| # | Test Case | Expected | HTTP Status | `validation_status` | Strict JSON | Server `/api/health` After | API Response / Error Message |
| :---: | :--- | :---: | :---: | :--- | :---: | :---: | :--- |
| 1 | Valid Tauktae fixture with documented IMD provenance | ACCEPT | **200** | `PASSED` | PASS | OK (`200`) | `EXTERNAL INPUT`; `RF = ESCS+`, `LR = ESCS+` |
| 2 | Missing centre latitude | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Explicit storm centre latitude and longitude (X-Centre-Lat, X-Centre-Lon) with documented provenance are required for uploaded crop classification; midpoint fallback is not permitted.` |
| 3 | Missing centre longitude | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Explicit storm centre latitude and longitude (X-Centre-Lat, X-Centre-Lon) with documented provenance are required for uploaded crop classification; midpoint fallback is not permitted.` |
| 4 | Missing centre source category | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Documented storm centre source category (X-Centre-Source-Category) and source reference/description (X-Centre-Source-Ref) are required for uploaded crop classification.` |
| 5 | Missing centre source reference | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Documented storm centre source category (X-Centre-Source-Category) and source reference/description (X-Centre-Source-Ref) are required for uploaded crop classification.` |
| 6 | Unsupported source category | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Documented storm centre source category is required for classification. Supported categories: ['IMD_BEST_TRACK', 'VERIFIED_SATELLITE_ANALYSIS', 'OTHER_DOCUMENTED_SOURCE'].` |
| 7 | Latitude outside crop bounds (`35.0`) | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Provided storm centre (35.0, 71.5) lies outside crop bounds lat=[8.51, 28.48], lon=[61.51, 81.49].` |
| 8 | Longitude outside crop bounds (`92.0`) | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Provided storm centre (18.5, 92.0) lies outside crop bounds lat=[8.51, 28.48], lon=[61.51, 81.49].` |
| 9 | Corrupted NPZ archive | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Unable to read '.npz' archive cleanly: This file contains pickled (object) data...` |
| 10 | Missing required channel (`WV_BT`) | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Incomplete satellite crop archive; missing required arrays: ['WV_BT'].` |
| 11 | Incorrect channel dimensions (`90×90` vs `100×100`) | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Shape mismatch across channels/mask: TIR1=(100, 100), TIR2=(90, 90), WV=(100, 100), mask=(100, 100).` |
| 12 | Invalid coordinate arrays (`NaN` in `lat_1d`) | REJECT | **400** | `REJECTED` | PASS | OK (`200`) | `Coordinate arrays lat_1d / lon_1d contain non-finite values.` |

---

## 3. Valid Tauktae Fixture (`Case 1`) Verification Details

- **Evaluation Scope & Non-Verification Labeling:**
  - `evaluation_scope`: **`EXTERNAL INPUT`** (`is_in_sample = False`)
  - `centre_source_category`: **`IMD_BEST_TRACK`**
  - `centre_verification_status`: **`USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`**
  - `centre_provenance`: `"User-supplied documented source (IMD_BEST_TRACK: IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)) — not independently verified"`
  - `midpoint_fallback_permitted`: **`False`**
- **Score Labels & Outputs:**
  - **Random Forest (`predicted_class = ESCS+`):** `score_label = "Raw averaged tree-vote proportions"` (`{'D': 0.0196, 'DD': 0.0214, 'CS': 0.0619, 'SCS': 0.1179, 'VSCS': 0.2226, 'ESCS+': 0.5565}`), explicitly stating these are not calibrated confidence estimates.
  - **Logistic Regression (`predicted_class = ESCS+`):** `score_label = "Uncalibrated model probability estimates"` (`uncalibrated_probability_estimates = {'D': 0.0, 'DD': 0.0003, 'CS': 0.0186, 'SCS': 0.082, 'VSCS': 0.1635, 'ESCS+': 0.7356}`), explicitly stating no probability calibration has been performed.

---

## 4. Full Test-Suite Verification

- **Log File:** [phase5d2_validation_test_output.txt](file:///c:/vscode/projects/Supervised/reports/application/phase5d2_validation_test_output.txt)
- **Result:** **`Ran 98 tests in 132.713s`**, **`OK (skipped=1)`**, **`ACTUAL_EXIT_CODE=0`** (`97` passed, `0` failed, `1` pre-existing skip: `test_phase3b1_bundle_and_kelvin_crops_reconciled_with_disk` because `cycloneai_phase3b1_review_bundle.zip` is absent on disk).
