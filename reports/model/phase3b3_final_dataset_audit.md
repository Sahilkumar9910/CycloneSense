# CycloneAI — Phase 3B.3 Final Dataset Audit & Model Readiness Report

- **Generated (UTC):** `2026-11-27 08:45:17 UTC`
- **Scope Audited:** Batch 1 (`15`), Batch 2 (`12`), Batch 3 (`16`) -> **`43` observations** across **`30` independent cyclones**.
- **Cross-Source & Binary Reconciliation Status:** `PASS (0 issues)`
- **Mutation / Model Training Guard:** Zero raw files, crops, ledgers, manifests, or best-track files modified; zero models trained or metrics computed.

## 1. Critical Temporal-Offset Audit

Independently recomputed `offset_minutes = satellite_observation_time - IMD_target_time` across all 6 timestamp sources (`best_track.csv`, `mosdac_manifest.csv`, `phase3b3_academic_candidate_selection.csv`, `phase3b3_catalog_verification.csv`, batch download ledgers, live HDF5 root attributes, and crop ledgers):

- **Exact Signed Offset Distribution (`n=43`):** `{"-15": 9, "-1": 1, "0": 32, "30": 1}` (`-15 min: 9`, `-1 min: 1`, `0 min: 32`, `+30 min: 1`).
- **Exact `+30`-Minute Sample Identified:** **`ACAD_05`** (`bt_row_5229`, Cyclone `2019_02` `Fani`, Class `VSCS`, Batch `BATCH_1`).
  - IMD source / manifest / crop target time: `2019-04-29 21:00:00 UTC`.
  - Candidate selection pre-catalog nominal placeholder: `2019-04-29 21:00:00 UTC` (`planned_offset_minutes=0.0`).
  - MOSDAC catalog (`metaid=7189632`), live HDF5 nominal attribute, download ledger & crop ledger: **`2019-04-29 21:30:00 UTC`** (`3DIMG_29APR2019_2130_L1C_SGP_V01R00.h5`).
  - Actual physical scan window inside HDF5: **`2019-04-29 21:30:03 UTC` -> `2019-04-29 21:56:53 UTC`** (`+30.05m` to `+56.88m` **strictly after** IMD $T_0$).
  - **Root Cause & Physical Role:** OpenSearch returned only 1 granule in the `T0 ± 30m` window (`21:00 UTC` was absent from MOSDAC archive; `20:30 UTC` absent), so `catalog_verification` matched `21:30 UTC` (`+30.0m`) under `UNAMBIGUOUS_INSAT3D_NEAREST` while retaining `EXACT_OR_NEAR_TARGET`. Physically, `scan_start > T0`, so its true role is **`POST_TARGET`**.
  - **Recommendation:** Do **NOT** alter its timestamp. Flag `ACAD_05` (`TEMPORAL_POST_TARGET_ANOMALY_PLUS30`) and **exclude `ACAD_05` in strict non-post-target primary training/evaluation (`n=42`)**, keeping a comparison run with `n=43` only as temporal-window sensitivity. Excluding `ACAD_05` still preserves Cyclone `2019_02` (`Fani`, retaining `ACAD_06` `VSCS`, `ACAD_18` `ESCS+`, `ACAD_19` `ESCS+`) and leaves `VSCS` with `7` observations across the exact same `6` independent cyclones.
- **Minor Negative `INSAT-3D` Offset Verified Genuine:** `ACAD_27` (`bt_row_5813`, `2021_03` `YAAS`) has IMD `2021-05-25 00:00:00 UTC` and HDF5 nominal `2021-05-24 23:59:00 UTC` (`scan_start=2021-05-24 23:59:59 UTC`, `-1.0 min`) preserved faithfully without rounding.
- **INSAT-3DR Policy A Compliance:** All `9/9` `INSAT-3DR` observations use the approved `-15.0 min` candidate (`BRACKETS_TARGET_TIME`, `POLICY_A_PRIMARY_MINUS15`). Zero `INSAT-3DR` `POST_TARGET` (`+15m`) candidates entered.
- **Excluded Records & Anti-Rounding Verification:** Zero `ACAD_10` or `ACAD_31` records included; zero IMD target or HDF5 observation timestamps were silently rounded or substituted (`imd_targets_identical_all_sources=True` and `sat_obs_timestamps_identical_all_sources=True` for `43/43` rows).

See full 43-row trace in [phase3b3_temporal_offset_audit.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b3_temporal_offset_audit.csv).

## 2. Cross-Batch Reconciliation & Pilot Separation

