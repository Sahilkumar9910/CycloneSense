# Phase 5C.1 — Final Dashboard Content Consistency and Layout Audit

## 1. Content & Score-Semantics Corrections

### Issue 1 — Outdated Midpoint-Fallback Statement Removed
- **Locations Updated:**
  - [dashboard/app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js) (`renderLimitations()` item #6): Replaced the outdated midpoint-fallback claim (`"or fall back to the crop coordinate midpoint"`) with exact Phase 4D semantics:
    > *"Feature extraction and inference require accurate prior knowledge of storm-centre latitude/longitude. External uploads must provide coordinates within crop bounds and documented source provenance. Automatic crop-midpoint fallback is disabled. User-supplied coordinates are documented but are not independently verified."*
  - [dashboard/index.html](file:///c:/vscode/projects/Supervised/dashboard/index.html) (`.top-banner`): Replaced `"Assumes known storm centre."` with `"Requires known storm-centre coordinates with documented provenance."`

### Issue 2 — Generic Score Warning Replaced Consistently
- **Root Cause Fixed in Backend Dashboard Layer (`src/dashboard/server.py`):** The persisted Phase 4A bundle ([models/cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib)) carried the earlier generic `research_prototype_warning` string (`"Emitted scores are RAW uncalibrated model class scores"`). To preserve the exact persisted model bundle (`SHA256` unchanged) and inference logic while eliminating stale UI warnings, added `DASHBOARD_RESEARCH_WARNING` in [src/dashboard/server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py) and surfaced it consistently on `/api/overview`, `/api/predict/sample`, and `/api/predict/upload`:
  > *"Random Forest outputs raw averaged tree-vote proportions. Logistic Regression outputs uncalibrated model probability estimates. Neither has undergone probability calibration, and neither should be interpreted as calibrated confidence."*
- **Overview & Limitations Alignment ([dashboard/app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js)):** Aligned `renderOverview()` bullet points and `renderLimitations()` item #8 with the exact RF/LogReg terminology.

---

## 2. Responsive Desktop Layout Fixes (`1920×1080`, `1600×900`, `1366×768`)

Updated [dashboard/styles.css](file:///c:/vscode/projects/Supervised/dashboard/styles.css) and [dashboard/app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js) while preserving the dark navy/charcoal palette, cyan/amber accents, and 7-module navigation:
- **Prevented Horizontal Overflow:** Set `overflow-x: clip` on `html, body` and `max-width: 100%; overflow-x: auto` on `.table-wrap`.
- **Constrained Form Inputs & Long Tokens:** Replaced fixed `min-width: 180px` / `280px` constraints that forced grid/flex track expansion with `min-width: 0; width: 100%; max-width: 100%;` on `.field`, `select`, and `input`, plus `overflow-wrap: anywhere` on `.card`, `.kpi-val`, `.kpi-sub`, `.notice`, and `.chip` (eliminating overflow from long underscore status tokens such as `USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`).
- **Desktop Breakpoint Polish (`@media (max-width: 1440px)`):** Reduced sidebar width from `260px` to `232px`, tightened `.content` padding to `20px`, and collapsed dense 4-column `.grid-4.dense-cards` rows to a clean 2×2 grid below `1440px` (`1366×768` at 100% zoom) while keeping 4-column presentation at `1600×900` and `1920×1080`.
- **Confusion Matrix & Table Containment:** Wrapped `.cm-grid` in `.table-wrap` with `minmax(52px, 64px) repeat(6, minmax(36px, 1fr))` columns, wrapped physical indicator tables in `.table-wrap`, and narrowed the Explainability bar column (`min-width: 90px; width: 140px`).
- *(Browser inspection scope note: Responsive rules were verified against CSS grid breakpoints/sizing and live HTTP endpoints; direct Chrome DOM inspection remains contingent on local Chrome DevTools remote debugging.)*

---

## 3. Research Integrity & Regression Verification

- **Model Bundle & Inference Invariance:** [models/cycloneai_phase4a_bundle.joblib](file:///c:/vscode/projects/Supervised/models/cycloneai_phase4a_bundle.joblib) retains `SHA256 = c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc`; `src/models/inference_pipeline.py`, datasets, and all `210` protected prior files remain untouched. Frozen Protocol A 6-class benchmarks (`RF = 0.2108`, `LogReg = 0.1967`, `SVC = 0.1500`, `SmallCycloneCNN = 0.1376`, `Dummy = 0.0588`) remain unchanged.
- **Full Test Suite ([phase5c1_validation_test_output.txt](file:///c:/vscode/projects/Supervised/reports/application/phase5c1_validation_test_output.txt)):** Added [tests/test_phase5c1_content_layout.py](file:///c:/vscode/projects/Supervised/tests/test_phase5c1_content_layout.py) (`3` tests); full suite passed (`Ran 95 tests`, `OK (skipped=1)`, `ACTUAL_EXIT_CODE=0`, with only pre-existing skip `test_phase3b1_bundle_and_kelvin_crops_reconciled_with_disk`).
