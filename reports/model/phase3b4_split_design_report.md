# CycloneAI — Phase 3B.4 Final Leakage-Safe Dataset Split Design Report

- **Generated (UTC):** `2026-11-27 09:18:18 UTC`
- **Scope:** Dataset construction, split generation, and validation only. **Zero models trained; zero performance metrics or predictions generated.**

## 1. Verified Runtime Environment & Actual `scikit-learn` Configuration

- **Python:** `3.12.3` (`C:\vscode\projects\Supervised\.venv\Scripts\python.exe`)
- **scikit-learn:** `1.9.1` (actual `sklearn.model_selection.StratifiedGroupKFold` installed and executed)
- **NumPy:** `2.5.3` | **pandas:** `3.0.6` | **SciPy:** `1.18.1` | **h5py:** `3.16.0` | **matplotlib:** `3.11.2`
- **Splitter Parameters:** `StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42)`, `groups=cyclone_id`.

## 2. Experimental Dataset Protocols

- **Protocol A (`PROTOCOL_A_PRIMARY` — Strict Primary Dataset):** **`42` observations** across **`30` independent cyclones** ([phase3b4_primary_dataset_42.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_primary_dataset_42.csv)).
  - **Excluded:** `ACAD_05` (`bt_row_5229`, `2019_02` `Fani`, `VSCS`), whose physical INSAT-3D scan (`2019-04-29 21:30:03–21:56:53 UTC`) occurred `+30.0` min strictly after IMD $T_0$ (`2019-04-29 21:00:00 UTC`).
- **Protocol B (`PROTOCOL_B_TEMPORAL_SENSITIVITY` — Temporal Sensitivity Dataset):** **`43` observations** across **`30` independent cyclones** ([phase3b4_temporal_sensitivity_dataset_43.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_temporal_sensitivity_dataset_43.csv)).
  - Includes `ACAD_05` explicitly tagged `TEMPORAL_POST_TARGET_ANOMALY_PLUS30` strictly for post-target sensitivity comparison; never mixed with Protocol A.
- **Permanently Excluded Ambiguous Archive Records:**
  - `ACAD_10` (`bt_row_5643`, `2020_01` `AMPHAN`, `VSCS`): `AMBIGUOUS_CANDIDATE: Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_20MAY2020_1130_L1C_SGP_V01R00.h5', '3DIMG_20MAY2020_1230_L1C_SGP_V01R00.h5']`.
  - `ACAD_31` (`bt_row_4642`, `2016_07` `UNKNOWN`, `D`): `AMBIGUOUS_CANDIDATE: Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_04NOV2016_0230_L1C_SGP_V01R00.h5', '3DIMG_04NOV2016_0330_L1C_SGP_V01R00.h5']`.

## 3. Protocol A (42 Observations) — Three-Fold StratifiedGroupKFold

- **Splitter Output Summary:** All 6 primary classes covered in train & test of every fold = `True`; all 5 diagnostic classes covered = `True`; zero cyclone overlap verified = `True`.

### Primary Six-Class Support (`D / DD / CS / SCS / VSCS / ESCS+`)

| Fold | Train Obs (Cyc) | Test Obs (Cyc) | Test 6-Class Obs | Test 6-Class Cyclones | Train 6-Class Obs | Missing Test/Train | Test Basin (`BOB / AS`) | Test Platform (`3D / 3DR`) |
|---|---:|---:|---|---|---|---|---|---|
| Fold 1 | `27 (19)` | `15 (11)` | `3 / 3 / 2 / 2 / 3 / 2` | `3 / 3 / 2 / 2 / 3 / 1` | `6 / 4 / 5 / 5 / 4 / 3` | `None / None` | `13 / 2` | `9 / 6` |
| Fold 2 | `28 (20)` | `14 (10)` | `3 / 2 / 3 / 3 / 2 / 1` | `3 / 2 / 3 / 2 / 1 / 1` | `6 / 5 / 4 / 4 / 5 / 4` | `None / None` | `7 / 7` | `13 / 1` |
| Fold 3 | `29 (21)` | `13 (9)` | `3 / 2 / 2 / 2 / 2 / 2` | `3 / 2 / 2 / 2 / 2 / 1` | `6 / 5 / 5 / 5 / 5 / 3` | `None / None` | `10 / 3` | `11 / 2` |

### Secondary Five-Class Diagnostic Support (`D / DD / CS / SCS / VSCS+`, merging `VSCS` + `ESCS+`)

| Fold | Test 5-Class Obs | Test 5-Class Cyclones | Train 5-Class Obs | Missing Test/Train |
|---|---|---|---|---|
| Fold 1 | `3 / 3 / 2 / 2 / 5` | `3 / 3 / 2 / 2 / 3` | `6 / 4 / 5 / 5 / 7` | `None / None` |
| Fold 2 | `3 / 2 / 3 / 3 / 3` | `3 / 2 / 3 / 2 / 2` | `6 / 5 / 4 / 4 / 9` | `None / None` |
| Fold 3 | `3 / 2 / 2 / 2 / 4` | `3 / 2 / 2 / 2 / 3` | `6 / 5 / 5 / 5 / 8` | `None / None` |

