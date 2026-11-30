# CycloneAI — Phase 3B.3 Batch 2 Integrity & Validation Report

**Verification Timestamp:** `2026-11-26 18:26:31 UTC`

## 1. Protected Baseline Preservation
- **Files Audited (20 pre-existing pilots + 15 Batch 1 HDF5s + 3 protected CSVs = `38`):** **`True`** byte-for-byte unchanged.

## 2. Batch 2 HDF5 Structure, LUT, Timestamp & SHA256 Verification
- **Validated Pass:** **`12 / 12`** (verified `Satellite_Name`, `Processing_Level=L1C`, `IMG_TIR1/TIR2/WV`, `IMG_*_TEMP` LUTs in Kelvin, nominal UTC match, and crop feasibility).

| Seq | Filename | Sat Verified | Channels+LUTs | Crop Ready | SHA256 Prefix | Status |
|---|---|---|---|---|---|---|
| `ACAD_17` | `3DIMG_15NOV2018_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `7ed2d723dc2ca19c...` | `VALIDATED_PASS` |
| `ACAD_18` | `3DIMG_30APR2019_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `e4a4e857021b764c...` | `VALIDATED_PASS` |
| `ACAD_19` | `3DIMG_03MAY2019_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `a1ce7221921aafaa...` | `VALIDATED_PASS` |
| `ACAD_20` | `3DIMG_16JUN2019_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `dcf252479378c1a6...` | `VALIDATED_PASS` |
| `ACAD_21` | `3DIMG_27OCT2019_1500_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `97b324f91de9c031...` | `VALIDATED_PASS` |
| `ACAD_22` | `3DIMG_30OCT2019_1500_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `ef2dc2d4e22cdd78...` | `VALIDATED_PASS` |
| `ACAD_23` | `3DIMG_17MAY2020_2100_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `e54de084c967e8ff...` | `VALIDATED_PASS` |
| `ACAD_24` | `3DIMG_18MAY2020_1200_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `8891f7a72395cbbc...` | `VALIDATED_PASS` |
| `ACAD_25` | `3DIMG_03JUN2020_0000_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `cac27c90e6d37d05...` | `VALIDATED_PASS` |
| `ACAD_26` | `3DIMG_03JUN2020_0600_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `93a809a0ba5a68ed...` | `VALIDATED_PASS` |
| `ACAD_27` | `3DIMG_24MAY2021_2359_L1C_SGP_V01R00.h5` | `INSAT-3D` | `True` | `True` | `0060457591c27fad...` | `VALIDATED_PASS` |
| `ACAD_28` | `3RIMG_24OCT2024_2345_L1C_SGP_V01R00.h5` | `INSAT-3DR` | `True` | `True` | `5658d716d465d898...` | `VALIDATED_PASS` |