- **Unique Identifiers:** `43/43` unique `academic_sample_id` (`ACAD_01..ACAD_09`, `ACAD_11..ACAD_30`, `ACAD_32..ACAD_45`); `43/43` unique `imd_source_record_id` (`0` duplicate IMD observations).
- **Label, Cyclone & Platform Integrity:** `43/43` match `best_track.csv` (`imd_grade -> map_imd_grade_to_class`), `mosdac_manifest.csv`, `phase3b3_academic_candidate_selection.csv`, `phase3b3_catalog_verification.csv`, download ledgers, and crop ledgers.
- **HDF5 & NPZ Binary Verification:** Live read-only checks verified `43/43` raw HDF5 SHA256 hashes & byte sizes, required channels (`IMG_TIR1`, `IMG_TIR2`, `IMG_WV`), and `43/43` calibrated Kelvin NPZ crops (`TIR1_BT,TIR2_BT,WV_BT` float32 in `[150, 350]` K, `lat_1d`, `lon_1d`, `valid_mask`, `100.0%` valid pixels, native `557–608 × 556–557` px dimensions, zero `224×224` resizing).
- **Prior Pilots Kept Strictly Separate:** Original pilot (`8` HDF5 / `8` IMD obs / `2` cyclones) and Phase 3B.1 controlled pilot (`12` HDF5 granules / `8` unique IMD obs / `8` cyclones, including `4` paired `+15m` sensitivity files) have **`0` overlap** (`overlap_orig=[]`, `overlap_p3b1=[]`) with these `43` primary observations.

## 3. Cyclone-Level Leakage Audit & Multi-Class Cyclones

- **Independent Cyclones:** `30` unique `cyclone_id` groups across `43` observations (`100%` of future splits MUST group by `cyclone_id`).
- **Multi-Class Cyclones Detected (`8` of `30` systems):** Cyclones containing observations across more than one intensity class:

| `cyclone_id` | Name | Basin | Obs | Academic IDs | Classes Observed | Offsets (min) |
|---|---|---|---:|---|---|---|
| `2018_13` | `GAJA` | `BOB` | `2` | `ACAD_17;ACAD_04` | `SCS;VSCS` | `0;0` |
| `2019_02` | `Fani` | `BOB` | `4` | `ACAD_05;ACAD_06;ACAD_18;ACAD_19` | `VSCS;VSCS;ESCS+;ESCS+` | `30;0;0;0` |
| `2019_03` | `Vayu` | `AS` | `2` | `ACAD_07;ACAD_20` | `VSCS;SCS` | `0;0` |
| `2019_07` | `KYAAR` | `AS` | `2` | `ACAD_21;ACAD_22` | `ESCS+;SCS` | `0;0` |
| `2019_10` | `PAWAN` | `AS` | `2` | `ACAD_08;ACAD_34` | `DD;CS` | `0;0` |
| `2021_03` | `YAAS` | `BOB` | `2` | `ACAD_27;ACAD_11` | `SCS;VSCS` | `-1;0` |
| `2024_12` | `Fengal` | `BOB` | `2` | `ACAD_15;ACAD_41` | `DD;CS` | `-15;-15` |
| `2025_14` | `SENYAR` | `BOB` | `2` | `ACAD_44;ACAD_16` | `CS;DD` | `-15;-15` |

Full 30-cyclone table saved in [phase3b3_cyclone_grouping.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3b3_cyclone_grouping.csv).

## 4. Class Support & Grouped Split Feasibility

### 4.1 Per-Class Support (`n=43` Full Primary vs `n=42` Excluding `ACAD_05`)

| Class | Obs (`n=43`) | Obs (`n=42`) | Indep. Cyclones | Basin (`BOB / AS` obs) | Platform (`3D / 3DR` obs) |
|---|---:|---:|---:|---|---|
| `D` | `9` | `9` | `9` (`9` in n=42) | `7 / 2` | `7 / 2` |
| `DD` | `7` | `7` | `7` (`7` in n=42) | `5 / 2` | `4 / 3` |
| `CS` | `7` | `7` | `7` (`7` in n=42) | `6 / 1` | `4 / 3` |
| `SCS` | `7` | `7` | `6` (`6` in n=42) | `3 / 4` | `6 / 1` |
| `VSCS` | `8` | `7` | `6` (`6` in n=42) | `6 / 2` | `8 / 0` |
| `ESCS+` | `5` | `5` | `3` (`3` in n=42) | `4 / 1` | `5 / 0` |

### 4.2 In-Memory `StratifiedGroupKFold` Inspection (`cyclone_id`-Grouped)

- **5-Fold `StratifiedGroupKFold` (`n=43`, 200 seeds searched):** `0/200` seeds achieve 6-class coverage across all 5 test folds (`all_folds_have_all_6_classes=False`). **Mathematically infeasible** because `ESCS+` exists in only `3` independent cyclones (`2019_02, 2019_07, 2020_01`), guaranteeing `>= 2` empty `ESCS+` test folds.

| 5-Fold (`n=43`) Best Fold | Test Cyclones | Test Obs | Test Class Counts (`D / DD / CS / SCS / VSCS / ESCS+`) | Missing Test Classes |
|---|---:|---:|---|---|
| Fold 1 | `6` | `9` | `2 / 1 / 1 / 1 / 2 / 2` | `None` |
| Fold 2 | `7` | `9` | `2 / 1 / 1 / 1 / 2 / 2` | `None` |
| Fold 3 | `5` | `8` | `2 / 1 / 1 / 2 / 1 / 1` | `None` |
| Fold 4 | `6` | `8` | `2 / 2 / 2 / 1 / 1 / 0` | `ESCS+` |
| Fold 5 | `6` | `9` | `1 / 2 / 2 / 2 / 2 / 0` | `ESCS+` |

