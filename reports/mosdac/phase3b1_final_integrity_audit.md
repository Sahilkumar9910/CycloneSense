# Phase 3B.1 — Final Reproducibility & Integrity Audit Report

- **Generated (UTC):** 2026-11-28 16:17:32 UTC
- **Audit Script:** `src/data/verify_phase3b1_integrity.py` (strictly read-only on raw HDF5s & NPZ crops)

## 1. Check 1 — Independent LUT Calibration Verification (`36 / 36` Checks PASS)
- Verified all **`12` HDF5 granules × `3` thermal/WV channels (`36` pairs)** in `reports/mosdac/phase3b1_calibration_verification.csv`.
- Raw HDF5 datasets (`IMG_TIR1`, `IMG_TIR2`, `IMG_WV`, `uint16`, `_FillValue=1023`) mapped cleanly through 1024-entry `float32` Kelvin LUTs (`IMG_*_TEMP`, `units=K`, `lut_fill=999.0`).
- **`max_abs_diff_k` across all 36 checks:** **`0.00000000 K`** (`mask_parity_ok=True` on `36/36`, `float32` Kelvin range `179.69 K` to `313.25 K`).
- **Double Calibration Detected:** **`False` (`0 / 36`)**.

## 2. Check 2 — Geolocation & Visual QC Alignment (`12 / 12` Checks PASS)
- Verified CF-1.6 WGS84 Mercator (`lon_0=75E`) geolocation across all `12` granules in `reports/mosdac/phase3b1_geolocation_verification.csv`.
- **Max Corner Discrepancy:** **`0.000000 deg`** (`< 0.01 deg` threshold).
- **Nearest Storm-Center Pixel Alignment:** max `0.016199 deg` (lat) / `0.017674 deg` (lon); `imd_center_inside_crop=True` on **`12/12`** crops.
- **Visual QC Marker Agreement:** `viz_center_max_diff_km` `= 0.000000 km` across all `12` QC plots.
- **Crop Completeness:** `crop_height_px` `565–600`, `crop_width_px` `556–557`, `channel_shapes_consistent=True` on `12/12`, `valid_pct = 100.0%` on `12/12`.

## 3. Check 3 — INSAT-3DR Temporal Separation (`4 / 4` Pairs Preserved Separately)
- Confirmed all 4 `INSAT-3DR` systems (`2024_09`, `2024_11`, `2025_12`, `2025_15`) retain distinct `earlier_minus15` (`-15.0 min`) and `later_plus15` (`+15.0 min`) source `.h5` filenames, distinct `.npz` crop files, distinct `pilot_crops_metadata.csv` rows, and distinct `phase3b1_download_log.csv` rows.
- Physical scan windows vs. nominal granule timestamps are preserved separately: `-15m` granules physically scan **`T0 - ~14.4 min` to `T0 + ~12.5 min`** (bracketing `T0`, **not** strictly pre-`T0`), whereas `+15m` granules scan **`T0 + ~15.6 min` to `T0 + ~42.5 min`** (strictly post-`T0`).

## 4. Check 4 — Original 8-File Pilot Integrity (`8/8` NPZ SHA-256 & `8/8` HDF5 Size PASS)

### Original 8 Pilot NPZ Crops (`EXPECTED_PILOT_NPZ_SHA16` Baseline)
| NPZ Crop | Expected SHA-256[:16] | Actual SHA-256[:16] | Size (bytes) | Status |
|---|---|---|---|---|
| `2023_03_20230606_000000_INSAT3D_20x20.npz` | `84940e82810183aa` | `84940e82810183aa` | `941475` | **PASS** |
| `2023_03_20230611_000000_INSAT3D_20x20.npz` | `cb859548e6e8a6cf` | `cb859548e6e8a6cf` | `975463` | **PASS** |
| `2023_03_20230612_030000_INSAT3D_20x20.npz` | `d3e9f393a59ef8d3` | `d3e9f393a59ef8d3` | `925753` | **PASS** |
| `2023_03_20230619_000000_INSAT3D_20x20.npz` | `575b2352f82f4895` | `575b2352f82f4895` | `1007055` | **PASS** |
| `2025_02_20250529_001500_INSAT3DR_20x20.npz` | `74aee436aa4c0924` | `74aee436aa4c0924` | `1033307` | **PASS** |
| `2025_02_20250529_031500_INSAT3DR_20x20.npz` | `bd5c5ee17c9eda0d` | `bd5c5ee17c9eda0d` | `1089415` | **PASS** |
| `2025_02_20250529_181500_INSAT3DR_20x20.npz` | `f870365544592822` | `f870365544592822` | `1077784` | **PASS** |
| `2025_02_20250530_061500_INSAT3DR_20x20.npz` | `15268a697bfded75` | `15268a697bfded75` | `1156254` | **PASS** |

### Original 8 Pilot HDF5 Files (`mosdac_file_inventory.csv` Size Baseline + Current SHA-256)
| HDF5 File | Expected Bytes | Actual Bytes | Actual SHA-256[:16] | Status |
|---|---|---|---|---|
| `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5` | `61877118` | `61877118` | `5f0ee4f28d06592b` | **PASS** |
| `3DIMG_11JUN2023_0000_L1C_SGP_V01R00_B346.h5` | `61441732` | `61441732` | `2b6a0540ba19b261` | **PASS** |
| `3DIMG_12JUN2023_0300_L1C_SGP_V01R00_B346.h5` | `66900871` | `66900871` | `c5416f56cc12bbce` | **PASS** |
| `3DIMG_19JUN2023_0000_L1C_SGP_V01R00_B346.h5` | `61768593` | `61768593` | `caf0b8f74ff4bc0c` | **PASS** |
| `3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5` | `61708237` | `61708237` | `ee472943d5f52fc6` | **PASS** |
| `3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5` | `66766866` | `66766866` | `dadaffacae950b69` | **PASS** |
| `3RIMG_29MAY2025_1815_L1C_SGP_V01R00_B346.h5` | `60352185` | `60352185` | `77e25e1eb5c96033` | **PASS** |
| `3RIMG_30MAY2025_0615_L1C_SGP_V01R00_B346.h5` | `70936103` | `70936103` | `4ed79b5e6d29e060` | **PASS** |

## 5. Preserved Warnings & Project Boundaries
- All `12` Phase 3B.1 HDF5 validations legitimately retain `WARNING` status (CF-1.6 derived geolocation without 2D lat/lon grids + minor sector-edge fill pixels `<= 1%`), with `0` `FAIL` statuses.
- Unverified physical limitation preserved: L1C SGP files lack per-latitude scan-line timestamps inside the ~26.9 min sector scan.
- Boundaries honored: `0` extra granules downloaded beyond the 12-file pilot, `0` ERA5 downloads, `0` model training, `2023_09 MICHAUNG` unresolved, original 825-row baseline manifest (`815` `AVAILABILITY_NOT_CHECKED`) untouched.
