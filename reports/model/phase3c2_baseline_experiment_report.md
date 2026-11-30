# CycloneAI — Phase 3C.2 Classical ML Baseline Experiment Report

- **Generated (UTC):** `2026-11-27 16:32:35 UTC`
- **Scope:** Genuine 3-fold cyclone-grouped classical ML baselines (`DummyClassifier`, `LogisticRegression`, `RandomForestClassifier`, `SVC`) on `37` physical Kelvin image features. **No hyperparameter grid tuning, no random row splitting, no CNN training, no fabricated predictions.**
- **Pooled OOF vs Mean-of-Fold Distinction:** Pooled OOF metrics evaluate all concatenated held-out predictions together across the full dataset (`n=42` or `n=43`), preventing distortion from tiny fold-level denominators (such as `1` test `ESCS+` sample per fold). Mean-of-fold metrics summarize fold-to-fold variance separately.

## 1. Protocol A — Primary Six-Class Results (`n=42`, Excludes `ACAD_05`)

- **Target Column:** `classification_label` | **Classes:** `D, DD, CS, SCS, VSCS, ESCS+` | **Samples:** `42` (`30` cyclones) | **Features:** `37`.

### Pooled OOF vs. Mean Fold-Level Summary

| Model | Pooled OOF Acc | Pooled Bal Acc | Pooled Macro-F1 | Pooled Weighted-F1 | Mean Fold Acc ± Std | Mean Fold Macro-F1 ± Std |
|---|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.2143` | `0.1667` | `0.0588` | `0.0756` | `0.2150 ± 0.0126` | `0.0590 ± 0.0028` |
| `LogisticRegression` | `0.2143` | `0.1984` | `0.1967` | `0.2145` | `0.2200 ± 0.1088` | `0.1963 ± 0.0926` |
| `RandomForestClassifier` | `0.2143` | `0.2280` | `0.2108` | `0.1991` | `0.2184 ± 0.0713` | `0.2058 ± 0.0320` |
| `SVC` | `0.1667` | `0.1614` | `0.1500` | `0.1563` | `0.1724 ± 0.1006` | `0.1556 ± 0.0840` |

### Per-Class Support, Precision, Recall & F1 (Pooled OOF)

| Model | Class | Support | Precision | Recall | F1-Score |
|---|---|---:|---:|---:|---:|
| `DummyClassifier` | `D` | `9` | `0.2143` | `1.0000` | `0.3529` |
| `DummyClassifier` | `DD` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `CS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `SCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `VSCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |
| `LogisticRegression` | `D` | `9` | `0.4286` | `0.3333` | `0.3750` |
| `LogisticRegression` | `DD` | `7` | `0.1429` | `0.1429` | `0.1429` |
| `LogisticRegression` | `CS` | `7` | `0.1667` | `0.1429` | `0.1538` |
| `LogisticRegression` | `SCS` | `7` | `0.3333` | `0.4286` | `0.3750` |
| `LogisticRegression` | `VSCS` | `7` | `0.1250` | `0.1429` | `0.1333` |
| `LogisticRegression` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `D` | `9` | `0.1250` | `0.1111` | `0.1176` |
| `RandomForestClassifier` | `DD` | `7` | `0.2222` | `0.2857` | `0.2500` |
| `RandomForestClassifier` | `CS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `SCS` | `7` | `0.5000` | `0.5714` | `0.5333` |
| `RandomForestClassifier` | `VSCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `ESCS+` | `5` | `0.3333` | `0.4000` | `0.3636` |
| `SVC` | `D` | `9` | `0.1667` | `0.1111` | `0.1333` |
| `SVC` | `DD` | `7` | `0.1250` | `0.1429` | `0.1333` |
| `SVC` | `CS` | `7` | `0.1250` | `0.1429` | `0.1333` |
| `SVC` | `SCS` | `7` | `0.4444` | `0.5714` | `0.5000` |
| `SVC` | `VSCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `SVC` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |

### Individual Fold Results (Cyclone-Grouped 3-Fold)

| Model | Fold | Train / Test Obs (Cyc) | Fold Acc | Fold Bal Acc | Fold Macro-F1 |
|---|---:|---|---:|---:|---:|
| `DummyClassifier` | `1` | `27 (19) / 15 (11)` | `0.2000` | `0.1667` | `0.0556` |
| `DummyClassifier` | `2` | `28 (20) / 14 (10)` | `0.2143` | `0.1667` | `0.0588` |
| `DummyClassifier` | `3` | `29 (21) / 13 (9)` | `0.2308` | `0.1667` | `0.0625` |
| `LogisticRegression` | `1` | `27 (19) / 15 (11)` | `0.0667` | `0.0833` | `0.0667` |
| `LogisticRegression` | `2` | `28 (20) / 14 (10)` | `0.2857` | `0.2500` | `0.2444` |
| `LogisticRegression` | `3` | `29 (21) / 13 (9)` | `0.3077` | `0.3056` | `0.2778` |
| `RandomForestClassifier` | `1` | `27 (19) / 15 (11)` | `0.1333` | `0.1667` | `0.1667` |
| `RandomForestClassifier` | `2` | `28 (20) / 14 (10)` | `0.2143` | `0.3056` | `0.2056` |
| `RandomForestClassifier` | `3` | `29 (21) / 13 (9)` | `0.3077` | `0.3056` | `0.2452` |
| `SVC` | `1` | `27 (19) / 15 (11)` | `0.0667` | `0.0833` | `0.0556` |
| `SVC` | `2` | `28 (20) / 14 (10)` | `0.1429` | `0.1389` | `0.1500` |
| `SVC` | `3` | `29 (21) / 13 (9)` | `0.3077` | `0.3056` | `0.2611` |

## 2. Protocol A — Secondary Five-Class Diagnostic (`n=42`, `VSCS+ESCS+ -> VSCS+`)

- **Target Column:** `diagnostic_5class_label` | **Classes:** `D, DD, CS, SCS, VSCS+` | **Samples:** `42` (`30` cyclones) | **Features:** `37`.

### Pooled OOF vs. Mean Fold-Level Summary

| Model | Pooled OOF Acc | Pooled Bal Acc | Pooled Macro-F1 | Pooled Weighted-F1 | Mean Fold Acc ± Std | Mean Fold Macro-F1 ± Std |
|---|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.2857` | `0.2000` | `0.0889` | `0.1270` | `0.2851 ± 0.0511` | `0.0882 ± 0.0127` |
| `LogisticRegression` | `0.4048` | `0.3833` | `0.3798` | `0.4090` | `0.4128 ± 0.1513` | `0.3740 ± 0.1304` |
| `RandomForestClassifier` | `0.3571` | `0.3262` | `0.3092` | `0.3444` | `0.3618 ± 0.0796` | `0.3052 ± 0.0748` |
| `SVC` | `0.3333` | `0.3159` | `0.3124` | `0.3372` | `0.3395 ± 0.1075` | `0.3211 ± 0.1090` |

