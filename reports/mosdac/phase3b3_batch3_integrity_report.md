# CycloneAI — Phase 3B.3 Batch 3 Integrity & Validation Report

**Verification Timestamp:** `2026-11-26 18:59:30 UTC`

## 1. Prior Baseline, Batch 1 & Batch 2 Preservation
- **Protected Assets Audited (`100` files: pilots, B1/B2 HDF5s, 27 NPZ crops, protected CSVs):** **`True`** byte-for-byte unchanged.

## 2. Batch 3 HDF5 Readability, LUT Calibration Feasibility, Timestamp & SHA256
- **Validated Pass:** **`16 / 16`** (verified `Satellite_Name`, `Processing_Level=L1C`, `IMG_TIR1/TIR2/WV`, `IMG_*_TEMP` LUTs in Kelvin, nominal UTC match, SHA256).

| Seq | Filename | Sat Verified | Channels+LUTs | Crop Ready | SHA256 Prefix | Status |
|---|---|---|---|---|---|---|
| `ACAD_29` | `3DIMG_19MAY2016_0600_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `53900929dced2c4c...` | `VALIDATED_PASS` |
| `ACAD_30` | `3DIMG_28JUN2016_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `6b9e0d2331657365...` | `VALIDATED_PASS` |
| `ACAD_32` | `3DIMG_10JUN2018_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `24113a2eac11fe4b...` | `VALIDATED_PASS` |
| `ACAD_33` | `3DIMG_07AUG2018_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `00055d89a2106679...` | `VALIDATED_PASS` |
| `ACAD_34` | `3DIMG_05DEC2019_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `c77090aab29b999b...` | `VALIDATED_PASS` |
| `ACAD_35` | `3DIMG_10NOV2021_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `841b6056e3c786e8...` | `VALIDATED_PASS` |
| `ACAD_36` | `3DIMG_16JUL2022_0300_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `4ca95b4a5877c7a1...` | `VALIDATED_PASS` |
| `ACAD_37` | `3DIMG_21AUG2022_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `a285a6fdba93886d...` | `VALIDATED_PASS` |
| `ACAD_38` | `3DIMG_24OCT2022_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `0b73456ad861b83d...` | `VALIDATED_PASS` |
| `ACAD_39` | `3DIMG_02AUG2023_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `2eb3e56e105004da...` | `VALIDATED_PASS` |
| `ACAD_40` | `3DIMG_17NOV2023_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `972a3f8792603495...` | `VALIDATED_PASS` |
| `ACAD_41` | `3RIMG_29NOV2024_2345_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `3a212eff9a876d33...` | `VALIDATED_PASS` |
| `ACAD_42` | `3RIMG_20DEC2024_1145_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `03d8b44ce713b97c...` | `VALIDATED_PASS` |
| `ACAD_43` | `3RIMG_27SEP2025_0245_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `2b09acba02a7d106...` | `VALIDATED_PASS` |
| `ACAD_44` | `3RIMG_26NOV2025_0545_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `0757c67f20a8fc13...` | `VALIDATED_PASS` |
| `ACAD_45` | `3RIMG_28NOV2025_1445_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `c9a2a16cb76cbcff...` | `VALIDATED_PASS` |