- **3-Fold `StratifiedGroupKFold` (`n=43`, 200 seeds searched):** `200/200` seeds cover all 6 classes in every train & test fold (`all_folds_have_all_6_classes=True`, same for `n=42` without `ACAD_05`: `200/200`). Every fold keeps `>= 2` `ESCS+` cyclones in train and `1` `ESCS+` cyclone in test with `0` cyclone overlap.

| 3-Fold (`n=43`) Best Fold | Test Cyclones | Test Obs | Train Obs | Test Class Counts (`D / DD / CS / SCS / VSCS / ESCS+`) | Train Class Counts (`D / DD / CS / SCS / VSCS / ESCS+`) |
|---|---:|---:|---:|---|---|
| Fold 1 | `9` | `14` | `29` | `3 / 2 / 2 / 2 / 3 / 2` | `6 / 5 / 5 / 5 / 5 / 3` |
| Fold 2 | `10` | `14` | `29` | `3 / 2 / 2 / 2 / 3 / 2` | `6 / 5 / 5 / 5 / 5 / 3` |
| Fold 3 | `11` | `15` | `28` | `3 / 3 / 3 / 3 / 2 / 1` | `6 / 4 / 4 / 4 / 6 / 4` |

### 4.3 Explicit Statistical Feasibility Verdict & Evaluation Strategy

- **Explicit Verdict:** 5-fold 6-class cyclone-grouped validation is mathematically infeasible (0/200 seeds cover all 6 classes across 5 test folds because ESCS+ has only 3 independent cyclones). 3-fold StratifiedGroupKFold CAN place 1 ESCS+ cyclone in each test fold and 2 ESCS+ cyclones in each train fold (plus all remaining 5 classes), but per-fold 6-class test metrics have high finite-sample variance (min test support = 1 cyclone / 1-2 observations in ESCS+, CS, DD, SCS, VSCS). Recommended strategy: (1) use 3-fold Cyclone-Grouped CV with Out-of-Fold (OOF) pooled predictions across all n=43 observations for primary reporting, (2) run sensitivity evaluation excluding ACAD_05 (strict non-post-target n=42) to verify +30m timing does not bias accuracy, and (3) include coarse/5-class tail-merged (VSCS+ESCS+) reporting as an auxiliary stability check alongside honest 6-class OOF reporting.

## 5. Dataset Integrity, Quality & Storage Summary

- **Crop Status (`n=43`):** `{"CROPPED_AND_QC_PASS": 43}` (`43/43` `CROPPED_AND_QC_PASS`, `0` failures).
- **Missing & Invalid Pixel Statistics:** Crop outputs are `100.0%` valid across all `43` files (`0` NaNs/Infs after cloud/fill masking). Raw full-disk HDF5 pre-crop fill-value masking appeared in `27/43` granules (min `0.0000%`, mean `0.0154%`, max `0.1296%` across full-disk channels).
- **MOSDAC Warning Categories Across All `43` Granules (`overall_mosdac_check` = {"WARNING": 43}):**
  - `geolocation_availability`: **`43/43`** granules (e.g., `Explicit 2D latitude/longitude arrays are absent, but CF-1.6 Mercator projection metadata (X, Y, Projection_Information) is complete and matches declared sector corners within 0.0 deg.`).
  - `metadata_completeness`: **`30/43`** granules (e.g., `Missing verified metadata keys: ['radiometric_calibration_type']`).
  - `missing_and_invalid_values`: **`27/43`** granules (e.g., `Minor fill-value masking detected (max 0.0327% across channels, 0 NaNs, 0 Infs).`).
- **Temporal Offset Distribution:** `{"-15": 9, "-1": 1, "0": 32, "30": 1}`.
- **Native Image Dimensions:** Height `557–608` px, Width `556–557` px (`20° × 20°` native WGS84 Mercator; zero `224×224` resizing; channels `TIR1_BT,TIR2_BT,WV_BT` in Kelvin `K`).
- **Raw Storage & Remaining 5 GB Budget:** Used **`3,581,048,824` bytes** (`3.581 GB` / `3.3351 GiB`) out of `5,000,000,000` bytes; remaining budget = **`1,418,951,176` bytes** (`1.419 GB` / `1.3215 GiB`).
- **Unresolved Plan Exclusions Preserved:**
  - `ACAD_10` (`bt_row_5643`, `2020_01` `AMPHAN`, `VSCS`, `2020-05-20 12:00:00 UTC`): `AMBIGUOUS_CANDIDATE` — `Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_20MAY2020_1130_L1C_SGP_V01R00.h5', '3DIMG_20MAY2020_1230_L1C_SGP_V01R00.h5']`.
  - `ACAD_31` (`bt_row_4642`, `2016_07` `UNKNOWN`, `D`, `2016-11-04 03:00:00 UTC`): `AMBIGUOUS_CANDIDATE` — `Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_04NOV2016_0230_L1C_SGP_V01R00.h5', '3DIMG_04NOV2016_0330_L1C_SGP_V01R00.h5']`.
