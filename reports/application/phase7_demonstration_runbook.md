# CycloneAI — Phase 7 Demonstration Runbook

**URL:** `http://127.0.0.1:8501`  
**Server Startup Command (if not already running):**
```powershell
.\.venv\Scripts\python.exe -m src.dashboard.server --host 127.0.0.1 --port 8501
```
**Pre-Demo Health Check:** `http://127.0.0.1:8501/api/health` → expect `{"status": "ok", "model_version": "cycloneai-phase4a-rf-protoA-v1.0.0"}`.

---

## Live Demonstration Sequence (9 Steps)

### Step 1 — Open Overview (`1. Overview`)
- **Action:** Load `http://127.0.0.1:8501/` in Chrome or Edge (`1. Overview` is active by default).
- **Manual Interaction:** None (initial load).
- **Talking Points:** Point out the top orange **`RESEARCH PROTOTYPE`** banner establishing that CycloneAI is an academic INSAT-3D/3DR classification prototype, not an operational cyclone warning or forecasting tool.

### Step 2 — Explain Dataset Size & Research Scope
- **Action:** Walk through the top KPI cards on `1. Overview` (`42` Protocol A observations, `30` independent cyclones grouped by `cyclone_id`, `6` IMD intensity classes, `0.2108` Random Forest grouped-CV Macro-F1).
- **Manual Interaction:** Optionally hover cards or point to the `Class Support` card highlighting `ESCS+` (`5` observations across `3` cyclones) and the `Grouped Cross-Validation` vs. `In-Sample Demo` vs. `External Input` distinction.

### Step 3 — Open Satellite Explorer (`2. Satellite Explorer`)
- **Action:** Click `2. Satellite Explorer` in the horizontal top navigation bar (or click `Open Satellite Explorer` on Overview).
- **Manual Interaction:** Click navigation tab; optionally change the dropdown (`Select Academic Observation (n = 42)`) to preview different cyclones.
- **Talking Points:** Show real calibrated 3-channel INSAT-3D brightness temperature grids in Kelvin (`TIR1_BT`, `TIR2_BT`, `WV_BT`), verified IMD storm-centre crosshair, and concentric `r <= 2°` convective core / `r <= 5°` collar rings alongside exact Kelvin min/mean/max metadata.

### Step 4 — Run `ACAD_21` Academic Classification (`3. Intensity Classification`)
- **Action:** Click `3. Intensity Classification`, locate **Option A — Academic Sample**, select **`ACAD_21 — 2019_07 KYAAR (ESCS+)`** from the dropdown, and click **`Run In-Sample Demonstration`**.
- **Manual Interaction:** **Yes** — manually choose `ACAD_21` in `#predictSampleSelect` and click `#btnRunSample`.
- **Expected Result Verification:**
  - Confirm orange **`IN-SAMPLE DEMONSTRATION`** warning banner appears (*"Demonstration prediction only. This observation was included in model fitting. It is not a held-out test result."*).
  - Highlight RF prediction (`ESCS+`, `"Raw averaged tree-vote proportions"`, `0.6798`) and Logistic Regression secondary comparison (`ESCS+`, `"Uncalibrated model probability estimates"`, `0.5732`), emphasizing that neither score is a calibrated probability.

### Step 5 — Show Grouped Model Comparison (`4. Model Comparison`)
- **Action:** Click `4. Model Comparison` in the top navigation bar.
- **Manual Interaction:** **Optional** — change the `Pooled OOF Confusion Matrix` dropdown to compare `RandomForestClassifier`, `LogisticRegression`, `SVC`, `SmallCycloneCNN`, and `DummyClassifier`.
- **Talking Points:** Show frozen 3-fold cyclone-grouped CV metrics (`RF Macro-F1 0.2108 / 21.43%`, `LogReg 0.1967 / 21.43%`, `SVC 0.1500`, `SmallCycloneCNN 0.1376`, `Dummy 0.0588`), explaining why `SmallCycloneCNN` is excluded from live inference due to severe finite-sample overfitting (`n=42`), and keep the separate 5-class diagnostic arm distinct from the primary 6-class benchmark.

### Step 6 — Explain Feature Importance & Limitations (`5. Explainability`)
- **Action:** Click `5. Explainability` in the top navigation bar.
- **Manual Interaction:** **Optional** — toggle between `RandomForestClassifier (Gini)` and `LogisticRegression` in the feature-importance selector.
- **Talking Points:** Emphasize the `Non-Causality Caveat` (`RF Spearman 0.6434`, `LogReg 0.5689`), cross-fold rank stability labels (`HIGHLY_STABLE` core-to-outer radial contrast & dual-channel Kelvin differences), class-level Kelvin medians, and ordinal adjacent-class error patterns (`Mean |Δ| ≈ 1.05`).

### Step 7 — Upload the Unseen Tauktae Fixture (`3. Intensity Classification`, Option B)
- **Action:** Return to `3. Intensity Classification`, go to **Option B — External NPZ Upload**, and upload:
  - **File:** `data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz`
  - **Centre Lat (°N):** `18.5`
  - **Centre Lon (°E):** `71.5`
  - **Source Category:** `IMD_BEST_TRACK`
  - **Documented Source Reference:** `IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)`
  - Click **`Validate & Classify External Input`**.
- **Manual Interaction:** **Yes** — select `.npz` via OS file picker (`Choose File`) and manually type coordinates, category dropdown, and source reference before clicking `#btnRunUpload`.

### Step 8 — Explain External Provenance & Prediction Semantics
- **Action:** Inspect the rendered Option B result card on `3. Intensity Classification`.
- **Manual Interaction:** Scroll through the result panels.
- **Talking Points:**
  - Point out **`EXTERNAL INPUT`** (*"prediction accuracy is unknown until independently verified against ground truth"*).
  - Highlight **`Status: USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED`** and prove that automatic crop-midpoint fallback is disabled (omitting or breaking centre coordinates/provenance returns a clear HTTP `400` rejection).
  - Contrast real physical Kelvin indicators (Tauktae `Core TIR1 Mean 189.92 K`, `Radial Contrast 90.19 K`) with uncalibrated RF (`0.5565`) and LogReg (`0.7356`) outputs (`ESCS+`).

### Step 9 — End on Research Limitations (`7. Research Limitations`)
- **Action:** Click `7. Research Limitations` in the top navigation bar.
- **Manual Interaction:** Click navigation tab.
- **Closing Talking Points:** Summarize the 8 explicit scientific constraints (`n = 42` across `30` cyclones, `ESCS+` support `5 / 3`, grouped CV variance, CNN exclusion, absence of independent held-out test set, mandatory storm-centre coordinate provenance, lack of probability calibration, and strict non-operational academic scope).
