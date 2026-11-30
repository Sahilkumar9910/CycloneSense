# Phase 3E Stage 1 — CNN Feasibility Assessment

## 1. Executive Feasibility Verdict

**Scientific Verdict:** End-to-end supervised training of a 2D Convolutional Neural Network (CNN) from scratch on **Protocol A (`n = 42` observations across `30` independent cyclones, 6 IMD classes)** is **NOT scientifically defensible as a primary or production model**, due to severe finite-sample variance, an extreme trainable-parameter-to-sample ratio (`~70:1` even for a compact `<2,000`-parameter architecture and `>10^4:1` for standard backbones), tiny per-class cyclone support (only `3` cyclones in `ESCS+`), and high inter-channel collinearity (`TIR1_BT` vs `TIR2_BT` Pearson `r = 0.9966`).

Accordingly, Stage 2–4 is executed strictly as a **controlled, minimal-capacity exploratory benchmark** (`SmallCycloneCNN`, `1,960` parameters on `32 x 32 x 3` area-binned Kelvin inputs) with zero test-time tuning, zero hyperparameter sweeps on Protocol A, and explicit overfitting auditing against the frozen 37-feature classical baselines (`RandomForestClassifier` Macro-F1 = `0.2108`, `LogisticRegression` = `0.1967`).

## 2. Native Crop Geometry & Spatial Validity

- **Observation & Cyclone Count:** `42` observations spanning `30` independent cyclones.
- **Native Crop Shapes:** Height varies across `557–608` px (mean `582.12` px), width spans `[556, 557]` px (`33` distinct `(H, W)` dimensions across `42` samples due to Mercator latitude projection scaling across `3.7°N–23.7°N`). Native grids must therefore be deterministically resampled to a fixed spatial tensor before batch convolution.
- **Spatial Validity:** `valid_mask` and finite-value checks pass for **`100.00%–100.00%`** of pixels across all `42` crops (zero NaNs/Infs).

## 3. Physical Channel Distributions & Collinearity

| Channel | Units | Pooled Min | Q05 | Mean | Std | Median | Q95 | Max | Between-Image Mean SD |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `TIR1_BT` | K | 179.86 | 204.57 | 265.39 | 29.71 | 274.01 | 296.61 | 326.14 | 11.01 |
| `TIR2_BT` | K | 179.93 | 205.48 | 262.84 | 28.78 | 270.40 | 294.51 | 322.83 | 10.98 |
| `WV_BT` | K | 179.69 | 212.73 | 238.84 | 13.27 | 241.11 | 258.31 | 267.86 | 5.26 |

- **Dynamic Range Asymmetry:** Window channels (`TIR1_BT`, `TIR2_BT`) span `~180–326` K (`SD ≈ 29–30 K`), whereas upper-tropospheric water vapor (`WV_BT`) is compressed to `179.69–267.86` K (`SD = 13.27 K`), requiring per-channel standardization fit strictly on each training fold.
- **Channel Correlations:** `TIR1_BT` vs `TIR2_BT` mean Pearson `r = 0.9966` (`range [0.9936, 0.9983]`, Spearman `0.9933`); `TIR1_BT` vs `WV_BT` Pearson `r = 0.8792`; `TIR2_BT` vs `WV_BT` Pearson `r = 0.8883`. Split-window redundancy (`r > 0.996`) increases weight collinearity risk in unregularized first-layer 2D kernels.

## 4. Class & Cyclone Support Across Frozen Folds

| IMD Class | Observations | Independent Cyclones |
| :--- | ---: | ---: |
| `D` | 9 | 9 |
| `DD` | 7 | 7 |
| `CS` | 7 | 7 |
| `SCS` | 7 | 6 |
| `VSCS` | 7 | 6 |
| `ESCS+` | 5 | 3 |

| Fold | Train Obs (Cyclones) | Test Obs (Cyclones) | Train Class Counts (`D / DD / CS / SCS / VSCS / ESCS+`) | Test Class Counts |
| :---: | :---: | :---: | :--- | :--- |
| 1 | 27 (19) | 15 (11) | 6 / 4 / 5 / 5 / 4 / 3 | 3 / 3 / 2 / 2 / 3 / 2 |
| 2 | 28 (20) | 14 (10) | 6 / 5 / 4 / 4 / 5 / 4 | 3 / 2 / 3 / 3 / 2 / 1 |
| 3 | 29 (21) | 13 (9) | 6 / 5 / 5 / 5 / 5 / 3 | 3 / 2 / 2 / 2 / 2 / 2 |

Each training fold contains only **`27–29` observations (`19–21` cyclones)** and as few as **`3` training observations (`2` cyclones) for `ESCS+`**. Spatial CNNs cannot learn generalizable multi-scale convolutional invariances across unseen cyclones from 2 training cyclones.

## 5. Data Augmentation Risks

| Augmentation Type | Physical & Meteorological Risk Assessment | Policy in Stage 2 |
| :--- | :--- | :--- |
| Brightness / Contrast Jitter / Channel Shift | **HIGH RISK (Invalid):** Destroys calibrated Planck brightness temperature in Kelvin (`<=200 K` overshooting tops vs `~295 K` SST). | **Excluded** |
| Random Crop / Scale / Zoom | **HIGH RISK (Invalid):** Violates fixed `20° x 20°` IMD storm-centred framing and shifts eyewall radius `r <= 2°` off center. | **Excluded** |
| Horizontal / Vertical Reflection | **MODERATE RISK (Chirality Reversal):** Reverses Northern Hemisphere CCW cyclonic spiral inflow into anticyclonic CW spiral handedness. | **Excluded** |
| MixUp / CutMix | **HIGH RISK (Unphysical):** Blends incompatible cloud shields and discontinuous eye temperatures across cyclone stages. | **Excluded** |
| Discrete 90° / 180° / 270° Rotations | **CONSERVATIVE:** Preserves Kelvin scale, centered eye origin, and CCW cyclonic helicity, though rotated views remain statistically correlated (do not increase independent cyclones). | **Permitted on training fold only (4x deterministic views; 0 TTA)** |