### Per-Class Support, Precision, Recall & F1 (Pooled OOF)

| Model | Class | Support | Precision | Recall | F1-Score |
|---|---|---:|---:|---:|---:|
| `DummyClassifier` | `D` | `9` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `DD` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `CS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `SCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `VSCS+` | `12` | `0.2857` | `1.0000` | `0.4444` |
| `LogisticRegression` | `D` | `9` | `0.3750` | `0.3333` | `0.3529` |
| `LogisticRegression` | `DD` | `7` | `0.1429` | `0.1429` | `0.1429` |
| `LogisticRegression` | `CS` | `7` | `0.2500` | `0.2857` | `0.2667` |
| `LogisticRegression` | `SCS` | `7` | `0.4444` | `0.5714` | `0.5000` |
| `LogisticRegression` | `VSCS+` | `12` | `0.7000` | `0.5833` | `0.6364` |
| `RandomForestClassifier` | `D` | `9` | `0.2727` | `0.3333` | `0.3000` |
| `RandomForestClassifier` | `DD` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `CS` | `7` | `0.2000` | `0.1429` | `0.1667` |
| `RandomForestClassifier` | `SCS` | `7` | `0.4000` | `0.5714` | `0.4706` |
| `RandomForestClassifier` | `VSCS+` | `12` | `0.6364` | `0.5833` | `0.6087` |
| `SVC` | `D` | `9` | `0.2857` | `0.2222` | `0.2500` |
| `SVC` | `DD` | `7` | `0.1250` | `0.1429` | `0.1333` |
| `SVC` | `CS` | `7` | `0.1250` | `0.1429` | `0.1333` |
| `SVC` | `SCS` | `7` | `0.4444` | `0.5714` | `0.5000` |
| `SVC` | `VSCS+` | `12` | `0.6000` | `0.5000` | `0.5455` |

