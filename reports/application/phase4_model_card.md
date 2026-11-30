# CycloneAI Model Card (`cycloneai-phase4a-rf-protoA-v1.0.0`)

## Model Details
- **Primary Model:** `RandomForestClassifier` (`n_estimators=200`, `max_depth=4`, `min_samples_leaf=2`, `class_weight="balanced"`, `random_state=42`) with `SimpleImputer(strategy="median")`.
- **Secondary Comparison:** Standardized `LogisticRegression` (`C=1.0`, `max_iter=2000`, `class_weight="balanced"`, `random_state=42`).
- **Inputs:** 37 domain-wide, storm-centred radial (`r <= 2°`, `2° < r <= 5°`, `5° < r <= 10°`), inter-channel (`TIR1-TIR2`, `TIR1-WV`), and gradient/symmetry Kelvin features from 3-channel INSAT-3D/3DR L1C (`TIR1_BT`, `TIR2_BT`, `WV_BT`).
- **Outputs:** 6 IMD intensity classes (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`), Random Forest **raw averaged tree-vote proportions**, and Logistic Regression **uncalibrated model probability estimates**.
- **Excluded Architecture:** `SmallCycloneCNN` (`1,960` params) excluded after Phase 3E overfitting audit (`Macro-F1 = 0.1376`).

## Intended Use & Out-of-Scope Applications
- **Intended Use:** Academic benchmark and interactive satellite-intensity exploration prototype demonstrating physics-informed feature extraction and cyclone-grouped cross-validation methodology.
- **Strictly Out of Scope:** Operational tropical cyclone forecasting, track/centre detection, future rapid-intensification prediction, probability calibration, or public disaster warning.

## Evaluation Summary (Protocol A — Frozen 3-Fold `StratifiedGroupKFold`, `n=42`, `30` Cyclones)
| Model | Accuracy | Balanced Acc | Macro-F1 | Scope |
| :--- | ---: | ---: | ---: | :--- |
| `RandomForestClassifier` | 0.2143 | 0.2280 | **0.2108** | Primary 6-class reference |
| `LogisticRegression` | 0.2143 | 0.1984 | 0.1967 | Secondary comparison |
| `SVC` | 0.1667 | 0.1614 | 0.1500 | Classical RBF baseline |
| `SmallCycloneCNN` | 0.1429 | 0.1376 | 0.1376 | Exploratory CNN (excluded) |
| `DummyClassifier` | 0.2143 | 0.1667 | 0.0588 | Majority-class floor |

*(Separate 5-class `VSCS+` diagnostic: `LogisticRegression` Macro-F1 = `0.3798`, `SVC` = `0.3124`, `RandomForestClassifier` = `0.3092`, `DummyClassifier` = `0.0889`.)*

## Limitations & Ethical / Scientific Caveats
- **No External Validation:** Persisted Phase 4A pipelines are fit on all `42` Protocol A observations strictly for UI demonstration; generalization is bounded by the 3-fold grouped CV benchmarks above.
- **Known Storm Centre Required:** Inputs must supply or center around known IMD coordinates.
- **Finite-Sample & Subgroup Bias:** Only `3` cyclones represent `ESCS+`, and `INSAT-3DR` (`9` obs) has zero `VSCS`/`ESCS+` samples. Random Forest tree-vote proportions and Logistic Regression uncalibrated probability estimates are not calibrated confidence estimates (no probability calibration has been performed).
