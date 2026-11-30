# CycloneAI — Combined Batch 1 + Batch 2 + Batch 3 Preprocessing Reconciliation

**Generated Timestamp:** `2026-11-26 19:22:33 UTC`

## 1. Phase 3B.3 Cropped Acquisition (`Batch 1 + Batch 2 + Batch 3`)
- **Eligible / Successful / Failed Crops:** **`43` / `43` / `0`**
- **Unique Cyclone Systems (`cyclone_id`):** **`30`**
- **Basins (Obs / Unique Cyclones):** `BOB: 31 (22 cyclones)` | `AS: 12 (8 cyclones)`
- **Platforms:** `INSAT-3D: 34` | `INSAT-3DR: 9`
- **Native Dimensions (px):** `height = 557..608`, `width = 556..557`
- **Valid-Pixel Coverage (`43` crops):** `min=100.00%`, `mean=100.00%`, `max=100.00%`
- **Temporal Offset Distribution (`sat - IMD`, minutes):** `{'-15.0': 9, '-1.0': 1, '0.0': 32, '30.0': 1}`
- **Years Covered:** `{'2016': 3, '2018': 6, '2019': 11, '2020': 4, '2021': 3, '2022': 4, '2023': 3, '2024': 5, '2025': 4}`
- **Remaining 5 GB Raw Budget:** **`1,418,951,176 bytes`** (**`1.419 GB`** / **`1.3215 GiB`**)

## 2. Six-Class Distribution (`43` New Cropped Observations vs Independent Cyclones)

| Class | Observations | Independent Cyclones |
|---|---:|---:|
| `D` | `9` | `9` |
| `DD` | `7` | `7` |
| `CS` | `7` | `7` |
| `SCS` | `7` | `6` |
| `VSCS` | `8` | `6` |
| `ESCS+` | `5` | `3` |

## 3. Separate Prior Pilot Reconciliation (Non-Conflated)
- **Original Pilot:** `8` HDF5s covering `8` unique IMD observations (`2` cyclones).
- **Phase 3B.1 Pilot:** `12` HDF5 granules covering `8` unique IMD observations (`8` cyclones; `4` INSAT-3DR `+15m POST_TARGET` granules kept isolated for sensitivity only, never double-counted).
- **Excluded Pending Review:** `ACAD_10` (`2020_01` VSCS) & `ACAD_31` (`2016_07` D).
