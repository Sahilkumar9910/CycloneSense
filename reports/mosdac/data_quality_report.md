# MOSDAC Data Quality Validation Report

**Validation Script:** `src/data/validate_mosdac.py`  
**Target File:** `data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`  
**Overall Validation Status:** **`WARNING`** *(scientifically usable for thermal/water-vapour pilot workflow; two non-fatal structural warnings documented below)*

## 1. Check-by-Check Results

| Check | Status | Details |
|---|---|---|
| `hdf5_readability` | **PASS** | File opened cleanly in read-only mode via `h5py` (`61,877,118` bytes). |
| `channel_availability` | **WARNING** | Required pilot thermal and water-vapour channels (`TIR1_BT`, `TIR2_BT`, `WV_BT`) are present, but optical/mid-IR Imager channels (`VIS`, `MIR`, `SWIR`) are absent in this `B346` band-subset file. |
| `array_dimensions` | **PASS** | All 3 spectral channels share uniform 3D shape `[1, 3207, 3062]`. |
| `missing_and_invalid_values` | **PASS** | `0` fill values (`-999.0`), `0` NaNs, and `0` Infs across all `9,819,834` pixels in `TIR1_BT`, `TIR2_BT`, and `WV_BT`. |
| `geolocation_availability` | **WARNING** | Explicit 2D `latitude`/`longitude` arrays are absent; however, CF-1.6 Mercator projection metadata (`X`, `Y`, `Projection_Information`) is complete and reproduces all declared sector corners with `0.0°` discrepancy. |
| `timestamp_consistency` | **PASS** | Filename (`06JUN2023 0000`), root attributes (`2023-06-06 00:00:00 UTC`), and CF `time` dataset (`12322080.0 min since 2000-01-01 00:00:00` = `2023-06-06 00:00:00 UTC`) agree identically. |
| `metadata_completeness` | **PASS** | All core satellite, sensor, level, timing, calibration (`LAB CALIBRATED`), and ellipsoid (`WGS84`) attributes are present. |
| `storm_crop_readiness` | **PASS** | `20° × 20°` crop feasible around `BIPARJOY` (`2023_03`) at IMD `(11.3°N, 66.0°E)`, time difference `0.0 min` (within `±30 min`), yielding `567 × 557` pixels with `100.0%` valid coverage. |

## 2. Explanation of Warnings
1. **`channel_availability` (WARNING):** The file carries suffix `_B346`, meaning only bands 3, 4, and 6 (`TIR1_BT`, `TIR2_BT`, `WV_BT`) were packaged. This satisfies the current pilot manifest (`TIR` and `WV`), so no pilot blocker exists, but future work needing `VIS`/`MIR`/`SWIR` cannot use `_B346` subsets.
2. **`geolocation_availability` (WARNING):** Downstream readers must compute geodetic `(lat, lon)` via the inverse WGS84 Mercator projection (`src/preprocessing/geolocation.py`) rather than assuming `lat`/`lon` HDF5 datasets exist.

## 3. Channel Physical Value Bounds Observed
- `TIR1_BT`: `180.089 K` – `300.794 K`
- `TIR2_BT`: `180.089 K` – `299.152 K`
- `WV_BT`: `179.887 K` – `264.275 K`

All values fall squarely within realistic atmospheric/oceanic brightness temperatures in Kelvin.
