# CycloneAI — Phase 3D Model Interpretation & Robustness Report

- **Generated (UTC):** `2026-11-27 16:53:05 UTC`
- **Fixed Primary Reference (Protocol A):** `42` observations across `30` independent cyclones, 6-class (`D, DD, CS, SCS, VSCS, ESCS+`), `37` non-leaky Kelvin features, unmodified Phase 3B.4 3-fold cyclone-grouped splits.
- **Reference Macro-F1 Baselines Preserved:** `RandomForestClassifier = 0.2108`, `LogisticRegression = 0.1967`, `SVC = 0.1500`, `DummyClassifier = 0.0588`.
- **Leakage Guard:** Training-fold-only model fits matched Phase 3C.2/3C.3 OOF predictions 100%; held-out test labels and OOF outputs were NEVER used for feature importance, scaling, or coefficient estimation. `SVC` (`kernel='rbf', probability=False`) has no linear coefficients and is excluded from feature-weight plots.

## 1. Training-Fold-Only Feature Importance & Cross-Fold Stability

### Cross-Fold Rank Correlation (Pairwise Spearman $\rho$ Across Training Folds 1–3)

| Model | Spearman(F1, F2) | Spearman(F1, F3) | Spearman(F2, F3) | Mean Pairwise Spearman |
|---|---:|---:|---:|---:|
| `RandomForestClassifier` | `0.5740` | `0.6534` | `0.7029` | `0.6434` |
| `LogisticRegression` | `0.6681` | `0.5517` | `0.4870` | `0.5689` |

### Top-10 Features & Fold Stability — `RandomForestClassifier` (`Gini Importance`)

| Feature | Mean Imp | Std | CV | Fold Ranks (`F1/F2/F3`) | Rank Range | Stability |
|---|---:|---:|---:|---|---:|---|
| `diff_tir1_minus_wv_core_r2_mean_k` | `0.0747` | `0.0169` | `0.23` | `2/3/1` | `2` | `HIGHLY_STABLE` |
| `tir1_radial_contrast_outer_minus_core_k` | `0.0739` | `0.0140` | `0.19` | `1/1/3` | `2` | `HIGHLY_STABLE` |
| `diff_tir1_minus_tir2_core_r2_mean_k` | `0.0560` | `0.0025` | `0.05` | `4/2/5` | `3` | `HIGHLY_STABLE` |
| `tir1_core_r2_mean_k` | `0.0543` | `0.0170` | `0.31` | `5/9/2` | `7` | `MODERATE_VARIANCE` |
| `wv_max_k` | `0.0447` | `0.0084` | `0.19` | `10/6/4` | `6` | `MODERATE_VARIANCE` |
| `tir1_grad_mag_core_r2_mean_k_per_px` | `0.0385` | `0.0039` | `0.10` | `9/5/11` | `6` | `MODERATE_VARIANCE` |
| `wv_core_r2_mean_k` | `0.0382` | `0.0048` | `0.12` | `11/14/8` | `6` | `MODERATE_VARIANCE` |
| `tir2_q90_k` | `0.0371` | `0.0228` | `0.61` | `3/21/19` | `18` | `HIGHLY_UNSTABLE_FOLD_DEPENDENT` |
| `wv_q90_k` | `0.0356` | `0.0087` | `0.24` | `13/16/6` | `10` | `MODERATE_VARIANCE` |
| `diff_tir1_minus_tir2_mean_k` | `0.0326` | `0.0043` | `0.13` | `15/11/9` | `6` | `MODERATE_VARIANCE` |

- **High-Variance / Fold-Dependent Features (`RandomForestClassifier`):** `15/37` features show high rank swing or fold CV (`rank_range > 12` or `CV >= 0.50`). Top examples by rank swing: `tir1_q90_k` (ranks `6/35/33`, span `29`), `tir1_collar_r2_5_mean_k` (ranks `25/4/10`, span `21`), `tir2_q90_k` (ranks `3/21/19`, span `18`), `wv_median_k` (ranks `14/13/31`, span `18`), `tir1_std_k` (ranks `34/18/16`, span `18`).

