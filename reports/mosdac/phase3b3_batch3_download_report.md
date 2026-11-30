# CycloneAI — Phase 3B.3 Batch 3 Controlled Acquisition Report

**Execution Timestamp:** `2026-11-26 18:59:30 UTC`
**Authorized Scope:** `16` unambiguous `CATALOG_AVAILABLE` granules from `BATCH_3_CYCLONE_DIVERSITY` (`D=9`, `CS=7`; `11 INSAT-3D` + `5 INSAT-3DR` Policy A `-15m`; `ACAD_31` excluded).
**Client & Output Directory:** `C:\Users\Sahil Kumar\mosdac_client` (`mdapi.py`) -> `data/raw/mosdac/phase3b3_batch3`

## 1. Pre-Download Checks & Execution Summary
- **OpenSearch Non-Truncation:** `17` UTC dates checked, `0` truncated (`PASS`).
- **Prior Batches & Crops Intact:** `15` Batch 1 + `12` Batch 2 HDF5s (`2,183,376,981 B`) & `27` crops verified unchanged.
- **Downloads Succeeded / Failed:** **`16` / `0`** (retries: `4`).
- **Post-Download HDF5 Validation Passed / Failed:** **`16` / `0`**.

## 2. Final Cumulative Storage Ledger (Excludes 20 Pre-Existing Pilot Files)
- **Batch 1 Actual (`15` files):** `1,228,827,200 bytes` (`1.2288 GB`)
- **Batch 2 Actual (`12` files):** `954,549,781 bytes` (`0.9545 GB`)
- **Batch 3 Actual vs Estimate (`16` files):** **`1,397,671,843 bytes`** (**`1.3977 GB`** / **`1.3017 GiB`**) vs `1,407,719,701 B` (`diff = -10,047,858 B`).
- **Combined Additional Acquisition (`43` new HDF5 files):** **`3,581,048,824 bytes`** (**`3.581 GB`** / **`3.3351 GiB`**).
- **Remaining Budget Under 5,000,000,000 B Limit:** **`1,418,951,176 bytes`** (**`1.419 GB`** / **`1.3215 GiB`**).

## 3. Batch 3 Granule Ledger ([phase3b3_batch3_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch3_download_ledger.csv))

| Seq | Cyclone (Class) | MetaID | Filename | Actual Bytes (MB) | Attempts | Download | Validation | Nominal UTC |
|---|---|---|---|---:|---:|---|---|---|
| `ACAD_29` | `2016_01 ROANU` (`CS`) | `3584341` | `3DIMG_19MAY2016_0600_L1C_SGP_V01R00.h5` | `92,340,036` (`92.34 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2016-05-19 06:00:00 UTC` |
| `ACAD_30` | `2016_02 UNKNOWN` (`D`) | `3699244` | `3DIMG_28JUN2016_0000_L1C_SGP_V01R00.h5` | `76,119,048` (`76.12 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2016-06-28 00:00:00 UTC` |
| `ACAD_32` | `2018_05 UNKNOWN` (`D`) | `6201117` | `3DIMG_10JUN2018_1200_L1C_SGP_V01R00.h5` | `82,551,688` (`82.55 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2018-06-10 12:00:00 UTC` |
| `ACAD_33` | `2018_07 UNKNOWN` (`D`) | `6366893` | `3DIMG_07AUG2018_1200_L1C_SGP_V01R00.h5` | `82,130,563` (`82.13 MB`) | `3` | `DOWNLOADED` | `VALIDATED_PASS` | `2018-08-07 12:00:00 UTC` |
| `ACAD_34` | `2019_10 PAWAN` (`CS`) | `7905238` | `3DIMG_05DEC2019_0000_L1C_SGP_V01R00.h5` | `76,057,614` (`76.06 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-12-05 00:00:00 UTC` |
| `ACAD_35` | `2021_08 UNKNOWN` (`D`) | `9704180` | `3DIMG_10NOV2021_1200_L1C_SGP_V01R00.h5` | `89,569,504` (`89.57 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2021-11-10 12:00:00 UTC` |
| `ACAD_36` | `2022_05 UNKNOWN` (`D`) | `10350888` | `3DIMG_16JUL2022_0300_L1C_SGP_V01R00.h5` | `94,099,447` (`94.1 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2022-07-16 03:00:00 UTC` |
| `ACAD_37` | `2022_09 UNKNOWN` (`D`) | `10455558` | `3DIMG_21AUG2022_0000_L1C_SGP_V01R00.h5` | `84,178,181` (`84.18 MB`) | `2` | `DOWNLOADED` | `VALIDATED_PASS` | `2022-08-21 00:00:00 UTC` |
| `ACAD_38` | `2022_11 Sitrang` (`CS`) | `10675728` | `3DIMG_24OCT2022_0000_L1C_SGP_V01R00.h5` | `84,661,710` (`84.66 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2022-10-24 00:00:00 UTC` |
| `ACAD_39` | `2023_04 UNKNOWN` (`D`) | `12067014` | `3DIMG_02AUG2023_1200_L1C_SGP_V01R00.h5` | `91,016,442` (`91.02 MB`) | `2` | `DOWNLOADED` | `VALIDATED_PASS` | `2023-08-02 12:00:00 UTC` |
| `ACAD_40` | `2023_08 MIDHILI` (`CS`) | `12624119` | `3DIMG_17NOV2023_0000_L1C_SGP_V01R00.h5` | `84,871,555` (`84.87 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2023-11-17 00:00:00 UTC` |
| `ACAD_41` | `2024_12 Fengal` (`CS`) | `14687549` | `3RIMG_29NOV2024_2345_L1C_SGP_V01R00.h5` | `87,369,003` (`87.37 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2024-11-29 23:45:00 UTC` |
| `ACAD_42` | `2024_13 UNKNOWN` (`D`) | `14795279` | `3RIMG_20DEC2024_1145_L1C_SGP_V01R00.h5` | `92,121,715` (`92.12 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2024-12-20 11:45:00 UTC` |
| `ACAD_43` | `2025_09 UNKNOWN` (`D`) | `16332266` | `3RIMG_27SEP2025_0245_L1C_SGP_V01R00.h5` | `95,142,813` (`95.14 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2025-09-27 02:45:00 UTC` |
| `ACAD_44` | `2025_14 SENYAR` (`CS`) | `16681196` | `3RIMG_26NOV2025_0545_L1C_SGP_V01R00.h5` | `101,251,931` (`101.25 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2025-11-26 05:45:00 UTC` |
| `ACAD_45` | `2025_15 Ditwah` (`CS`) | `16695314` | `3RIMG_28NOV2025_1445_L1C_SGP_V01R00.h5` | `84,190,593` (`84.19 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2025-11-28 14:45:00 UTC` |

---

## 4. Stop Gate
- Stopped after Batch 3 download and HDF5 validation (`Batch 3` cropping NOT started, zero additional data acquired, zero models trained).
