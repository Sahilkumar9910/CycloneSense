# CycloneAI — MOSDAC Satellite Acquisition Strategy

## 1. Guiding Principle
IMD Best Track observations for the audited **37-cyclone classification pool** (`data/interim/selected_cyclones_classification_identity_checked.csv`, **825 observations**, 2016–2025) strictly drive satellite acquisition. No bulk full-archive downloads are performed without a verified per-observation manifest.

## 2. Target Products & Channels
- **Primary Products (L1C Sector Mercator, 4.0 km):**
  - **INSAT-3D:** `3DIMG_L1C_SGP` (82.0°E nominal longitude, nominal scans at `HH:00` / `HH:30`, ~26.85 min sector scan duration)
  - **INSAT-3DR:** `3RIMG_L1C_SGP` (74.0°E nominal longitude, nominal scans at `HH:15` / `HH:45`, ~26.90 min sector scan duration)
- **Required Spectral Channels (Verified in 8-File Pilot):**
  - `TIR1_BT` (~10.8 µm, Kelvin)
  - `TIR2_BT` (~12.0 µm, Kelvin)
  - `WV_BT` (~6.9 µm, Kelvin)
  - *(MOSDAC band-subset suffix `_B346` delivers exactly these three pre-calibrated Kelvin channels on the CF-1.6 WGS84 Mercator grid `[1, 3207, 3062]`.)*

## 3. Candidate Platform Assignment by Study Era
- **2016-05 to 2016-09 (Pre-INSAT-3DR operations):** Primary candidate `INSAT-3D` (`3DIMG_L1C_SGP`).
- **2016-10 to 2023-12:** Primary candidate `INSAT-3D` (`3DIMG_L1C_SGP`); fallback `INSAT-3DR` (`3RIMG_L1C_SGP`).
- **2024-01 to 2025-12:** Primary candidate `INSAT-3DR` (`3RIMG_L1C_SGP`), reflecting active INSAT-3DR coverage verified in the 2025 pilot; fallback `INSAT-3D` (`3DIMG_L1C_SGP`).

## 4. Temporal Matching & Tolerance Policy
- **3-Hour Synoptic Cadence:** All 825 IMD observations fall on 3-hour synoptic hours (`00, 03, 06, 09, 12, 15, 18, 21 UTC`). Irregular gaps (`6h–24h`) reflect IMD reporting cadence and are **never** interpolated or fabricated.
- **IMD Label-Matching Tolerance vs. Satellite Tolerance:**
  - IMD source lookup (`src/preprocessing/storm_cropping.py:find_nearest_imd_observation`) uses strict `±30 min` lookup with ambiguity/coordinate/duplicate safeguards.
  - Satellite collocation tolerance is **`±30 minutes`** around `satellite_target_timestamp_utc`. Actual satellite timestamps (`HH:00` for 3D, `HH:15` for 3DR) and signed offsets (`satellite_offset_minutes`) are preserved separately from nominal target times.
- **1-to-1 File Assignment Rule:** Each downloaded satellite file maps to a single target observation unless an explicit multi-storm simultaneous-domain policy is approved later.

## 5. Archive Availability & Honest Status Governance
- `AVAILABLE_VERIFIED`: Local or portal-verified `.h5` file exists and passed structural/metadata checks (currently the 8 pilot observations).
- `UNAVAILABLE_VERIFIED`: Confirmed absent in MOSDAC archive after portal/API check.
- `AVAILABILITY_NOT_CHECKED`: Live MOSDAC archive has not yet been queried for this timestamp (`satellite_filename` and `satellite_observation_timestamp_utc` remain `null`).
- `PENDING_MANUAL_REVIEW`: Upstream IMD source record has unresolved ambiguity or data quality conflict (e.g., `2023_09 MICHAUNG` conflicting duplicate `2023-12-01 00:00:00 UTC` rows in IMD workbook).

## 6. Legacy Manifest Retirement
The earlier `data/interim/mosdac_manifest.csv` (4,504 rows across 30 data-rich cyclones with generic `TIR/WV/SST/OLR` labels) was audited and retired because 18 of its 30 storms were outside the validated 37-cyclone classification pool and it lacked product IDs or ambiguity tracking.