### Top-10 Features & Fold Stability — `LogisticRegression` (`Mean |Std. Coef|`)

| Feature | Mean Imp | Std | CV | Fold Ranks (`F1/F2/F3`) | Rank Range | Stability |
|---|---:|---:|---:|---|---:|---|
| `diff_tir1_minus_tir2_core_r2_mean_k` | `0.3257` | `0.0536` | `0.16` | `3/2/4` | `2` | `HIGHLY_STABLE` |
| `tir1_core_r2_std_k` | `0.3076` | `0.0289` | `0.09` | `1/3/6` | `5` | `HIGHLY_STABLE` |
| `tir1_grad_mag_core_r2_mean_k_per_px` | `0.3012` | `0.0795` | `0.26` | `9/1/9` | `8` | `MODERATE_VARIANCE` |
| `wv_max_k` | `0.2995` | `0.0877` | `0.29` | `13/6/1` | `12` | `MODERATE_VARIANCE` |
| `diff_tir1_minus_tir2_mean_k` | `0.2664` | `0.0434` | `0.16` | `6/11/3` | `8` | `MODERATE_VARIANCE` |
| `diff_tir1_minus_wv_core_r2_mean_k` | `0.2633` | `0.0143` | `0.05` | `5/5/7` | `2` | `HIGHLY_STABLE` |
| `tir1_grad_mag_mean_k_per_px` | `0.2404` | `0.0938` | `0.39` | `10/23/2` | `21` | `HIGHLY_UNSTABLE_FOLD_DEPENDENT` |
| `tir1_core_r3_quadrant_asymmetry_k` | `0.2238` | `0.0209` | `0.09` | `4/10/17` | `13` | `HIGHLY_UNSTABLE_FOLD_DEPENDENT` |
| `wv_q90_k` | `0.2224` | `0.0245` | `0.11` | `18/8/10` | `10` | `MODERATE_VARIANCE` |
| `tir1_radial_contrast_outer_minus_core_k` | `0.2187` | `0.0350` | `0.16` | `14/7/18` | `11` | `MODERATE_VARIANCE` |

- **High-Variance / Fold-Dependent Features (`LogisticRegression`):** `13/37` features show high rank swing or fold CV (`rank_range > 12` or `CV >= 0.50`). Top examples by rank swing: `tir1_min_k` (ranks `12/37/11`, span `26`), `tir2_max_k` (ranks `2/14/27`, span `25`), `tir1_max_k` (ranks `8/4/29`, span `25`), `tir1_q90_k` (ranks `11/21/33`, span `22`), `wv_min_k` (ranks `16/27/5`, span `22`).

### Logistic Regression Directional Coef Check (`D` vs `ESCS+` Across All 3 Training Folds)

Features whose standardized coefficients keep the **same sign across all 3 training folds** for both `D` and `ESCS+`:

| Feature | Mean Coef `D` | Mean Coef `ESCS+` | Mean `|Coef|` Rank |
|---|---:|---:|---:|
| `tir1_core_r2_std_k` | `-0.2408` | `-0.2819` | `3.3` |
| `tir1_grad_mag_core_r2_mean_k_per_px` | `+0.3235` | `-0.3282` | `6.3` |
| `diff_tir1_minus_wv_core_r2_mean_k` | `+0.3339` | `-0.3585` | `5.7` |
| `tir1_radial_contrast_outer_minus_core_k` | `-0.4797` | `+0.2556` | `13.0` |
| `tir1_core_r2_mean_k` | `+0.3911` | `-0.2873` | `17.3` |
| `wv_core_r2_mean_k` | `+0.4211` | `-0.1751` | `16.3` |
| `tir1_collar_r2_5_mean_k` | `+0.1197` | `-0.1603` | `17.0` |
| `diff_tir1_minus_wv_mean_k` | `-0.1231` | `-0.1628` | `23.0` |

## 2. Small Cyclone Sample Size Effect & Dedicated `ESCS+` Analysis

