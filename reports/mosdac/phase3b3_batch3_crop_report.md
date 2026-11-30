# CycloneAI — Phase 3B.3 Batch 3 Storm-Centred Cropping Report

**Execution Timestamp:** `2026-11-26 19:22:33 UTC`
**Scope:** `16` validated `BATCH_3_CYCLONE_DIVERSITY` HDF5 granules -> native-resolution `20° × 20°` Kelvin crops (`data/processed/mosdac_phase3b3_batch3/crops/`).
**Temporal Convention:** `offset_minutes = satellite_observation_time - IMD_target_time` (`-15.0 min` for `INSAT-3DR` Policy A).

## 1. Step 1 Preprocessing Audit & Preserved `WARNING` Documentation
- **Reconciliation, SHA256, Linkage, Offset & Timestamp Checks:** **`16 / 16` PASS** (`0` failures).
- **`overall_mosdac_check=WARNING` Causes Across Batch 3 (Retained Without Suppression):**
  - `geolocation_availability` (**16/16 files**): Explicit 2D latitude/longitude arrays are absent, but CF-1.6 Mercator projection metadata (X, Y, Projection_Information) is complete and matches declared sector corners within 0.0 deg.
  - `metadata_completeness` (**8/16 files**): Missing verified metadata keys: ['radiometric_calibration_type']
  - `missing_and_invalid_values` (**7/16 files**): Minor fill-value masking detected (max 0.0310% across channels, 0 NaNs, 0 Infs).
- **Protected Asset Immutability:** All **`119`** baseline/B1/B2/B3 raw HDF5s, B1/B2/pilot crops, and source/download ledgers verified unchanged (`True`).

## 2. Batch 3 Crop Ledger Summary ([phase3b3_batch3_crop_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch3_crop_ledger.csv))
- **Succeeded / Failed:** **`16` / `0`** (`D=9`, `CS=7`), `north_up_east_right=True`, `all_centres_inside_crop=True`.

| ID | Cyclone (Class) | Sat Obs UTC | Offset | Centre (°N, °E) | Centre px | Size (px) | Valid % | TIR1 (K) | Status |
|---|---|---|---:|---:|---:|---|---:|---|---|
| `ACAD_29` | `2016_01 ROANU` (`CS`) | `2016-05-19 06:00:00 UTC` | `+0m` | `(15.6, 81.6)` | `(295, 278)` | `577×557` | `100.00%` | `180.1..326.6` | `CROPPED_AND_QC_PASS` |
| `ACAD_30` | `2016_02 UNKNOWN` (`D`) | `2016-06-28 00:00:00 UTC` | `+0m` | `(21.8, 64.0)` | `(310, 277)` | `600×556` | `100.00%` | `195.8..301.3` | `CROPPED_AND_QC_PASS` |
| `ACAD_32` | `2018_05 UNKNOWN` (`D`) | `2018-06-10 12:00:00 UTC` | `+0m` | `(22.7, 91.4)` | `(312, 278)` | `604×557` | `100.00%` | `180.1..297.7` | `CROPPED_AND_QC_PASS` |
| `ACAD_33` | `2018_07 UNKNOWN` (`D`) | `2018-08-07 12:00:00 UTC` | `+0m` | `(21.5, 87.0)` | `(309, 277)` | `598×556` | `100.00%` | `180.1..294.7` | `CROPPED_AND_QC_PASS` |
| `ACAD_34` | `2019_10 PAWAN` (`CS`) | `2019-12-05 00:00:00 UTC` | `+0m` | `(9.2, 56.4)` | `(285, 278)` | `563×557` | `100.00%` | `180.1..297.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_35` | `2021_08 UNKNOWN` (`D`) | `2021-11-10 12:00:00 UTC` | `+0m` | `(10.6, 83.4)` | `(287, 278)` | `566×557` | `100.00%` | `180.1..295.6` | `CROPPED_AND_QC_PASS` |
| `ACAD_36` | `2022_05 UNKNOWN` (`D`) | `2022-07-16 03:00:00 UTC` | `+0m` | `(21.6, 69.0)` | `(309, 278)` | `599×556` | `100.00%` | `180.1..303.4` | `CROPPED_AND_QC_PASS` |
| `ACAD_37` | `2022_09 UNKNOWN` (`D`) | `2022-08-21 00:00:00 UTC` | `+0m` | `(23.7, 82.2)` | `(315, 278)` | `608×557` | `100.00%` | `180.1..295.2` | `CROPPED_AND_QC_PASS` |
| `ACAD_38` | `2022_11 Sitrang` (`CS`) | `2022-10-24 00:00:00 UTC` | `+0m` | `(18.0, 88.6)` | `(301, 278)` | `586×557` | `100.00%` | `180.1..295.3` | `CROPPED_AND_QC_PASS` |
| `ACAD_39` | `2023_04 UNKNOWN` (`D`) | `2023-08-02 12:00:00 UTC` | `+0m` | `(23.3, 85.1)` | `(314, 278)` | `607×556` | `100.00%` | `180.1..296.9` | `CROPPED_AND_QC_PASS` |
| `ACAD_40` | `2023_08 MIDHILI` (`CS`) | `2023-11-17 00:00:00 UTC` | `+0m` | `(20.1, 88.5)` | `(306, 278)` | `593×557` | `100.00%` | `180.1..296.5` | `CROPPED_AND_QC_PASS` |
| `ACAD_41` | `2024_12 Fengal` (`CS`) | `2024-11-29 23:45:00 UTC` | `-15m` | `(12.2, 81.2)` | `(289, 278)` | `569×557` | `100.00%` | `179.9..298.4` | `CROPPED_AND_QC_PASS` |
| `ACAD_42` | `2024_13 UNKNOWN` (`D`) | `2024-12-20 11:45:00 UTC` | `-15m` | `(13.7, 83.5)` | `(292, 278)` | `572×557` | `100.00%` | `179.9..299.5` | `CROPPED_AND_QC_PASS` |
| `ACAD_43` | `2025_09 UNKNOWN` (`D`) | `2025-09-27 02:45:00 UTC` | `-15m` | `(19.3, 84.2)` | `(304, 278)` | `590×556` | `100.00%` | `179.9..303.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_44` | `2025_14 SENYAR` (`CS`) | `2025-11-26 05:45:00 UTC` | `-15m` | `(4.7, 97.8)` | `(280, 278)` | `557×557` | `100.00%` | `179.9..298.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_45` | `2025_15 Ditwah` (`CS`) | `2025-11-28 14:45:00 UTC` | `-15m` | `(8.8, 80.8)` | `(285, 278)` | `563×557` | `100.00%` | `184.9..298.9` | `CROPPED_AND_QC_PASS` |
