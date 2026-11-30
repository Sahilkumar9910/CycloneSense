# CycloneAI — Phase 3B.3 Batch 1 Storm-Centred Cropping Report

**Execution Timestamp:** `2026-11-26 18:17:47 UTC`
**Scope:** `15` validated `BATCH_1_MISSING_CLASSES` HDF5 granules (`data/raw/mosdac/phase3b3_batch1/`) -> native-resolution `20° × 20°` calibrated Kelvin crops (`data/processed/mosdac_phase3b3_batch1/crops/`).
**Exclusions & Boundaries:** `ACAD_10` (`bt_row_5643`) excluded (`AMBIGUOUS_CANDIDATE`); zero downloads, zero `224 × 224` resizing, zero model training, and zero Batch 2/3 acquisition.

## 1. Step 1 Preprocessing Audit & Meaning of `overall_mosdac_check=WARNING`
- **Ledger, SHA256, Linkage & Timestamp Reconciliation:** **`15 / 15` PASS** (`0` failures).
- **Why Batch 1 Download Validation Reported `overall_mosdac_check=WARNING` (Preserved As-Is Without Silencing):**
  - `geolocation_availability` (**15/15 files**): Explicit 2D latitude/longitude arrays are absent, but CF-1.6 Mercator projection metadata (X, Y, Projection_Information) is complete and matches declared sector corners within 0.0 deg.
  - `metadata_completeness` (**11/15 files**): Missing verified metadata keys: ['radiometric_calibration_type']
  - `missing_and_invalid_values` (**11/15 files**): Minor fill-value masking detected (max 0.0327% across channels, 0 NaNs, 0 Infs).
- **Protected Asset Immutability:** All **`59`** baseline raw HDF5s (`8` original + `12` Phase 3B.1 + `15` Batch 1), pilot NPZ crops (`20`), baseline manifest, academic selection CSV, and Batch 1 download ledger/SHA256 verified byte-for-byte unchanged (`True`).

## 2. Batch 1 Native `20° × 20°` Kelvin Crop Ledger ([phase3b3_batch1_crop_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch1_crop_ledger.csv))
- **Succeeded / Failed:** **`15` / `0`** (`VSCS=8`, `DD=7`)
- **Channel Order & Units:** `TIR1_BT, TIR2_BT, WV_BT` in Kelvin (`K`); features strictly omit label, wind speed, and central pressure.

| ID | Cyclone (Class) | Sat Obs UTC | IMD Centre (°N, °E) | Centre px (Crop) | Crop Size (px) | Bounds (Lat / Lon) | Valid % | TIR1 (K) | Status |
|---|---|---|---:|---:|---:|---|---:|---|---|
| `ACAD_01` | `2016_05` (`DD`) | `2016-08-18 00:00:00 UTC` | `(23.7, 85.7)` | `(315, 278)` | `608×557` | `13.72334..33.6704 / 75.70075..95.68115` | `100.00%` | `184.7..296.4` | `CROPPED_AND_QC_PASS` |
| `ACAD_02` | `2018_12` (`VSCS`) | `2018-10-10 06:00:00 UTC` | `(17.0, 85.6)` | `(298, 277)` | `582×556` | `7.00185..26.97311 / 75.62888..95.57334` | `100.00%` | `180.1..313.1` | `CROPPED_AND_QC_PASS` |
| `ACAD_03` | `2018_12` (`VSCS`) | `2018-10-10 09:00:00 UTC` | `(17.3, 85.4)` | `(299, 278)` | `583×557` | `7.32492..27.29467 / 75.41326..95.39366` | `100.00%` | `180.1..312.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_04` | `2018_13` (`VSCS`) | `2018-11-15 15:00:00 UTC` | `(10.6, 80.7)` | `(287, 278)` | `566×557` | `0.61511..20.59437 / 70.70565..90.68605` | `100.00%` | `180.1..300.5` | `CROPPED_AND_QC_PASS` |
| `ACAD_05` | `2019_02` (`VSCS`) | `2019-04-29 21:30:00 UTC` | `(11.1, 86.5)` | `(287, 278)` | `566×556` | `1.12161..21.06742 / 76.52728..96.47174` | `100.00%` | `180.1..300.9` | `CROPPED_AND_QC_PASS` |
| `ACAD_06` | `2019_02` (`VSCS`) | `2019-04-30 00:00:00 UTC` | `(11.7, 86.5)` | `(288, 278)` | `568×556` | `1.70037..21.6734 / 76.52728..96.47174` | `100.00%` | `180.1..299.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_07` | `2019_03` (`VSCS`) | `2019-06-12 18:00:00 UTC` | `(19.7, 69.7)` | `(304, 278)` | `591×557` | `9.7219..29.67599 / 59.70925..79.68964` | `100.00%` | `180.1..304.9` | `CROPPED_AND_QC_PASS` |
| `ACAD_08` | `2019_10` (`DD`) | `2019-12-04 18:00:00 UTC` | `(8.5, 56.7)` | `(284, 278)` | `562×557` | `-1.48335..18.48191 / 46.70042..66.68082` | `100.00%` | `180.1..298.7` | `CROPPED_AND_QC_PASS` |
| `ACAD_09` | `2019_11` (`DD`) | `2019-12-04 06:00:00 UTC` | `(14.9, 69.1)` | `(294, 277)` | `576×556` | `4.91482..24.89339 / 59.13427..79.07873` | `100.00%` | `180.1..303.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_11` | `2021_03` (`VSCS`) | `2021-05-26 00:00:00 UTC` | `(20.8, 87.3)` | `(308, 278)` | `596×557` | `10.82534..30.79942 / 77.31787..97.29827` | `100.00%` | `180.1..297.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_12` | `2022_02` (`DD`) | `2022-03-21 00:00:00 UTC` | `(11.9, 93.7)` | `(289, 278)` | `568×557` | `1.91736..21.87482 / 83.71447..103.69487` | `100.00%` | `180.1..300.3` | `CROPPED_AND_QC_PASS` |
| `ACAD_13` | `2023_03` (`VSCS`) | `2023-06-14 12:00:00 UTC` | `(22.0, 66.7)` | `(310, 278)` | `600×556` | `12.03085..31.97105 / 56.72656..76.67102` | `100.00%` | `180.1..320.8` | `CROPPED_AND_QC_PASS` |
| `ACAD_14` | `2024_06` (`DD`) | `2024-09-08 23:45:00 UTC` | `(19.3, 86.2)` | `(304, 278)` | `590×557` | `9.32944..29.29865 / 76.20385..96.18425` | `100.00%` | `179.9..293.3` | `CROPPED_AND_QC_PASS` |
| `ACAD_15` | `2024_12` (`DD`) | `2024-11-26 23:45:00 UTC` | `(8.2, 82.4)` | `(284, 277)` | `561×556` | `-1.7727..18.17298 / 72.43058..92.37504` | `100.00%` | `179.9..298.0` | `CROPPED_AND_QC_PASS` |
| `ACAD_16` | `2025_14` (`DD`) | `2025-11-26 23:45:00 UTC` | `(3.7, 99.2)` | `(280, 278)` | `557×557` | `-6.28311..13.6882 / 89.21268..109.19307` | `100.00%` | `179.9..295.5` | `CROPPED_AND_QC_PASS` |
