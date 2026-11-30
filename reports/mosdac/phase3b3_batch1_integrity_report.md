# CycloneAI — Phase 3B.3 Batch 1 Data Integrity & Validation Report

**Verification Timestamp:** `2026-11-26 18:02:25 UTC`

## 1. Pre-Existing Baseline Immutability (`8` Original + `12` Phase 3B.1 Files)
- **Baseline Files Audited (Before & After SHA256 + Size):** `20`
- **Unchanged Status:** **`True`** (zero overwrites, zero mutations in `data/raw/mosdac/` and `data/raw/mosdac/phase3b_pilot/`).

## 2. Post-Download Batch 1 Scientific & Structural Checks
- **HDF5 Readability + Non-Zero Size + SHA256:** `15/15` verified.
- **Product Identity (`Satellite_Name`, `Processing_Level=L1C`), Required Channels & LUTs (`IMG_TIR1`/`IMG_TIR1_TEMP`, `IMG_TIR2`/`IMG_TIR2_TEMP`, `IMG_WV`/`IMG_WV_TEMP`), and Catalog Timestamp Agreement:** verified per file.

| Seq | Filename | Sat Verified | Channels+LUTs | Crop Ready | SHA256 Prefix | Status |
|---|---|---|---|---|---|---|
| `ACAD_01` | `3DIMG_18AUG2016_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `1c959d39178326b2...` | `VALIDATED_PASS` |
| `ACAD_02` | `3DIMG_10OCT2018_0600_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `70cc4464a08282e4...` | `VALIDATED_PASS` |
| `ACAD_03` | `3DIMG_10OCT2018_0900_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `e63aded3aded10e4...` | `VALIDATED_PASS` |
| `ACAD_04` | `3DIMG_15NOV2018_1500_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `536afdc51994aef8...` | `VALIDATED_PASS` |
| `ACAD_05` | `3DIMG_29APR2019_2130_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `9ae1f9e31063d281...` | `VALIDATED_PASS` |
| `ACAD_06` | `3DIMG_30APR2019_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `a4aa3737e2c820f6...` | `VALIDATED_PASS` |
| `ACAD_07` | `3DIMG_12JUN2019_1800_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `e841fad35c35f472...` | `VALIDATED_PASS` |
| `ACAD_08` | `3DIMG_04DEC2019_1800_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `0dddb234a93926c0...` | `VALIDATED_PASS` |
| `ACAD_09` | `3DIMG_04DEC2019_0600_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `90bb8bfbdc2ac9a4...` | `VALIDATED_PASS` |
| `ACAD_11` | `3DIMG_26MAY2021_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `0b230a4e7f5a7a78...` | `VALIDATED_PASS` |
| `ACAD_12` | `3DIMG_21MAR2022_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `60f6b1ce6c382ef3...` | `VALIDATED_PASS` |
| `ACAD_13` | `3DIMG_14JUN2023_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `21517cbe790be6bd...` | `VALIDATED_PASS` |
| `ACAD_14` | `3RIMG_08SEP2024_2345_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `c1dff9f45e0a4f5b...` | `VALIDATED_PASS` |
| `ACAD_15` | `3RIMG_26NOV2024_2345_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `75e0aba394a8c7b8...` | `VALIDATED_PASS` |
| `ACAD_16` | `3RIMG_26NOV2025_2345_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `6e63fe5fb490342c...` | `VALIDATED_PASS` |
