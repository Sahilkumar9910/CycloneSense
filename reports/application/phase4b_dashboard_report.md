# Phase 4B — CycloneAI Research Dashboard Report

## 1. Architecture & Stack

- **Backend Server:** [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py) (Python 3.12 stdlib `ThreadingHTTPServer` — zero additional third-party web framework dependencies required).
- **Frontend UI:** Dark-navy/charcoal meteorological web application in [index.html](file:///c:/vscode/projects/Supervised/dashboard/index.html), [styles.css](file:///c:/vscode/projects/Supervised/dashboard/styles.css), and [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js) with cyan (`#22d3ee`) and amber (`#f59e0b`) accents, responsive CSS grid layout, loading indicators, and inline validation error banners.

## 2. Implemented Research Modules

1. **Module 1 — Overview:** Introduces CycloneAI, INSAT-3D/3DR (`3DIMG_L1C_SGP`, `3RIMG_L1C_SGP`) + IMD Best-Track (`2016–2025`), Protocol A counts (`42` obs, `30` cyclones, `6` IMD classes), frozen benchmarks (`RF Macro-F1 = 0.2108`, `LogReg = 0.1967`, `CNN = 0.1376`), and prominent research-prototype warnings.
2. **Module 2 — Satellite Explorer:** Dynamically renders genuine `.npz` crops (`/api/sample/<id>/imagery.png`) across `TIR1_BT`, `TIR2_BT`, and `WV_BT` with Kelvin colorbars, storm-centre crosshair, and `r = 2° / 5°` concentric rings alongside channel Kelvin min/mean/max tables and geolocation metadata.
3. **Module 3 — Intensity Classification:** Supports both approved academic sample selection (`POST /api/predict/sample`, labeled `IN-SAMPLE DEMONSTRATION`) and custom processed `.npz` crop upload (`POST /api/predict/upload`, labeled `EXTERNAL INPUT`), displaying validation status, `RandomForestClassifier` primary prediction (**raw averaged tree-vote proportions**), `LogisticRegression` comparison (**uncalibrated model probability estimates**), required centre provenance fields, and top physical feature explanations.
4. **Module 4 — Model Comparison:** Displays frozen 6-class Protocol A Accuracy, Balanced Accuracy, Macro-F1, Weighted-F1, interactive confusion matrices, and per-class P/R/F1/support across all 5 models (`RF`, `LogReg`, `SVC`, `SmallCycloneCNN`, `Dummy`) — with the secondary 5-class (`VSCS+`) diagnostic presented in an explicitly separated panel.
5. **Module 5 — Explainability:** Presents training-fold-only RF Gini & LogReg standardized `|coef|` stability tables, cross-fold Spearman correlations (`0.6434` RF, `0.5689` LogReg), class-level radial Kelvin medians, ordinal stage-error severity, confused class pairs, and explicit non-causality caveats.
6. **Module 6 — Dataset Explorer:** Displays class, basin (`BOB 30/22`, `AS 12/8`), platform (`INSAT-3D 33/23`, `INSAT-3DR 9/7`), temporal offset distributions, a dedicated **`ACAD_05` (`+30 min POST_TARGET`) exclusion explanation card**, and a searchable table of all `30` cyclone systems.
7. **Module 7 — Research Limitations:** Explicitly documents all 8 project constraints (`N=42` small sample size, `ESCS+` support of 3 cyclones, grouped CV, CNN overfitting, lack of external validation, known-centre assumption, no future forecasting, and no operational warning capability).

## 3. Setup & Launch Instructions

```powershell
# From repository root (c:\vscode\projects\Supervised)
.\.venv\Scripts\python.exe -m src.models.inference_pipeline
.\.venv\Scripts\python.exe -m src.dashboard.server --host 127.0.0.1 --port 8501
# Open http://127.0.0.1:8501 in browser
```