- **Observation vs. Independent Cyclone Distinction:** Although Protocol A has `42` observations, they arise from only **`30` independent cyclone systems** (`8` systems are multi-observation & multi-class). Removing 1 cyclone (`1–3` observations) shifts training-fold class priors and boundary geometry noticeably (`n_train = 27–29`, `19–21` cyclones).
- **`ESCS+` Bottleneck (`5` observations across ONLY `3` independent cyclones):**
  - In every CV fold, **only `2` `ESCS+` cyclones (`3–4` observations)** exist in training (`2019_02 Fani`, `2019_07 KYAAR`, `2020_01 AMPHAN` rotate 1 in test / 2 in train).
  - **Held-out OOF behavior on all 5 `ESCS+` observations:**

| Sample ID | Cyclone | Basin | Test Fold | Dummy | LogReg | RF | SVC |
|---|---|---|---:|---|---|---|---|
| `ACAD_18` | `2019_02 Fani` | `BOB` | `1` | `D` | `VSCS` | `VSCS` | `VSCS` |
| `ACAD_19` | `2019_02 Fani` | `BOB` | `1` | `D` | `SCS` | `ESCS+` | `SCS` |
| `ACAD_21` | `2019_07 KYAAR` | `AS` | `2` | `D` | `VSCS` | `ESCS+` | `VSCS` |
| `ACAD_23` | `2020_01 AMPHAN` | `BOB` | `3` | `D` | `VSCS` | `VSCS` | `VSCS` |
| `ACAD_24` | `2020_01 AMPHAN` | `BOB` | `3` | `D` | `VSCS` | `VSCS` | `VSCS` |

- Notice `LogisticRegression` predicts **`VSCS` on `4/5` `ESCS+` cases** (adjacent intensity band, `0.0000` recall on exact `ESCS+`), whereas `RandomForestClassifier` recovers **`2/5` (`0.4000` recall)** by splitting on sharp core temperature thresholds—highlighting severe fold sensitivity when `n_test(ESCS+) = 1` cyclone.

## 3. Primary Six-Class vs. Secondary Five-Class Diagnostic Comparison (`Protocol A, n=42`)

| Model | 6-Class Acc | 5-Class Acc | Δ Acc | 6-Class Macro-F1 | 5-Class Macro-F1 | Δ Macro-F1 | `VSCS+` (5-Class) F1 (`n=12, c=7`) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.2143` | `0.2857` | `+0.0714` | `0.0588` | `0.0889` | `+0.0301` | `0.4444` |
| `LogisticRegression` | `0.2143` | `0.4048` | `+0.1905` | `0.1967` | `0.3798` | `+0.1831` | `0.6364` |
| `RandomForestClassifier` | `0.2143` | `0.3571` | `+0.1428` | `0.2108` | `0.3092` | `+0.0984` | `0.6087` |
| `SVC` | `0.1667` | `0.3333` | `+0.1666` | `0.1500` | `0.3124` | `+0.1624` | `0.5455` |

- Merging rare `ESCS+` (`5` obs / `3` cyc) with adjacent `VSCS` (`7` obs / `6` cyc) into `VSCS+` (`12` obs / `7` independent cyc) resolves the extreme tail-split boundary (`VSCS+` F1 jumps to `0.6364` in `LogisticRegression` and `0.6087` in `RandomForestClassifier`, doubling overall Macro-F1 from `0.1967` -> `0.3798`).
- *(Protocol B `n=43` sensitivity note kept strictly separate: `RF` Macro-F1 `0.2905`, `LogReg` `0.2667`, `SVC` `0.2325` — differs due to both `ACAD_05` and separate fold allocation.)*

## 4. Generated Visualizations

- [phase3d_pooled_oof_confusion_matrices.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_pooled_oof_confusion_matrices.png)
- [phase3d_per_class_prf1.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_per_class_prf1.png)
- [phase3d_fold_performance_comparison.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_fold_performance_comparison.png)
- [phase3d_feature_importance_stability.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_feature_importance_stability.png)
- [phase3d_basin_platform_performance.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_basin_platform_performance.png)
- [phase3d_misclassification_analysis.png](file:///c:/vscode/projects/Supervised/reports/model/phase3d_visualizations/phase3d_misclassification_analysis.png)