### Individual Fold Results (Cyclone-Grouped 3-Fold)

| Model | Fold | Train / Test Obs (Cyc) | Fold Acc | Fold Bal Acc | Fold Macro-F1 |
|---|---:|---|---:|---:|---:|
| `DummyClassifier` | `1` | `27 (19) / 15 (11)` | `0.3333` | `0.2000` | `0.1000` |
| `DummyClassifier` | `2` | `28 (20) / 14 (10)` | `0.2143` | `0.2000` | `0.0706` |
| `DummyClassifier` | `3` | `29 (21) / 13 (9)` | `0.3077` | `0.2000` | `0.0941` |
| `LogisticRegression` | `1` | `27 (19) / 15 (11)` | `0.2000` | `0.1800` | `0.1943` |
| `LogisticRegression` | `2` | `28 (20) / 14 (10)` | `0.5000` | `0.5000` | `0.4276` |
| `LogisticRegression` | `3` | `29 (21) / 13 (9)` | `0.5385` | `0.5667` | `0.5000` |
| `RandomForestClassifier` | `1` | `27 (19) / 15 (11)` | `0.2667` | `0.2467` | `0.2310` |
| `RandomForestClassifier` | `2` | `28 (20) / 14 (10)` | `0.3571` | `0.3333` | `0.2771` |
| `RandomForestClassifier` | `3` | `29 (21) / 13 (9)` | `0.4615` | `0.4667` | `0.4076` |
| `SVC` | `1` | `27 (19) / 15 (11)` | `0.2000` | `0.1800` | `0.1810` |
| `SVC` | `2` | `28 (20) / 14 (10)` | `0.3571` | `0.3667` | `0.3356` |
| `SVC` | `3` | `29 (21) / 13 (9)` | `0.4615` | `0.4667` | `0.4467` |

## 3. Protocol B — Temporal Sensitivity Six-Class (`n=43`, Includes `ACAD_05 +30m`)

- **Target Column:** `classification_label` | **Classes:** `D, DD, CS, SCS, VSCS, ESCS+` | **Samples:** `43` (`30` cyclones) | **Features:** `37`.

### Pooled OOF vs. Mean Fold-Level Summary

