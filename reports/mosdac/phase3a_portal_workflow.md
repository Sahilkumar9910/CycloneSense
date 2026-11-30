# CycloneAI — Phase 3A: MOSDAC Portal & OpenSearch Catalog Workflow

## 1. Verified Public Catalog Search Endpoint (Unauthenticated)
Directly verified via `https://mosdac.gov.in/apios/osdd.xml` (`HTTP 200`):
- **OpenSearch Description Document (OSDD):** `https://mosdac.gov.in/apios/osdd.xml`
- **Granule Search Endpoint:** `https://mosdac.gov.in/apios/datasets.atom`
- **Official Query Template:**
  `https://mosdac.gov.in/apios/datasets.atom?datasetId={geo:name}&boundingBox={geo:box?}&startTime={time:start?}&endTime={time:end?}&startIndex={os:startPage?}&count={os:count?}&gId={geo:uid?}&clientId={referrer:source?}`
- **Verified Query Constraints:**
  - `datasetId`: `3DIMG_L1C_SGP` (INSAT-3D) or `3RIMG_L1C_SGP` (INSAT-3DR).
  - `startTime` / `endTime`: **Date-only `YYYY-MM-DD`** (passing `HH:MM:SS` or ISO `T...Z` returns `HTTP 400 Bad Input Value`).
  - `itemsPerPage`: `100` (each day contains `~41–48` half-hourly granules; cross-midnight `±30 min` searches span 2 dates and `~91–93` entries).
- **Returned Atom Granule Metadata:**
  - `<dc:identifier>`: Archive filename (e.g., `3DIMG_19MAY2016_1200_L1C_SGP_V01R00.h5`)
  - `<updated>` / `<dc:date>`: Actual UTC observation timestamp (`YYYY-MM-DDTHH:MM:SSZ`)
  - `<summary>`: `Level1 IMAGER 6 channel data of TIR1, TIR2, WV, VIS, SWIR, MIR Bands in Mercator projection`
  - `<georss:box>`: `20.0,-50.0,130.0,50.0` (20°E–130°E, 50°S–50°N)
  - `<link rel="enclosure">`: `https://mosdac.gov.in/uops/?metaid=<id>`

## 2. Authenticated Download Permissions & Band Subsetting
- **Catalog Search vs. File Download:** Searching `/apios/datasets.atom` requires **no credentials**. Downloading actual HDF5 files via the MOSDAC User Order Processing System (`https://mosdac.gov.in/uops/`) or the official Python `mdapi.py` utility (`https://www.mosdac.gov.in/software/mdapi.zip`) **strictly requires a registered MOSDAC account** (username/password).
- **Band Subsetting (`_B346`):**
  - Full L1C SGP archive granules list 6 bands (`TIR1, TIR2, WV, VIS, SWIR, MIR`).
  - As verified in the 8 downloaded pilot HDF5 files (`*_V01R00_B346.h5`), MOSDAC order/download requests support band subsetting (`B346` = `TIR1_BT`, `TIR2_BT`, `WV_BT`), reducing per-file download size to `~57.6–67.7 MB` while preserving CF-1.6 WGS84 Mercator `[1, 3207, 3062]` arrays in Kelvin.

## 3. Manual Portal / `mdapi.py` Checklist for User
When ready to execute an approved acquisition batch:
1. Log in to [https://mosdac.gov.in/](https://mosdac.gov.in/) (or configure credentials locally in `mdapi`'s `config.json` **outside** the Git repository).
2. Select **INSAT-3D Imager L1C Sector (`3DIMG_L1C_SGP`)** for 2016–2023 targets and **INSAT-3DR Imager L1C Sector (`3RIMG_L1C_SGP`)** for 2024–2025 targets.
3. Filter by exact UTC dates/times from `data/interim/mosdac_manifest.csv` (`±30 min` tolerance).
4. In band selection, select **Bands 3, 4, and 6 (`TIR1`, `TIR2`, `WV`)** (`B346` subset) in **HDF5** format.
5. Submit order / download into `data/raw/mosdac/` (never into `data/raw/imd/`), then run `.\.venv\Scripts\python.exe -m src.data.validate_mosdac_batch` to independently verify HDF5 integrity, geolocation, and channel completeness.
