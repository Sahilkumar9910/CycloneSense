# CycloneAI — Phase 3B.3 Controlled Acquisition Plan

## 1. Exact State Reconciliation (`825` Audited IMD Rows)
- **Total Audited Baseline (`mosdac_manifest.csv`):** `825` unique `imd_source_record_id` (`bt_row_*`) across `37` cyclones.
- **Original 2023+2025 Pilot Acquired (`data/raw/mosdac/`):** **`8`** unique IMD targets (`4` `2023_03` `INSAT-3D` + `4` `2025_02` `INSAT-3DR` `_B346.h5`).
- **Phase 3B.1 Controlled Pilot Acquired (`data/raw/mosdac/phase3b_pilot/`):** **`8`** unique IMD targets (`4` `INSAT-3D` + `4` `INSAT-3DR` Policy C pairs = **`12`** full-granule HDF5s; `0` overlap with original 8 pilot targets).
- **Excluded Ambiguous Records (`2023_09 MICHAUNG`):** **`2`** rows (`bt_row_6139`, `bt_row_6140`).
- **Remaining Eligible Unique IMD Targets:** **`807`** (`672` `INSAT-3D` `3DIMG_L1C_SGP` + `135` `INSAT-3DR` `3RIMG_L1C_SGP`), of which **`10`** `INSAT-3D` targets have Phase 3A OpenSearch catalog availability verified (`CATALOG_AVAILABLE_VERIFIED`, `NOT_DOWNLOADED`).

---

## 2. Queue State Governance (`reports/mosdac/phase3b3_remaining_target_audit.csv`)
Four independent state fields prevent catalog/download/validation conflation:
1. `catalog_availability_status`: `CATALOG_AVAILABLE_VERIFIED` (`10` unused Phase 3A targets), `AVAILABILITY_NOT_CHECKED` (`797` targets / pairs), `PENDING_MANUAL_REVIEW` (`2` MICHAUNG rows).
2. `request_approval_status`: `PENDING_PHASE3B_APPROVAL` (`807` eligible targets) vs `BLOCKED_IMD_AMBIGUITY` (`2` MICHAUNG rows).
3. `download_status`: Strictly `NOT_DOWNLOADED` across all rows until file exists locally (`> 0` bytes).
4. `validation_status`: Strictly `NOT_VALIDATED` until `validate_mosdac_batch` verifies HDF5 openability, `IMG_TIR1`/`IMG_TIR2`/`IMG_WV` + `*_TEMP` LUTs, CF-1.6 Mercator geolocation, and timestamps.

---

## 3. Staged Acquisition Batches (`reports/mosdac/phase3b3_acquisition_batch_plan.csv`)

| Acquisition Batch | Unique Targets (`Cyclones`) | `INSAT-3D` / `INSAT-3DR` | Policy A Granules (`mdapi` GiB / GB) | Policy C Granules (`mdapi` GiB / GB) | Class Coverage (`D / DD / CS / SCS / VSCS / ESCS+`) | Purpose |
|---|---|---|---|---|---|---|
| **`BATCH_1_REPRESENTATIVE`** | `23` (`17`) | `13` / `10` | `23` (`1.90 GiB` / `2.04 GB`) | `33` (`2.74 GiB` / `2.94 GB`) | `7 / 4 / 5 / 3 / 2 / 2` | Smoke-test full-pipeline generalizability across all 6 stages, years, basins, & split folds (includes 10 unused Phase 3A catalog-verified targets) |
| **`BATCH_2_MISSING_AND_RARE_CLASSES`** | `377` (`24`) | `361` / `16` | `377` (`30.49 GiB` / `32.74 GB`) | `393` (`31.85 GiB` / `34.20 GB`) | `0 / 121 / 0 / 53 / 124 / 79` | Eliminate `DD`/`VSCS` absence and acquire 100% of remaining `DD`, `SCS`, `VSCS`, `ESCS+` |
| **`BATCH_3_SEQUENTIAL_FORECASTING`** | `352` (`33`) | `256` / `96` | `352` (`28.79 GiB` / `30.91 GB`) | `448` (`36.91 GiB` / `39.64 GB`) | `169 / 0 / 183 / 0 / 0 / 0` | Capture remaining `D` & `CS` targets with verified `+6h`/`+12h`/`+24h` sequential tracks |
| **`BATCH_4_REMAINING_ELIGIBLE`** | `55` (`34`) | `42` / `13` | `55` (`4.49 GiB` / `4.82 GB`) | `68` (`5.59 GiB` / `6.00 GB`) | `50 / 0 / 5 / 0 / 0 / 0` | Remaining terminal/short-lived eligible `D` & `CS` targets |
| **`EXCLUDED_AMBIGUOUS`** | `2` (`1`) | `2` / `0` | `0` (`0.00`) | `0` (`0.00`) | `1 / 1 / 0 / 0 / 0 / 0` | `2023_09 MICHAUNG` (`bt_row_6139`, `bt_row_6140`) held pending manual IMD audit |
| **Eligible Total** | **`807` (`37`)** | **`672` / `135`** | **`807` (`65.67 GiB` / `70.51 GB`)** | **`942` (`77.09 GiB` / `82.78 GB`)** | **`226 / 125 / 193 / 56 / 126 / 81`** | Complete controlled pool acquisition |

---

## 4. Operational Controls Before Execution
1. Pre-resolve exact `mosdac_metaid` identifiers via public `https://mosdac.gov.in/apios/datasets.json` before invoking `mdapi.py` (never submit blind date-range downloads).
2. Run sequential `gId` requests with outside-repository `C:\Users\<USER>\mosdac_client\config.json`, respecting MOSDAC rate/daily limits (`<= 400–500` files per wave cleanly fits documented caps).
3. Save new waves into dedicated batch subdirectories or isolated `data/raw/mosdac/phase3b_full/` without touching the 8 original pilot HDF5s (`data/raw/mosdac/*.h5`) or the 12 Phase 3B.1 HDF5s (`data/raw/mosdac/phase3b_pilot/`).
4. Run `validate_mosdac_batch` -> LUT Kelvin crop extraction -> integrity audit after **each batch** before launching the next batch.
