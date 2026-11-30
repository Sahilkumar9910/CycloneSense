# Phase 3E Stage 4 — Overfitting & Instability Audit

## 1. Training vs. Validation Loss Generalization Gap

| Fold | Epoch-1 Train / Val Loss | Final (Epoch-100) Train / Val Loss | Gap (Val - Train) | Train / Val Acc | Min Val Loss Epoch (Diag Only) | Val Rebound After Min |
| :---: | :---: | :---: | ---: | :---: | :---: | ---: |
| 1 | 2.0663 / 2.2718 | 1.2679 / 2.0174 | +0.7495 | 0.7407 / 0.2000 | 7 (1.8192) | +0.1982 |
| 2 | 2.2067 / 1.9418 | 1.2656 / 1.9344 | +0.6687 | 0.7143 / 0.1429 | 8 (1.7597) | +0.1747 |
| 3 | 2.1192 / 2.2132 | 1.1883 / 2.0473 | +0.8590 | 0.7931 / 0.0769 | 27 (1.9018) | +0.1455 |

Across every fold, training cross-entropy loss drops smoothly while held-out validation loss plateaus or rebounds (`>0` gap and post-minimum rebound), demonstrating memorization of training-cyclone texture relative to unseen test cyclones.

## 2. Fold-to-Fold Variability & Multi-Seed Prediction Stability

- **Primary Seed (`42`) Fold Macro-F1s:** `[0.1917, 0.1587, 0.0417]` (`mean = 0.1307`, `SD = 0.0644`).
- **Multi-Seed Stability Audit (`seeds = [42, 43, 44]`, identical hyperparameters/splits):**

| Seed | Pooled Accuracy | Balanced Accuracy | Macro-F1 | Fold Macro-F1s |
| :---: | ---: | ---: | ---: | :--- |
| 42 | 0.1429 | 0.1376 | 0.1376 | [0.1917, 0.1587, 0.0417] |
| 43 | 0.1190 | 0.1138 | 0.1069 | [0.1032, 0.0667, 0.1587] |
| 44 | 0.1190 | 0.1138 | 0.1077 | [0.0417, 0.0, 0.2444] |

- **Pairwise OOF Prediction Agreement Across Seeds:** Mean exact agreement = `0.2302`, Mean Cohen's kappa = `0.0778`.

## 3. Majority-Class Collapse & Ordinal Error Check

- **Predicted Class Distribution (`n = 42`):** `{'D': 6, 'DD': 6, 'CS': 4, 'SCS': 8, 'VSCS': 10, 'ESCS+': 8}` (Majority collapse `>=21` predictions on one class: `False`).
- **Ordinal Stage Error Profile:** Exact (`0`) = `6`, Adjacent (`±1`) = `14`, Moderate (`±2`) = `12`, Severe (`>=3`) = `10`, Mean `|Δ|` = `1.8810` stages.

## 4. Cyclone-System Dependency Audit

- Correct OOF predictions (`6/42`) come from **`6` of `30`** independent cyclones.

## 5. Final Model-Retention Decision

- **Decision:** `RETAIN_CLASSICAL_BASELINES`.
- **Comparison vs. Frozen Baselines:** SmallCycloneCNN Macro-F1 = `0.1376` (`Δ vs RF = -0.0732`, `Δ vs LogReg = -0.0591`).
- **Conclusion:** Given `N = 42` (`30` cyclones), clear train-vs-val loss divergence, fold/seed variance, and parity-or-below performance relative to interpretable 37-feature classical models, **retain `RandomForestClassifier` (`0.2108` Macro-F1) and `LogisticRegression` (`0.1967` Macro-F1) as the primary reference baselines** and reject CNN adoption at current sample size.
