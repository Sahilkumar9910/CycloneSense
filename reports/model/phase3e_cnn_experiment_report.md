# Phase 3E Stage 2–3 — Controlled Exploratory CNN Experiment Report

## 1. Controlled Architecture & Leakage-Free Protocol

- **Model:** `SmallCycloneCNN` (pure deterministic NumPy 2D CNN, **`1,960` trainable parameters**): `Conv2d(3->6, 3x3, pad=1) -> ReLU -> MaxPool(2)` -> `Conv2d(6->10, 3x3, pad=1) -> ReLU -> MaxPool(2)` -> `Conv2d(10->12, 3x3, pad=1) -> ReLU` -> `GlobalAvgPool + GlobalMaxPool (24-dim)` -> `Dropout(0.25)` -> `Linear(24->6)`.
- **Physical Input:** All 3 Kelvin channels (`TIR1_BT`, `TIR2_BT`, `WV_BT`), deterministically downsampled via non-aliasing adaptive area-mean binning from native `(557–608 x 556–557)` crops to `(3, 32, 32)` (`0.625°/px` resolution).
- **Training-Only Normalization & Weights:** Per-channel mean/SD computed strictly on each fold's training set (`27–29` samples) prior to standardizing train and held-out test inputs; inverse-frequency class weights computed strictly on `y_train`; L2 weight decay `5e-3`; fixed Adam optimization (`lr=2e-3`, `100` epochs, zero early stopping or checkpoint selection on validation fold).
- **Splits:** Exact frozen Phase 3B.4 `StratifiedGroupKFold` (`cyclone_id` grouping) for Protocol A (`n = 42`, `30` cyclones). Protocol B (`n = 43`) was not used.

## 2. Pooled OOF Comparison Against Frozen Classical Baselines

| Model | Family | Features / Input | Accuracy | Balanced Acc | Macro-F1 | Weighted-F1 |
| :--- | :--- | :--- | ---: | ---: | ---: | ---: |
| **SmallCycloneCNN (Exploratory)** | Spatial 2D CNN (`1,960` params) | `32x32x3` Kelvin | **0.1429** | **0.1376** | **0.1376** | **0.1439** |
| RandomForestClassifier (Frozen 3C.3) | Shallow Tree Ensemble | `37` Kelvin stats | 0.2143 | 0.2280 | 0.2108 | 0.1991 |
| LogisticRegression (Frozen 3C.3) | Standardized Linear | `37` Kelvin stats | 0.2143 | 0.1984 | 0.1967 | 0.2145 |
| SVC (Frozen 3C.3) | RBF Kernel SVM | `37` Kelvin stats | 0.1667 | 0.1614 | 0.1500 | 0.1563 |
| DummyClassifier (Frozen 3C.3) | Majority Baseline | Class prior only | 0.2143 | 0.1667 | 0.0588 | 0.0756 |

## 3. Per-Class Pooled OOF Performance (`SmallCycloneCNN`, `n = 42`)

| IMD Class | Support (Obs) | Precision | Recall | F1-Score |
| :--- | ---: | ---: | ---: | ---: |
| `D` | 9 | 0.1667 | 0.1111 | 0.1333 |
| `DD` | 7 | 0.3333 | 0.2857 | 0.3077 |
| `CS` | 7 | 0.0000 | 0.0000 | 0.0000 |
| `SCS` | 7 | 0.2500 | 0.2857 | 0.2667 |
| `VSCS` | 7 | 0.1000 | 0.1429 | 0.1176 |
| `ESCS+` | 5 | 0.0000 | 0.0000 | 0.0000 |

## 4. Fold-Wise Variation & Per-Fold Channel Normalization

| Fold | Train / Test Obs (Cyclones) | Train CE Loss (End) | Val CE Loss (End) | Val Accuracy | Val Balanced Acc | Val Macro-F1 |
| :---: | :---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 27 (19) / 15 (11) | 1.2679 | 2.0174 | 0.2000 | 0.1944 | 0.1917 |
| 2 | 28 (20) / 14 (10) | 1.2656 | 1.9344 | 0.1429 | 0.1389 | 0.1587 |
| 3 | 29 (21) / 13 (9) | 1.1883 | 2.0473 | 0.0769 | 0.0556 | 0.0417 |

- **Cross-Fold Macro-F1 Summary:** Mean = `0.1307`, SD = `0.0644`, Range = `[0.0417, 0.1917]`.
- **Visualizations:** See [phase3e_cnn_confusion_matrix.png](file:///c:/vscode/projects/Supervised/reports/model/phase3e_cnn_confusion_matrix.png) and [phase3e_cnn_learning_curves/](file:///c:/vscode/projects/Supervised/reports/model/phase3e_cnn_learning_curves/).
