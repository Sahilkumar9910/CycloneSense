# CycloneAI — Phase 3B.3 Model Development & Dashboard Plan

## 1. Target Formulation & Experimental Hygiene
- **Task:** Supervised 6-class cyclone intensity stage classification (`D:0, DD:1, CS:2, SCS:3, VSCS:4, ESCS+:5`) from calibrated Kelvin `20° × 20°` crops (`TIR1_BT`, `TIR2_BT`, `WV_BT`).
- **Strict Non-Leakage Contract:**
  - Group exclusively by `cyclone_id`.
  - Keep **primary `-15m` / `0m` observations only** (`EXACT_OR_NEAR_TARGET`, `BRACKETS_TARGET_TIME`); never include `POST_TARGET` (`+15m`) crops or duplicate both `-15m` and `+15m` for the same timestamp in training/testing.
  - Exclude `wind_speed`, `central_pressure`, and `imd_grade_original` from all input features `X`.
- **Evaluation Protocol (Updated from Phase 3B.2 for `61`-Sample Scale):**
  - Keep the **8-cyclone (`13`-sample) Phase 3B.2 test holdout** fixed and untouched during model tuning (`D:4, DD:1, CS:1, SCS:4, VSCS:1, ESCS+:2`).
  - Merge `train` (`20` cyclones, `34` samples) and `val` (`7` cyclones, `14` samples) into a **`27`-cyclone (`48`-sample) development pool evaluated via 5-fold Stratified `GroupKFold`** (grouped by `cyclone_id`) for hyperparameter tuning, because a single `14`-sample validation fold with only `1 DD` and `1 SCS` has high variance. Report both CV macro-F1 (± std) and final held-out test metrics.

---

## 2. Two Planned Experiments (Zero Training Executed Yet)

### Experiment A — Random Forest Baseline (Tabular Interpretable ML)
- **Inputs (from masked Kelvin `TIR1_BT`, `TIR2_BT`, `WV_BT` pixels inside storm radii & crop bounds):**
  - Distributional stats per band: `mean`, `std`, `min`, `max`, quantiles (`p01`, `p05`, `p10`, `p25`, `p50`, `p75`, `p90`, `p99`), skewness.
  - Physical convective thresholds: fractional cold-cloud areas (`< 235 K`, `< 210 K`, `< 195 K`).
  - Inter-channel thermodynamic indices: split-window `TIR1_BT - TIR2_BT` (cloud thickness / optical depth) and deep-convection overshooting `WV_BT - TIR1_BT` summary stats.
  - Spatial / radial texture descriptors: inner-core (`r <= 2°`) vs outer-band (`2° < r <= 6°`) radial temperature gradients and symmetric azimuthal GLCM / local Laplacian texture contrast.
- **Models & Tuning:** `LogisticRegression` (sanity linear baseline) vs `RandomForestClassifier` with `class_weight="balanced_subsample"` tuned inside 5-fold `GroupKFold`.
- **Explainability:** Permutation importance + Gini feature importance mapped to meteorological channels/radii.

### Experiment B — Three-Channel CNN (Deep Spatial Representation)
- **Inputs:** Standardized fixed-size spatial tensor (e.g. resampled `224 × 224 × 3` from native `~565–600 × 556–557` Kelvin channels `[TIR1_BT, TIR2_BT, WV_BT]`), using **training-fold-only** channel mean/std normalization.
- **Training Controls:** Lightweight pretrained/compact backbone or shallow regularized CNN with MixUp / 90° rotational invariance / focal or class-weighted cross-entropy suitable for `~48` dev crops, strictly evaluated on identical `GroupKFold` + `8`-cyclone holdout.
- **Explainability:** **Grad-CAM** overlays projected back onto native WGS84 Mercator `TIR1_BT` panels verifying eye / CDO / spiral-band focus rather than land/border artifacts.

---

## 3. Dashboard & Presentation Blueprint (`dashboard/`)
All UI visualizations and quantitative tables must read strictly from saved evaluation artifacts (`models/` / `reports/evaluation/` — never hardcoded or simulated):
1. **Dataset Overview:** Total `61` primary samples across `35` cyclones, `45` newly acquired granules (`< 4 GB`), basin/year/platform split cards.
2. **Six-Class Distribution:** Interactive chart separating raw `SuCS`/`ESCS` vs normalized `D..ESCS+`.
3. **Cyclone Explorer:** Track map + timeline per `cyclone_id` (`2016–2025`), temporal role tags (`EXACT_OR_NEAR_TARGET` vs `BRACKETS_TARGET_TIME`).
4. **Satellite Visualization:** Side-by-side `TIR1_BT`, `TIR2_BT`, `WV_BT` (Kelvin) Mercator panels with IMD storm center overlay.
5. **AI Classification Results & Model Comparison:** Random Forest vs 3-Channel CNN accuracy, macro-F1, per-class precision/recall/F1, and neighbouring-stage confusion matrices.
6. **Explainable AI:** Random Forest feature-importance bar chart + CNN Grad-CAM heatmaps on held-out test cyclones.