| Model | Pooled OOF Acc | Pooled Bal Acc | Pooled Macro-F1 | Pooled Weighted-F1 | Mean Fold Acc ± Std | Mean Fold Macro-F1 ± Std |
|---|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.2093` | `0.1667` | `0.0577` | `0.0725` | `0.2103 ± 0.0145` | `0.0579 ± 0.0033` |
| `LogisticRegression` | `0.2791` | `0.2616` | `0.2667` | `0.2866` | `0.2804 ± 0.0193` | `0.2495 ± 0.0475` |
| `RandomForestClassifier` | `0.3256` | `0.3058` | `0.2905` | `0.3109` | `0.3179 ± 0.1282` | `0.2846 ± 0.1338` |
| `SVC` | `0.2558` | `0.2325` | `0.2325` | `0.2563` | `0.2513 ± 0.0741` | `0.2180 ± 0.0653` |

### Per-Class Support, Precision, Recall & F1 (Pooled OOF)

| Model | Class | Support | Precision | Recall | F1-Score |
|---|---|---:|---:|---:|---:|
| `DummyClassifier` | `D` | `9` | `0.2093` | `1.0000` | `0.3462` |
| `DummyClassifier` | `DD` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `CS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `SCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `VSCS` | `8` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |
| `LogisticRegression` | `D` | `9` | `0.5714` | `0.4444` | `0.5000` |
| `LogisticRegression` | `DD` | `7` | `0.2500` | `0.2857` | `0.2667` |
| `LogisticRegression` | `CS` | `7` | `0.4000` | `0.2857` | `0.3333` |
| `LogisticRegression` | `SCS` | `7` | `0.3333` | `0.4286` | `0.3750` |
| `LogisticRegression` | `VSCS` | `8` | `0.1250` | `0.1250` | `0.1250` |
| `LogisticRegression` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `D` | `9` | `0.7000` | `0.7778` | `0.7368` |
| `RandomForestClassifier` | `DD` | `7` | `0.2857` | `0.2857` | `0.2857` |
| `RandomForestClassifier` | `CS` | `7` | `0.2000` | `0.1429` | `0.1667` |
| `RandomForestClassifier` | `SCS` | `7` | `0.3750` | `0.4286` | `0.4000` |
| `RandomForestClassifier` | `VSCS` | `8` | `0.0000` | `0.0000` | `0.0000` |
| `RandomForestClassifier` | `ESCS+` | `5` | `0.1250` | `0.2000` | `0.1538` |
| `SVC` | `D` | `9` | `0.5556` | `0.5556` | `0.5556` |
| `SVC` | `DD` | `7` | `0.1429` | `0.1429` | `0.1429` |
| `SVC` | `CS` | `7` | `0.1667` | `0.1429` | `0.1538` |
| `SVC` | `SCS` | `7` | `0.3750` | `0.4286` | `0.4000` |
| `SVC` | `VSCS` | `8` | `0.1667` | `0.1250` | `0.1429` |
| `SVC` | `ESCS+` | `5` | `0.0000` | `0.0000` | `0.0000` |

### Individual Fold Results (Cyclone-Grouped 3-Fold)

| Model | Fold | Train / Test Obs (Cyc) | Fold Acc | Fold Bal Acc | Fold Macro-F1 |
|---|---:|---|---:|---:|---:|
| `DummyClassifier` | `1` | `28 (20) / 15 (10)` | `0.2000` | `0.1667` | `0.0556` |
| `DummyClassifier` | `2` | `28 (19) / 15 (11)` | `0.2000` | `0.1667` | `0.0556` |
| `DummyClassifier` | `3` | `30 (21) / 13 (9)` | `0.2308` | `0.1667` | `0.0625` |
| `LogisticRegression` | `1` | `28 (20) / 15 (10)` | `0.2667` | `0.2500` | `0.2143` |
| `LogisticRegression` | `2` | `28 (19) / 15 (11)` | `0.2667` | `0.2500` | `0.2175` |
| `LogisticRegression` | `3` | `30 (21) / 13 (9)` | `0.3077` | `0.3056` | `0.3167` |
| `RandomForestClassifier` | `1` | `28 (20) / 15 (10)` | `0.4667` | `0.4722` | `0.4500` |
| `RandomForestClassifier` | `2` | `28 (19) / 15 (11)` | `0.3333` | `0.2778` | `0.2817` |
| `RandomForestClassifier` | `3` | `30 (21) / 13 (9)` | `0.1538` | `0.1389` | `0.1222` |
| `SVC` | `1` | `28 (20) / 15 (10)` | `0.3333` | `0.3056` | `0.2921` |
| `SVC` | `2` | `28 (19) / 15 (11)` | `0.2667` | `0.2222` | `0.2286` |
| `SVC` | `3` | `30 (21) / 13 (9)` | `0.1538` | `0.1389` | `0.1333` |

## 4. Protocol B — Temporal Sensitivity Five-Class Diagnostic (`n=43`)

- **Target Column:** `diagnostic_5class_label` | **Classes:** `D, DD, CS, SCS, VSCS+` | **Samples:** `43` (`30` cyclones) | **Features:** `37`.

### Pooled OOF vs. Mean Fold-Level Summary

| Model | Pooled OOF Acc | Pooled Bal Acc | Pooled Macro-F1 | Pooled Weighted-F1 | Mean Fold Acc ± Std | Mean Fold Macro-F1 ± Std |
|---|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.3023` | `0.2000` | `0.0929` | `0.1404` | `0.3026 ± 0.0274` | `0.0928 ± 0.0065` |
| `LogisticRegression` | `0.4419` | `0.4120` | `0.4135` | `0.4425` | `0.4462 ± 0.0653` | `0.3981 ± 0.0826` |
| `RandomForestClassifier` | `0.4186` | `0.3839` | `0.3711` | `0.4081` | `0.4137 ± 0.0926` | `0.3533 ± 0.0699` |
| `SVC` | `0.3953` | `0.3748` | `0.3746` | `0.4020` | `0.3949 ± 0.0549` | `0.3770 ± 0.0381` |