## 4. Protocol B (43 Observations) — Three-Fold StratifiedGroupKFold Sensitivity

- **Splitter Output Summary:** All 6 primary classes covered in train & test of every fold = `True`; all 5 diagnostic classes covered = `True`; zero cyclone overlap verified = `True`.

### Primary Six-Class Support (`D / DD / CS / SCS / VSCS / ESCS+`)

| Fold | Train Obs (Cyc) | Test Obs (Cyc) | Test 6-Class Obs | Test 6-Class Cyclones | Train 6-Class Obs | Missing Test/Train | Test Basin (`BOB / AS`) | Test Platform (`3D / 3DR`) |
|---|---:|---:|---|---|---|---|---|---|
| Fold 1 | `28 (20)` | `15 (10)` | `3 / 2 / 3 / 2 / 3 / 2` | `3 / 2 / 3 / 2 / 2 / 1` | `6 / 5 / 4 / 5 / 5 / 3` | `None / None` | `14 / 1` | `11 / 4` |
| Fold 2 | `28 (19)` | `15 (11)` | `3 / 3 / 2 / 3 / 2 / 2` | `3 / 3 / 2 / 2 / 2 / 1` | `6 / 4 / 5 / 4 / 6 / 3` | `None / None` | `7 / 8` | `13 / 2` |
| Fold 3 | `30 (21)` | `13 (9)` | `3 / 2 / 2 / 2 / 3 / 1` | `3 / 2 / 2 / 2 / 2 / 1` | `6 / 5 / 5 / 5 / 5 / 4` | `None / None` | `10 / 3` | `10 / 3` |

### Secondary Five-Class Diagnostic Support (`D / DD / CS / SCS / VSCS+`, merging `VSCS` + `ESCS+`)

| Fold | Test 5-Class Obs | Test 5-Class Cyclones | Train 5-Class Obs | Missing Test/Train |
|---|---|---|---|---|
| Fold 1 | `3 / 2 / 3 / 2 / 5` | `3 / 2 / 3 / 2 / 2` | `6 / 5 / 4 / 5 / 8` | `None / None` |
| Fold 2 | `3 / 3 / 2 / 3 / 4` | `3 / 3 / 2 / 2 / 3` | `6 / 4 / 5 / 4 / 9` | `None / None` |
| Fold 3 | `3 / 2 / 2 / 2 / 4` | `3 / 2 / 2 / 2 / 3` | `6 / 5 / 5 / 5 / 9` | `None / None` |

## 5. Multi-Class Cyclone Group Preservation Check (8 Systems)

All 8 cyclones spanning multiple intensity classes were verified unsplit across all 3 folds in both Protocol A and Protocol B (labels remain strictly observation-level):

| `cyclone_id` | Name | Basin | Obs (`P_A` / `P_B`) | Classes (`P_A` / `P_B`) | `P_A` Test Fold | `P_B` Test Fold | Intact |
|---|---|---|---:|---|---:|---:|---|
| `2018_13` | `GAJA` | `BOB` | `2 / 2` | `VSCS;SCS / VSCS;SCS` | `3` | `3` | `True` |
| `2019_02` | `Fani` | `BOB` | `3 / 4` | `VSCS;ESCS+;ESCS+ / VSCS;VSCS;ESCS+;ESCS+` | `1` | `1` | `True` |
| `2019_03` | `Vayu` | `AS` | `2 / 2` | `VSCS;SCS / VSCS;SCS` | `3` | `2` | `True` |
| `2019_07` | `KYAAR` | `AS` | `2 / 2` | `ESCS+;SCS / ESCS+;SCS` | `2` | `3` | `True` |
| `2019_10` | `PAWAN` | `AS` | `2 / 2` | `DD;CS / DD;CS` | `2` | `2` | `True` |
| `2021_03` | `YAAS` | `BOB` | `2 / 2` | `VSCS;SCS / VSCS;SCS` | `1` | `1` | `True` |
| `2024_12` | `Fengal` | `BOB` | `2 / 2` | `DD;CS / DD;CS` | `3` | `3` | `True` |
| `2025_14` | `SENYAR` | `BOB` | `2 / 2` | `DD;CS / DD;CS` | `1` | `1` | `True` |

## 6. Secondary Five-Class Diagnostic Mapping Note

- Primary experiment remains strictly six-class (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`) per project specification.
- Secondary diagnostic column `diagnostic_5class_label` adds `{VSCS, ESCS+} -> VSCS+` alongside unmodified `classification_label` to address `ESCS+` small-sample variance (`3` cyclones, `1` test cyclone per fold).

## 7. Out-of-Fold Index Summary

- Combined OOF index ([phase3b4_oof_evaluation_index.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b4_oof_evaluation_index.csv)): `88` rows (`42` Protocol A OOF slots + `1` `ACAD_05` Protocol A exclusion row + `43` Protocol B OOF slots + `2` unresolved exclusion rows `ACAD_10`, `ACAD_31`). Zero prediction or metric columns present.
