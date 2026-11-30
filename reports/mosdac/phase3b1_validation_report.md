# CycloneAI — Phase 3B.1 HDF5 Validation Report

- **Generated (UTC):** 2026-11-26 13:55:10 UTC
- **Raw Directory:** `data/raw/mosdac/phase3b_pilot`
- **Manifest:** `data/interim/mosdac_phase3b1_manifest.csv`
- **Discovered HDF5 Files:** `12`
- **Manifest Targets Covered:** `8 / 8` (`pilot_complete=True`)
- **File Validation Outcomes:** `PASS=0`, `WARNING=12`, `FAIL=0`

## Per-File Validation & Metadata Verification

| Filename | Queue ID | Cyclone | Status | Nominal UTC | Scan Start -> End UTC | Dur (min) | Corner Err | Crop Feasible |
|---|---|---|---|---|---|---|---|---|
| `3DIMG_17MAY2021_0000_L1C_SGP_V01R00.h5` | `P3B1_03` | `2021_02` (Tauktae) | **WARNING** | 2021-05-17 00:00:00 UTC | 2021-05-17 00:00:00 UTC -> 2021-05-17 00:26:50 UTC | 26.83 | `0.0` deg | `True` |
| `3DIMG_17NOV2023_0900_L1C_SGP_V01R00.h5` | `P3B1_04` | `2023_08` (MIDHILI) | **WARNING** | 2023-11-17 09:00:00 UTC | 2023-11-17 09:00:03 UTC -> 2023-11-17 09:26:54 UTC | 26.85 | `0.0` deg | `True` |
| `3DIMG_19MAY2016_1200_L1C_SGP_V01R00.h5` | `P3B1_01` | `2016_01` (ROANU) | **WARNING** | 2016-05-19 12:00:00 UTC | 2016-05-19 12:00:05 UTC -> 2016-05-19 12:26:55 UTC | 26.83 | `0.0` deg | `True` |
| `3DIMG_27OCT2019_1200_L1C_SGP_V01R00.h5` | `P3B1_02` | `2019_07` (KYAAR) | **WARNING** | 2019-10-27 12:00:00 UTC | 2019-10-27 12:00:11 UTC -> 2019-10-27 12:27:02 UTC | 26.85 | `0.0` deg | `True` |
| `3RIMG_13OCT2024_1145_L1C_SGP_V01R00.h5` | `P3B1_05` | `2024_09` (UNKNOWN) | **WARNING** | 2024-10-13 11:45:00 UTC | 2024-10-13 11:45:33 UTC -> 2024-10-13 12:12:27 UTC | 26.9 | `0.0` deg | `True` |
| `3RIMG_13OCT2024_1215_L1C_SGP_V01R00.h5` | `P3B1_06` | `2024_09` (UNKNOWN) | **WARNING** | 2024-10-13 12:15:00 UTC | 2024-10-13 12:15:33 UTC -> 2024-10-13 12:42:27 UTC | 26.9 | `0.0` deg | `True` |
| `3RIMG_23OCT2024_2345_L1C_SGP_V01R00.h5` | `P3B1_07` | `2024_11` (DANA) | **WARNING** | 2024-10-23 23:45:00 UTC | 2024-10-23 23:45:33 UTC -> 2024-10-24 00:12:27 UTC | 26.9 | `0.0` deg | `True` |
| `3RIMG_24OCT2024_0015_L1C_SGP_V01R00.h5` | `P3B1_08` | `2024_11` (DANA) | **WARNING** | 2024-10-24 00:15:00 UTC | 2024-10-24 00:15:33 UTC -> 2024-10-24 00:42:26 UTC | 26.88 | `0.0` deg | `True` |
| `3RIMG_26OCT2025_1145_L1C_SGP_V01R00.h5` | `P3B1_09` | `2025_12` (UNKNOWN) | **WARNING** | 2025-10-26 11:45:00 UTC | 2025-10-26 11:45:36 UTC -> 2025-10-26 12:12:30 UTC | 26.9 | `0.0` deg | `True` |
| `3RIMG_26OCT2025_1215_L1C_SGP_V01R00.h5` | `P3B1_10` | `2025_12` (UNKNOWN) | **WARNING** | 2025-10-26 12:15:00 UTC | 2025-10-26 12:15:36 UTC -> 2025-10-26 12:42:29 UTC | 26.88 | `0.0` deg | `True` |
| `3RIMG_29NOV2025_1145_L1C_SGP_V01R00.h5` | `P3B1_11` | `2025_15` (Ditwah) | **WARNING** | 2025-11-29 11:45:00 UTC | 2025-11-29 11:45:38 UTC -> 2025-11-29 12:12:32 UTC | 26.9 | `0.0` deg | `True` |
| `3RIMG_29NOV2025_1215_L1C_SGP_V01R00.h5` | `P3B1_12` | `2025_15` (Ditwah) | **WARNING** | 2025-11-29 12:15:00 UTC | 2025-11-29 12:15:39 UTC -> 2025-11-29 12:42:32 UTC | 26.88 | `0.0` deg | `True` |

## Key Technical Notes
- Every full archive HDF5 file uses 10-bit `uint16` `IMG_TIR1`, `IMG_TIR2`, `IMG_WV` (`_FillValue=1023`, `[1, 3207, 3062]`) paired with 1024-entry `float32` Kelvin LUTs (`IMG_*_TEMP`, `units=K`).
- Files marked `WARNING` reflect CF-1.6 derived geolocation (no explicit 2D lat/lon grids; exact Mercator inverse verified at `< 0.01 deg` corner error) and/or minor sector-edge fill pixels (`<= 1%`), with zero HDF5 structural/timestamp/channel failures.
