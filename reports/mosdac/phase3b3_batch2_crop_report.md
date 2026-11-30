# CycloneAI — Phase 3B.3 Batch 2 Storm-Centred Cropping Report

**Execution Timestamp:** `2026-11-26 18:49:00 UTC`
**Scope:** `12` validated `BATCH_2_RARE_AND_BASIN` HDF5 granules -> native-resolution `20° × 20°` Kelvin crops (`data/processed/mosdac_phase3b3_batch2/crops/`).

## 1. Step 1 Preprocessing Audit & Preserved `WARNING` Documentation
- **Reconciliation, SHA256, Linkage & Timestamp Checks:** **`12 / 12` PASS** (`0` failures).
- **Special Temporal Checks:** `ACAD_27` (`2021-05-24 23:59:00 UTC`, `-1.0m`, `EXACT_OR_NEAR_TARGET`) verified=`True`; `ACAD_28` (`2024-10-24 23:45:00 UTC`, `-15.0m` Policy A, `BRACKETS_TARGET_TIME`) verified=`True`.
- **`overall_mosdac_check=WARNING` Causes Across Batch 2 (Preserved Without Suppression):**
  - `geolocation_availability` (**12/12 files**): Explicit 2D latitude/longitude arrays are absent, but CF-1.6 Mercator projection metadata (X, Y, Projection_Information) is complete and matches declared sector corners within 0.0 deg.
  - `metadata_completeness` (**11/12 files**): Missing verified metadata keys: ['radiometric_calibration_type']
  - `missing_and_invalid_values` (**9/12 files**): Minor fill-value masking detected (max 0.0527% across channels, 0 NaNs, 0 Infs).
- **Protected Asset Immutability:** All **`88`** baseline/Batch 1/Batch 2 raw files, pilot crops, Batch 1 crops, and source ledgers verified unchanged (`True`).

## 2. Batch 2 Crop Ledger Summary ([phase3b3_batch2_crop_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch2_crop_ledger.csv))
- **Succeeded / Failed:** **`12` / `0`** (`SCS=7`, `ESCS+=5`), `north_up_east_right=True`, `all_centres_inside_crop=True`.

| ID | Cyclone (Class) | Sat Obs UTC | Role | IMD Centre (°N, °E) | Centre px (Crop) | Crop Size | Valid % | TIR1 (K) | Status |
|---|---|---|---|---:|---:|---|---:|---|---|
| `ACAD_17` | `2018_13` (`SCS`) | `2018-11-15 12:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(10.8, 81.2)` | `(288, 278)` | `566×557` | `100.00%` | `180.1..300.7` | `CROPPED_AND_QC_PASS` |
| `ACAD_18` | `2019_02` (`ESCS+`) | `2019-04-30 12:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(13.3, 84.7)` | `(291, 277)` | `571×556` | `100.00%` | `180.1..309.9` | `CROPPED_AND_QC_PASS` |
| `ACAD_19` | `2019_02` (`ESCS+`) | `2019-05-03 00:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(19.1, 85.5)` | `(303, 278)` | `589×556` | `100.00%` | `180.1..326.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_20` | `2019_03` (`SCS`) | `2019-06-16 00:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(20.7, 65.5)` | `(307, 278)` | `595×557` | `100.00%` | `180.1..300.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_21` | `2019_07` (`ESCS+`) | `2019-10-27 15:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(17.5, 66.5)` | `(300, 278)` | `584×557` | `100.00%` | `180.1..297.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_22` | `2019_07` (`SCS`) | `2019-10-30 15:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(18.9, 61.2)` | `(303, 277)` | `589×556` | `100.00%` | `180.1..296.2` | `CROPPED_AND_QC_PASS` |
| `ACAD_23` | `2020_01` (`ESCS+`) | `2020-05-17 21:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(12.9, 86.4)` | `(290, 278)` | `570×557` | `100.00%` | `180.1..298.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_24` | `2020_01` (`ESCS+`) | `2020-05-18 12:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(14.0, 86.3)` | `(292, 278)` | `573×557` | `100.00%` | `180.1..305.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_25` | `2020_03` (`SCS`) | `2020-06-03 00:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(17.3, 72.1)` | `(299, 278)` | `583×557` | `100.00%` | `180.1..298.5` | `CROPPED_AND_QC_PASS` |
| `ACAD_26` | `2020_03` (`SCS`) | `2020-06-03 06:00:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(18.1, 72.8)` | `(301, 277)` | `586×556` | `100.00%` | `180.1..321.6` | `CROPPED_AND_QC_PASS` |
| `ACAD_27` | `2021_03` (`SCS`) | `2021-05-24 23:59:00 UTC` | `EXACT_OR_NEAR_TARGET` | `(18.0, 88.6)` | `(301, 278)` | `586×557` | `100.00%` | `180.1..294.4` | `CROPPED_AND_QC_PASS` |
| `ACAD_28` | `2024_11` (`SCS`) | `2024-10-24 23:45:00 UTC` | `BRACKETS_TARGET_TIME` | `(21.0, 86.8)` | `(308, 278)` | `597×557` | `100.00%` | `181.6..297.9` | `CROPPED_AND_QC_PASS` |
