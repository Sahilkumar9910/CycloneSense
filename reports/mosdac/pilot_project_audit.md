# CycloneAI — MOSDAC Pilot Project Audit Report

## 1. Existing Project & Module Inspection
- **Project Documentation:** Inspected `PRD.md`, `ARCHITECTURE.md`, `DESIGN.md`, `RULES.md`, `TASKS.md`, `MEMORY.md`.
- **Authoritative Label & Manifest Data:**
  - `data/processed/best_track.csv` (6,515 rows, 401 cyclones)
  - `data/processed/cyclone_master.csv` (401 cyclones)
  - `data/interim/selected_cyclones_classification_identity_checked.csv` (37 independent cyclones)
  - `data/interim/mosdac_pilot_manifest.csv` (16 rows covering 8 unique target timestamps across `2023_03 BIPARJOY` and `2025_02 UNKNOWN`)
- **MOSDAC Pipeline Modules Verified:**
  - `src/data/mosdac_metadata.py`, `src/data/mosdac_reader.py`, `src/data/inspect_mosdac.py`, `src/data/validate_mosdac.py`, `src/data/validate_mosdac_batch.py`
  - `src/preprocessing/geolocation.py`, `src/preprocessing/satellite_calibration.py`, `src/preprocessing/storm_cropping.py`
  - `src/visualization/visualize_mosdac.py`

## 2. Raw File Presence, Integrity & Metadata Audit (`data/raw/mosdac/`)
- **Total Files Discovered:** `8` unique `.h5` files (zero duplicates).
- **File Sizes:** Range from `60,352,185` bytes (`57.56 MB`) to `70,936,103` bytes (`67.65 MB`), plausible for 3-channel gzip-compressed L1C sector HDF5 files.
- **Satellite & Product Verification:**
  - 4 files for `2023_03` (`BIPARJOY`, Arabian Sea): `Satellite_Name = INSAT-3D`, `Sensor_Name = IMAGER`, `Processing_Level = L1C`, `Product_Type = SECTOR`, timestamps `2023-06-06 00:00`, `2023-06-11 00:00`, `2023-06-12 03:00`, `2023-06-19 00:00` UTC (`0 min` offset vs IMD).
  - 4 files for `2025_02` (`UNKNOWN`, Bay of Bengal): `Satellite_Name = INSAT-3DR`, `Sensor_Name = IMAGER`, `Processing_Level = L1C`, `Product_Type = SECTOR`, timestamps `2025-05-29 00:15`, `2025-05-29 03:15`, `2025-05-29 18:15`, `2025-05-30 06:15` UTC (`+15 min` offset vs IMD target timestamps, strictly within `±30 min` tolerance).
- **INSAT-3DR Schema Audit (`3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5`):**
  - Uses the exact same CF-1.6 WGS84 Mercator projection (`grid_mapping_name = mercator`, `lon_0 = 75.0°E`, `standard_parallel = 0.0°`, `50°S–50°N`, `20°E–130°E`, `3207 × 3062` at `4.0 km`), pre-calibrated Kelvin datasets (`TIR1_BT`, `TIR2_BT`, `WV_BT`, `_FillValue = -999.0`), and `minutes since 2000-01-01 00:00:00` CF `time` scale as INSAT-3D.
  - Platform-specific differences noted: sub-satellite longitude (`74.0°E` vs `82.0°E` for INSAT-3D), slightly shifted central wavelengths (`10.785/11.966/6.866 µm` vs `10.829/11.959/6.884 µm`), sensor radiance calibration coefficients, and `+15 min` scan cadence (`HH:15:35` start).
- **Raw Data Integrity:** All 8 raw HDF5 files remain strictly unmodified.
