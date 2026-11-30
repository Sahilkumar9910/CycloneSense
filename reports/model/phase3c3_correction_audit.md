# CycloneAI — Phase 3C.3 Feature Audit and Baseline Revalidation Report

- **Generated (UTC):** `2026-11-27 16:33:15 UTC`
- **Scope:** Correction audit and full re-execution of Phase 3C.1 Kelvin feature extraction and Phase 3C.2 classical ML baselines (`DummyClassifier`, `LogisticRegression`, `RandomForestClassifier`, `SVC`) on unmodified Phase 3B.4 three-fold cyclone-grouped splits.
- **Stop Guard:** No CNN training, dashboard integration, or presentation claims performed. All `157` protected source HDF5, NPZ crop, ledger, manifest, and Phase 3B.4 split files verified unchanged.

---

## 1. Radial Annulus & Storm-Centre Origin Audit (`Task 1` & `Task 2`)

### 1.1 Crop-Origin Verification (`extract_storm_crop_arrays` vs. `.npz` Midpoint)
- Inspected `src/preprocessing/storm_cropping.py` (`evaluate_storm_crop_readiness`, `extract_storm_crop_arrays`) and all `43` `.npz` files:
  - Each `.npz` stores `['TIR1_BT', 'TIR2_BT', 'WV_BT', 'lat_1d', 'lon_1d', 'valid_mask']` cropped via discrete Mercator `bbox_to_slices(c_lat ± 10°, c_lon ± 10°)` and omits scalar centre attributes inside the `.npz`.
  - Measuring `(lat_mid, lon_mid)` from `lat_1d`/`lon_1d` against the verified IMD storm centre `(centre_latitude, centre_longitude)` in `phase3b4_temporal_sensitivity_dataset_43.csv` confirmed small pixel-quantization and Mercator nonlinearity offsets (`max |Δlat| = 0.01481°`, `max |Δlon| = 0.00967°`).
  - **Fix Applied:** `build_feature_matrix()` passes verified `centre_latitude` and `centre_longitude` directly to `extract_features_from_npz(..., centre_lat=..., centre_lon=...)` as the non-feature radial origin (`radial_origin_method = verified_imd_centre_metadata` for `43/43` samples). Raw `centre_latitude` and `centre_longitude` remain strictly excluded from `FEATURE_COLUMNS`.

### 1.2 Outer Annulus Bound Fix (`5.0° < r <= 10.0°`)
- **Defect:** `outer_r5_10 = eff_mask & (r_deg > 5.0)` previously included `56,897–66,674` square-corner pixels per image at radii `r_deg > 10.0°` (up to `~14°`).
- **Correction:** Replaced with `outer_r5_10 = eff_mask & (r_deg > 5.0) & (r_deg <= 10.0)` in `src/features/extract_kelvin_features.py`.
- **Verification (`43/43` crops):** Bounded annulus contains `182,868–209,545` valid pixels per sample (`0` empty annuli). On Protocol A (`n=42`), mean `tir1_outer_r5_10_mean_k` shifted cleanly from `270.0392 K` to `268.8772 K` (`-1.1620 K`) after removing warmer far-corner pixels.
- **Matrix Integrity:** Protocol A (`42` rows, excludes `ACAD_05`, `ACAD_10`, `ACAD_31`) and Protocol B (`43` rows, includes `ACAD_05`) match identically on the shared `42` samples, with `0` NaNs/Infs across all `37` features.

---

## 2. `SVC` Probability Calibration Audit (`Task 3`)

- **Defect:** `SVC(probability=True)` invoked scikit-learn's internal 5-fold Platt scaling CV inside each outer fold without respecting `cyclone_id` grouping.
- **Correction:** Set `SVC(..., probability=False)` in `src/models/train_classical_baselines.py` and `reports/model/phase3c2_model_configurations.json`.
- **Verification:** `SVC` produces hard-label `y_pred` outputs only (`has_probabilities=False`, zero `predict_proba` calls, all `prob_*` columns left empty/`NaN` for `SVC` rows in `phase3c2_oof_predictions_{42,43}.csv`).

---

## 3. Baseline Revalidation Summary (`Task 4` & `Task 5`)

Before-vs-after pooled OOF results across re-extracted features and corrected `SVC(probability=False)`:

| Protocol & Arm | Model | Pre-Fix OOF Acc | Revalidated OOF Acc | Pre-Fix Macro-F1 | Revalidated Macro-F1 |
|---|---|---:|---:|---:|---:|
| `P_A` (`n=42`) 6-Class | `DummyClassifier` | `0.2143` | `0.2143` | `0.0588` | `0.0588` |
| `P_A` (`n=42`) 6-Class | `LogisticRegression` | `0.2143` | `0.2143` | `0.1967` | `0.1967` |
| `P_A` (`n=42`) 6-Class | `RandomForestClassifier` | `0.2143` | `0.2143` | `0.2108` | `0.2108` |
| `P_A` (`n=42`) 6-Class | `SVC` (`probability=False`) | `0.1905` | `0.1667` | `0.1710` | `0.1500` |
| `P_A` (`n=42`) 5-Class Diag. | `DummyClassifier` | `0.2857` | `0.2857` | `0.0889` | `0.0889` |
| `P_A` (`n=42`) 5-Class Diag. | `LogisticRegression` | `0.4048` | `0.4048` | `0.3873` | `0.3798` |
| `P_A` (`n=42`) 5-Class Diag. | `RandomForestClassifier` | `0.3571` | `0.3571` | `0.3202` | `0.3092` |
| `P_A` (`n=42`) 5-Class Diag. | `SVC` (`probability=False`) | `0.3571` | `0.3333` | `0.3349` | `0.3124` |
| `P_B` (`n=43`) 6-Class | `DummyClassifier` | `0.2093` | `0.2093` | `0.0577` | `0.0577` |
| `P_B` (`n=43`) 6-Class | `LogisticRegression` | `0.2558` | `0.2791` | `0.2402` | `0.2667` |
| `P_B` (`n=43`) 6-Class | `RandomForestClassifier` | `0.3256` | `0.3256` | `0.2854` | `0.2905` |
| `P_B` (`n=43`) 6-Class | `SVC` (`probability=False`) | `0.2558` | `0.2558` | `0.2325` | `0.2325` |

**Mandatory Temporal Sensitivity Interpretation:**
Protocol A and Protocol B have **separately constructed grouped fold assignments**. Therefore, differences in their metrics may reflect **both the inclusion of `ACAD_05` and changes in fold allocation**. Metric increases in Protocol B are **not** attributed exclusively to `ACAD_05`, and no claim is made that `ACAD_05` improves model performance.
