# MOSDAC Pilot Batch Validation Report

- **Generated (UTC):** 2026-11-26 05:57:36 UTC
- **Raw Satellite Directory:** `data/raw/mosdac`
- **Pilot Manifest:** `data/interim/mosdac_pilot_manifest.csv`
- **Inventory CSV:** `reports/mosdac/mosdac_file_inventory.csv` (`8` total records)
- **Discovered HDF5 Files:** `8`
- **Pilot Completeness:** **`8 / 8`** validated (`0` missing, `0` failed) — **Pilot Complete: `True`**

## 1. Discovered File Validation Results

| Filename | Status | Matched Cyclone | Nominal UTC | Scan Window (UTC) | Scan Duration | Channels | Crop Ready |
|---|---|---|---|---|---|---|---|
| `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2023_03 (BIPARJOY) | 2023-06-06 00:00:00 UTC | 2023-06-06 00:00:07 UTC -> 2023-06-06 00:26:58 UTC | 26.85 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3DIMG_11JUN2023_0000_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2023_03 (BIPARJOY) | 2023-06-11 00:00:00 UTC | 2023-06-11 00:00:06 UTC -> 2023-06-11 00:26:56 UTC | 26.83 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3DIMG_12JUN2023_0300_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2023_03 (BIPARJOY) | 2023-06-12 03:00:00 UTC | 2023-06-12 03:00:06 UTC -> 2023-06-12 03:26:57 UTC | 26.85 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3DIMG_19JUN2023_0000_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2023_03 (BIPARJOY) | 2023-06-19 00:00:00 UTC | 2023-06-19 00:00:02 UTC -> 2023-06-19 00:26:52 UTC | 26.83 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2025_02 (UNKNOWN) | 2025-05-29 00:15:00 UTC | 2025-05-29 00:15:35 UTC -> 2025-05-29 00:42:29 UTC | 26.9 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2025_02 (UNKNOWN) | 2025-05-29 03:15:00 UTC | 2025-05-29 03:15:35 UTC -> 2025-05-29 03:42:28 UTC | 26.88 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3RIMG_29MAY2025_1815_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2025_02 (UNKNOWN) | 2025-05-29 18:15:00 UTC | 2025-05-29 18:15:35 UTC -> 2025-05-29 18:42:29 UTC | 26.9 min | TIR1_BT, TIR2_BT, WV_BT | `True` |
| `3RIMG_30MAY2025_0615_L1C_SGP_V01R00_B346.h5` | **WARNING** | 2025_02 (UNKNOWN) | 2025-05-30 06:15:00 UTC | 2025-05-30 06:15:35 UTC -> 2025-05-30 06:42:29 UTC | 26.9 min | TIR1_BT, TIR2_BT, WV_BT | `True` |

## 2. Scan Duration & Matching Methodology Note
- Nominal timestamp matching continues to use the documented **`±30`-minute** tolerance against `imd_timestamp`.
- Physical satellite scans span finite durations (e.g., `~26.85 min` from `00:00:07` to `00:26:58 UTC` on `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`). Nominal timestamp and physical scan window are recorded separately for future spatial-temporal alignment.

## 3. Pilot Manifest Coverage (8 Target Observations)

| Cyclone ID | Name | IMD Target UTC | Lat / Lon | Stage | Pilot Status | Matched File(s) |
|---|---|---|---|---|---|---|
| `2023_03` | BIPARJOY | 2023-06-06 00:00:00 UTC | 11.3°N, 66.0°E | D | **VALIDATED** | `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2023_03` | BIPARJOY | 2023-06-11 00:00:00 UTC | 17.9°N, 67.4°E | ESCS | **VALIDATED** | `3DIMG_11JUN2023_0000_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2023_03` | BIPARJOY | 2023-06-12 03:00:00 UTC | 19.4°N, 67.7°E | ESCS | **VALIDATED** | `3DIMG_12JUN2023_0300_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2023_03` | BIPARJOY | 2023-06-19 00:00:00 UTC | 26.3°N, 76.0°E | D | **VALIDATED** | `3DIMG_19JUN2023_0000_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2025_02` | UNKNOWN | 2025-05-29 00:00:00 UTC | 20.8°N, 88.3°E | D | **VALIDATED** | `3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2025_02` | UNKNOWN | 2025-05-29 03:00:00 UTC | 21.3°N, 88.3°E | DD | **VALIDATED** | `3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2025_02` | UNKNOWN | 2025-05-29 18:00:00 UTC | 23.0°N, 89.2°E | DD | **VALIDATED** | `3RIMG_29MAY2025_1815_L1C_SGP_V01R00_B346.h5` (WARNING) |
| `2025_02` | UNKNOWN | 2025-05-30 06:00:00 UTC | 25.1°N, 90.2°E | D | **VALIDATED** | `3RIMG_30MAY2025_0615_L1C_SGP_V01R00_B346.h5` (WARNING) |