### Per-Class Support, Precision, Recall & F1 (Pooled OOF)

| Model | Class | Support | Precision | Recall | F1-Score |
|---|---|---:|---:|---:|---:|
| `DummyClassifier` | `D` | `9` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `DD` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `CS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `SCS` | `7` | `0.0000` | `0.0000` | `0.0000` |
| `DummyClassifier` | `VSCS+` | `13` | `0.3023` | `1.0000` | `0.4643` |
| `LogisticRegression` | `D` | `9` | `0.5714` | `0.4444` | `0.5000` |
| `LogisticRegression` | `DD` | `7` | `0.2500` | `0.2857` | `0.2667` |
| `LogisticRegression` | `CS` | `7` | `0.4000` | `0.2857` | `0.3333` |
| `LogisticRegression` | `SCS` | `7` | `0.3333` | `0.4286` | `0.3750` |
| `LogisticRegression` | `VSCS+` | `13` | `0.5714` | `0.6154` | `0.5926` |
| `RandomForestClassifier` | `D` | `9` | `0.5455` | `0.6667` | `0.6000` |
| `RandomForestClassifier` | `DD` | `7` | `0.2000` | `0.1429` | `0.1667` |
| `RandomForestClassifier` | `CS` | `7` | `0.1667` | `0.1429` | `0.1538` |
| `RandomForestClassifier` | `SCS` | `7` | `0.3333` | `0.4286` | `0.3750` |
| `RandomForestClassifier` | `VSCS+` | `13` | `0.5833` | `0.5385` | `0.5600` |
| `SVC` | `D` | `9` | `0.6250` | `0.5556` | `0.5882` |
| `SVC` | `DD` | `7` | `0.1429` | `0.1429` | `0.1429` |
| `SVC` | `CS` | `7` | `0.2500` | `0.2857` | `0.2667` |
| `SVC` | `SCS` | `7` | `0.3333` | `0.4286` | `0.3750` |
| `SVC` | `VSCS+` | `13` | `0.5455` | `0.4615` | `0.5000` |

### Individual Fold Results (Cyclone-Grouped 3-Fold)

| Model | Fold | Train / Test Obs (Cyc) | Fold Acc | Fold Bal Acc | Fold Macro-F1 |
|---|---:|---|---:|---:|---:|
| `DummyClassifier` | `1` | `28 (20) / 15 (10)` | `0.3333` | `0.2000` | `0.1000` |
| `DummyClassifier` | `2` | `28 (19) / 15 (11)` | `0.2667` | `0.2000` | `0.0842` |
| `DummyClassifier` | `3` | `30 (21) / 13 (9)` | `0.3077` | `0.2000` | `0.0941` |
| `LogisticRegression` | `1` | `28 (20) / 15 (10)` | `0.4000` | `0.3800` | `0.3571` |
| `LogisticRegression` | `2` | `28 (19) / 15 (11)` | `0.4000` | `0.3500` | `0.3238` |
| `LogisticRegression` | `3` | `30 (21) / 13 (9)` | `0.5385` | `0.5167` | `0.5133` |
| `RandomForestClassifier` | `1` | `28 (20) / 15 (10)` | `0.5333` | `0.4867` | `0.4300` |
| `RandomForestClassifier` | `2` | `28 (19) / 15 (11)` | `0.4000` | `0.3667` | `0.3689` |
| `RandomForestClassifier` | `3` | `30 (21) / 13 (9)` | `0.3077` | `0.2667` | `0.2610` |
| `SVC` | `1` | `28 (20) / 15 (10)` | `0.4667` | `0.4200` | `0.4133` |
| `SVC` | `2` | `28 (19) / 15 (11)` | `0.3333` | `0.3167` | `0.3243` |
| `SVC` | `3` | `30 (21) / 13 (9)` | `0.3846` | `0.3667` | `0.3933` |

## 5. Temporal Sensitivity Comparison (Protocol A `42` vs. Protocol B `43`, Primary Six-Class)

| Model | `P_A` OOF Acc | `P_B` OOF Acc | Delta Acc (`B - A`) | `P_A` Macro-F1 | `P_B` Macro-F1 | Delta Macro-F1 (`B - A`) |
|---|---:|---:|---:|---:|---:|---:|
| `DummyClassifier` | `0.2143` | `0.2093` | `-0.0050` | `0.0588` | `0.0577` | `-0.0011` |
| `LogisticRegression` | `0.2143` | `0.2791` | `+0.0648` | `0.1967` | `0.2667` | `+0.0700` |
| `RandomForestClassifier` | `0.2143` | `0.3256` | `+0.1113` | `0.2108` | `0.2905` | `+0.0797` |
| `SVC` | `0.1667` | `0.2558` | `+0.0891` | `0.1500` | `0.2325` | `+0.0825` |

## 6. Temporal Sensitivity Caveat & Model Probability Policy

- **Protocol A vs. Protocol B Fold-Allocation Confounding:** Protocol A (`42` observations) and Protocol B (`43` observations) have **separately constructed grouped fold assignments**. Therefore, differences in their metrics may reflect **both the inclusion of `ACAD_05` and changes in fold allocation** across the 30 cyclones. Do **not** attribute metric differences exclusively to `ACAD_05`, and do **not** claim that `ACAD_05` improves model performance.
- **SVC Hard-Label Policy (`probability=False`):** `SVC` is configured with `probability=False` so it generates hard-label predictions only and leaves `prob_*` columns unpopulated (`NaN`) in the combined OOF CSV. Internal Platt-scaling CV (`probability=True`) is intentionally disabled because it is not cyclone-grouped.
- **Small-Sample Constraint (`n=42` across `30` cyclones, `~27–29` training samples per fold):** With `37` features and only `3–4` `ESCS+` training samples (`2` cyclones) per fold, variance on individual held-out classes is expected and clearly exposed by the per-class tables.
- **Protocol Isolation Preserved:** Protocol A (`42`) remains the authoritative primary baseline; Protocol B (`43`) isolates `ACAD_05` (`+30m` post-target scan) cleanly without mixing samples.
- **Confusion Matrices Saved:** Full CSV and PNG heatmaps for all protocols, arms, and models are stored in [phase3c2_confusion_matrices/](file:///c:/vscode/projects/Supervised/reports/model/phase3c2_confusion_matrices).
