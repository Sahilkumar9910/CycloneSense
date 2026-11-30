# CycloneAI — Phase 7 Final System Acceptance Report

**Acceptance Decision:** **`PASS`** (zero `FAIL`, zero `NOT TESTED`, zero `BLOCKED` across Tasks A–H; all protected scientific code, model bundles, and datasets unchanged).  
**Audit Environment:** `C:\vscode\projects\Supervised\` | Server URL: `http://127.0.0.1:8501` | Browser Engine: Google Chrome (`1440×900` desktop + `1920×1080`, `1600×900`, `1366×768`, `820×1024`, `390×844` via Chrome DevTools Protocol).

---

## 1. Requirement Acceptance Matrix

| Requirement / Task | Status | Evidence Summary |
| :--- | :---: | :--- |
| **Task A — Clean server lifecycle** | **PASS** | Port `8501` initially occupied by legacy daemon `PID 11112` (`task-1901`); stopped cleanly (port freed); fresh daemon started (`PID 22228`, `task-2016`), `GET /api/health` returned `200`, `GET /` returned `200`, operational after Chrome reload |
| **Task B — Seven-module browser acceptance** | **PASS** | All 7 modules loaded in real Chrome with expected titles, populated content, readable satellite imagery, `0` JS exceptions, `0` console errors, `0` HTTP `400+` errors, `0 px` horizontal overflow; reload verified |
| **Task C — Academic inference (`ACAD_21`)** | **PASS** | UI selected `ACAD_21` (`2019_07 KYAAR`, `ESCS+`), triggered `POST /api/predict/sample`, rendered `IN-SAMPLE DEMONSTRATION`, RF (`ESCS+`, `0.6798` raw tree-vote), LogReg (`ESCS+`, `0.5732` uncalibrated), zero external-validation claim |
| **Task D — External inference (Tauktae `.npz`)** | **PASS** | Uploaded read-only fixture via UI (`18.5`, `71.5`, `IMD_BEST_TRACK`), rendered `EXTERNAL INPUT`, `USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`, midpoint fallback disabled, RF (`ESCS+`, `0.5565`), LogReg (`ESCS+`, `0.7356`) |
| **Task E — Negative upload regression (7 cases)** | **PASS** | Missing lat, missing lon, missing provenance ref, unsupported category, out-of-bounds centre (`35.0, 71.5`), corrupted NPZ, and missing `WV_BT` all returned HTTP `400` strict RFC 8259 JSON; `/api/health` stayed `200` |
| **Task F — Responsive testing (5 viewports)** | **PASS** | `1920×1080`, `1600×900`, `1366×768`, `820×1024`, and `390×844` verified across all 7 modules with `0 px` overflow, accessible tables/forms/imagery, and working mobile nav toggle |
| **Task G — Scientific integrity & artifact audit** | **PASS** | Verified `42` obs / `30` cyclones / `6` classes / `3-fold` grouped CV, all frozen Macro-F1 scores (`0.2108`, `0.1967`, `0.1500`, `0.1376`, `0.0588`), strict score disclaimers, and exact SHA256 hashes |
| **Task H — Demonstration readiness** | **PASS** | Step-by-step reproducible demonstration runbook written in [phase7_demonstration_runbook.md](file:///c:/vscode/projects/Supervised/reports/application/phase7_demonstration_runbook.md) including manual upload/form notes |
| **Full `unittest` validation suite** | **PASS** | `Ran 98 tests in 151.186s` → `OK (skipped=1)`, `ACTUAL_EXIT_CODE=0` (`97` passed, `0` failed, `1` pre-existing skip in [phase7_validation_test_output.txt](file:///c:/vscode/projects/Supervised/reports/application/phase7_validation_test_output.txt)) |

---

## 2. Task A — Clean Server Lifecycle Verification

- **Initial State (`8501` Occupied Check):** Port `127.0.0.1:8501` was occupied by existing background daemon (`task-1901`, listener `PID 11112`, parent `.venv` `PID 27616`, PowerShell launcher `PID 30336`). No unrelated system processes were touched.
- **Clean Shutdown Result:** Stopped `task-1901`; verified via `netstat -ano | Select-String ":8501"` and `Win32_Process` query that zero listeners on `:8501` and zero `src.dashboard.server` processes remained.
- **Fresh Server Startup:**
  - **Startup Command:** `.\.venv\Scripts\python.exe -m src.dashboard.server --host 127.0.0.1 --port 8501` (`task-2016`)
  - **Fresh Process IDs:** Listener Python `PID 22228` (`.venv` parent `PID 12000`, PowerShell `PID 19236`)
  - **Port:** `127.0.0.1:8501`
  - **Startup Log Output:** `2026-11-28 19:24:27,233 | INFO | cycloneai_dashboard | CycloneAI Research Dashboard serving on http://127.0.0.1:8501`
  - **Health Endpoint (`GET /api/health`):** `HTTP 200` → `{"status": "ok", "model_version": "cycloneai-phase4a-rf-protoA-v1.0.0"}`
  - **Root Page (`GET /`):** `HTTP 200`, `Content-Type: text/html; charset=utf-8`, `3675` bytes
  - **Post-Browser-Refresh Health (`GET /api/health`):** `HTTP 200` after `Page.reload(ignoreCache=True)` in Chrome

---

## 3. Task B — Seven-Module Chrome Acceptance (`1440×900` Desktop)

- **Global Browser Telemetry:** `0` uncaught JS exceptions, `0` console error messages, `0` HTTP `400+` responses, `0` failed network loads.
- **Browser Refresh (`Page.reload`):** Reloaded cleanly with title `CycloneAI Research Analytics Overview` and version pill `cycloneai-phase4a-rf-protoA-v1.0.0`.

| # | Module (`data-module`) | Rendered Title (`<h1>`) | Text Chars | Overflow (px) | Images Checked | Screenshot |
| :---: | :--- | :--- | :---: | :---: | :---: | :--- |
| 1 | `overview` | `CycloneAI Research Analytics Overview` | 2379 | 0 | 1 (`complete & naturalWidth > 0`) | [01_overview.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/01_overview.png) |
| 2 | `explorer` | `Satellite Explorer` | 2547 | 0 | 1 (`complete & naturalWidth > 0`) | [02_satellite_explorer.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/02_satellite_explorer.png) |
| 3 | `inference` | `Intensity Classification (Phase 4A / 4D Inference Pipeline)` | 2881 | 0 | 0 | [03_intensity_classification.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/03_intensity_classification.png) |
| 4 | `comparison` | `Protocol A Model Comparison (n = 42, 30 Cyclones)` | 1617 | 0 | 0 | [04_model_comparison.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/04_model_comparison.png) |
| 5 | `explainability` | `Explainability & Error Analysis (Training-Fold-Only)` | 2251 | 0 | 0 | [05_explainability.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/05_explainability.png) |
| 6 | `dataset` | `Dataset Explorer (Protocol A: 42 Obs / 30 Independent Cyclones)` | 2564 | 0 | 0 | [06_dataset_explorer.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/06_dataset_explorer.png) |
| 7 | `limitations` | `Research Limitations & Responsible Scope` | 2306 | 0 | 0 | [07_research_limitations.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/07_research_limitations.png) |

---

## 4. Task C — Academic Inference (`ACAD_21`, Chrome UI)

Executed via UI selection of `ACAD_21` (`2019_07 KYAAR`, True IMD Label: `ESCS+`) and clicking `Run In-Sample Demonstration` ([08_academic_acad21_inference.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/08_academic_acad21_inference.png)):

- **Evaluation Scope & Warnings:** `IN-SAMPLE DEMONSTRATION — Demonstration prediction only. This observation was included in model fitting. It is not a held-out test result.` Alongside the `RESEARCH PROTOTYPE ONLY — NOT FOR OPERATIONAL FORECASTING OR CYCLONE WARNING` notice and grouped CV context (`RF Acc: 21.43% | Macro-F1: 0.2108`, `LogReg Acc: 21.43% | Macro-F1: 0.1967`).
- **Centre Provenance:** `17.50°N, 66.50°E`, `Category: IMD_BEST_TRACK`, `Status: VERIFIED_ACADEMIC_IMD_METADATA` (`bt_row_5398`, `2019-10-27 15:00:00 UTC`), `Grid: 584×557 px (100% valid)`.
- **Random Forest (Primary Demonstration):** `ESCS+` — `Raw Averaged Tree-Vote Proportions (Random Forest)` explicitly documented as uncalibrated (`D=0.0206`, `DD=0.0338`, `CS=0.0541`, `SCS=0.1011`, `VSCS=0.1106`, `ESCS+=0.6798`).
- **Logistic Regression (Secondary Comparison):** `ESCS+` — `Uncalibrated Model Probability Estimates (Logistic Regression)` explicitly documented as uncalibrated (`D=0.0005`, `DD=0.0066`, `CS=0.0333`, `SCS=0.1949`, `VSCS=0.1915`, `ESCS+=0.5732`).

---

## 5. Task D — External Upload Inference (Tauktae Fixture, Chrome UI)

Uploaded read-only fixture [2021_02_20210517_000000_INSAT3D_20x20.npz](file:///c:/vscode/projects/Supervised/data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz) via Chrome `DOM.setFileInputFiles` with `Centre Lat = 18.5`, `Centre Lon = 71.5`, `Source Category = IMD_BEST_TRACK`, `Source Reference = IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)` ([09_external_tauktae_inference.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/09_external_tauktae_inference.png)):

- **Validation & Scope:** `Validation: PASSED`, `Scope: EXTERNAL INPUT — External input. Prediction accuracy is unknown until independently verified against ground truth.`
- **Centre Provenance & Non-Verification:** `18.50°N, 71.50°E`, `Category: IMD_BEST_TRACK`, `Status: USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`, explicit notice `"User-supplied documented source (IMD_BEST_TRACK: IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)) — not independently verified"`, midpoint fallback disabled, `Grid: 587×557 px (100% valid)`.
- **Random Forest Output:** `ESCS+` — `Raw Averaged Tree-Vote Proportions (Random Forest)` (`D=0.0196`, `DD=0.0214`, `CS=0.0619`, `SCS=0.1179`, `VSCS=0.2226`, `ESCS+=0.5565`).
- **Logistic Regression Output:** `ESCS+` — `Uncalibrated Model Probability Estimates (Logistic Regression)` (`D=0.0000`, `DD=0.0003`, `CS=0.0186`, `SCS=0.0820`, `VSCS=0.1635`, `ESCS+=0.7356`).

---

## 6. Task E — Negative Upload Regression (7 Representative Cases)

| Negative Case | HTTP Status | `input_validation_status` | Strict JSON | Health After | Exact Returned Error Message |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Missing latitude | **400** | `REJECTED` | PASS | `200` | `Explicit storm centre latitude and longitude (X-Centre-Lat, X-Centre-Lon) with documented provenance are required for uploaded crop classification; midpoint fallback is not permitted.` |
| Missing longitude | **400** | `REJECTED` | PASS | `200` | `Explicit storm centre latitude and longitude (X-Centre-Lat, X-Centre-Lon) with documented provenance are required for uploaded crop classification; midpoint fallback is not permitted.` |
| Missing provenance reference | **400** | `REJECTED` | PASS | `200` | `Documented storm centre source category (X-Centre-Source-Category) and source reference/description (X-Centre-Source-Ref) are required for uploaded crop classification.` |
| Unsupported source category | **400** | `REJECTED` | PASS | `200` | `Documented storm centre source category is required for classification. Supported categories: ['IMD_BEST_TRACK', 'VERIFIED_SATELLITE_ANALYSIS', 'OTHER_DOCUMENTED_SOURCE'].` |
| Out-of-bounds centre (`35.0, 71.5`) | **400** | `REJECTED` | PASS | `200` | `Provided storm centre (35.0, 71.5) lies outside crop bounds lat=[8.51, 28.48], lon=[61.51, 81.49].` |
| Corrupted NPZ | **400** | `REJECTED` | PASS | `200` | `Unable to read '.npz' archive cleanly: This file contains pickled (object) data. If you trust the file you can load it unsafely using the \`allow_pickle=\` keyword argument or \`pickle.load()\`.` |
| Missing `WV_BT` | **400** | `REJECTED` | PASS | `200` | `Incomplete satellite crop archive; missing required arrays: ['WV_BT'].` |

---

## 7. Task F — Responsive Browser Testing (All 5 Viewports × All 7 Modules)

| Viewport | Navigation Check | Modules Passed | Overflow (>1 px) | Image/Form/Table Clipping | Sample Screenshot |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `1920×1080` | Desktop top-nav buttons visible inside viewport | 7 / 7 | 0 / 7 | None | [responsive_1920x1080_overview.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_1920x1080_overview.png) |
| `1600×900` | Desktop top-nav buttons visible inside viewport | 7 / 7 | 0 / 7 | None | [responsive_1600x900_comparison.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_1600x900_comparison.png) |
| `1366×768` | Desktop top-nav buttons visible inside viewport | 7 / 7 | 0 / 7 | None | [responsive_1366x768_inference.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_1366x768_inference.png) |
| `820×1024` | `Menu` toggle switches nav closed → open (`true`) | 7 / 7 | 0 / 7 | None | [responsive_820x1024_explorer.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_820x1024_explorer.png) |
| `390×844` | `Menu` toggle switches nav closed → open (`true`) | 7 / 7 | 0 / 7 | None | [responsive_390x844_overview.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_390x844_overview.png), [responsive_390x844_nav_open.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_390x844_nav_open.png), [responsive_390x844_inference.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_390x844_inference.png), [responsive_390x844_dataset.png](file:///c:/vscode/projects/Supervised/reports/application/cycloneai_phase7_screenshots/responsive_390x844_dataset.png) |

Zero JavaScript exceptions and zero HTTP `400+` errors occurred across all `35` viewport × module transitions.

---

## 8. Task G — Scientific Integrity & Protected Artifact Audit

- **Protocol A Scope (`GET /api/overview`, `GET /api/dataset-explorer`):**
  - Observations: **`42`** | Independent Cyclones: **`30`** | Classes: **`6`** (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`) | CV Scheme: **`3-fold StratifiedGroupKFold grouped by cyclone_id`** | Operational System Flag: `is_operational_system = False`.
- **Frozen Primary Six-Class Metrics (`GET /api/model-comparison` → `primary_6class.models`):**
  - `RandomForestClassifier`: `overall_accuracy = 0.2143`, `balanced_accuracy = 0.228`, `macro_f1 = 0.2108`, `weighted_f1 = 0.1991`
  - `LogisticRegression`: `overall_accuracy = 0.2143`, `balanced_accuracy = 0.1984`, `macro_f1 = 0.1967`, `weighted_f1 = 0.2145`
  - `SVC`: `overall_accuracy = 0.1667`, `balanced_accuracy = 0.1614`, `macro_f1 = 0.15`, `weighted_f1 = 0.1563`
  - `SmallCycloneCNN`: `overall_accuracy = 0.1429`, `balanced_accuracy = 0.1376`, `macro_f1 = 0.1376`, `weighted_f1 = 0.1439`
  - `DummyClassifier`: `overall_accuracy = 0.2143`, `balanced_accuracy = 0.1667`, `macro_f1 = 0.0588`, `weighted_f1 = 0.0756`
- **Terminology & Safety Compliance:** RF outputs are labelled `Raw averaged tree-vote proportions`; LR outputs are labelled `Uncalibrated model probability estimates`; both explicitly disclaim calibration; external centres use `USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`; prototype warning banners appear globally and on every inference result.
- **Exact Artifact Hash Verification:**
  - **Model Bundle ([cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib)):** `c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc` (**MATCH**)
  - **External Tauktae Fixture ([2021_02_20210517_000000_INSAT3D_20x20.npz](file:///c:/vscode/projects/Supervised/data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz)):** `c0573a38a1f23df6ea85c2eacac3ab2e6437c3cba2d1292683d652657ef6db04` (**MATCH**)

---

## 9. Full Unittest Validation Summary

- **Command:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v`
- **Log File:** [phase7_validation_test_output.txt](file:///c:/vscode/projects/Supervised/reports/application/phase7_validation_test_output.txt)
- **Result:** **`Ran 98 tests in 151.186s`**, **`OK (skipped=1)`**, **`ACTUAL_EXIT_CODE=0`** (`97` passed, `0` failed, `1` pre-existing skip: `test_phase3b1_bundle_and_kelvin_crops_reconciled_with_disk` because `cycloneai_phase3b1_review_bundle.zip` is absent on disk).
