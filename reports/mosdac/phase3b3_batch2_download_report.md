# CycloneAI — Phase 3B.3 Batch 2 Controlled Acquisition Report

**Execution Timestamp:** `2026-11-26 18:26:31 UTC`
**Authorized Scope:** `12` catalog-confirmed granules from `BATCH_2_RARE_AND_BASIN` (`SCS=7`, `ESCS+=5`; `8` cyclones; `11 INSAT-3D` + `1 INSAT-3DR` Policy A `-15m`).
**Client & Output Directory:** `C:\Users\Sahil Kumar\mosdac_client` (`mdapi.py`) -> `data/raw/mosdac/phase3b3_batch2`

## 1. Pre-Download Audit & Execution Summary
- **OpenSearch Non-Truncation Check:** `13` UTC dates checked, `0` truncated (`PASS`).
- **Batch 1 Disk/Ledger Verification:** `15/15` intact (`1,228,827,200 B`).
- **Downloads Succeeded / Failed:** **`12` / `0`** (total retries: `3`).
- **Post-Download HDF5 Validation Passed / Failed:** **`12` / `0`**.

## 2. Cumulative Additional Raw-Data Storage Accounting (Excludes 20 Pre-Existing Pilot Files)
- **Batch 1 Actual:** `1,228,827,200 bytes` (`1.2288 GB`)
- **Batch 2 Actual vs Estimate:** **`954,549,781 bytes`** (**`0.9545 GB`** / **`0.889 GiB`**) vs estimate `1,044,206,641 B` (`diff = -89,656,860 B`).
- **Combined Batch 1 + Batch 2 Additional Usage:** **`2,183,376,981 bytes`** (**`2.1834 GB`** / **`2.0334 GiB`**).
- **Remaining Budget Under 5,000,000,000 B Ceiling:** **`2,816,623,019 bytes`** (**`2.8166 GB`** / **`2.6232 GiB`**).

## 3. Batch 2 Granule Ledger ([phase3b3_batch2_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch2_download_ledger.csv))

| Seq | Cyclone (Class) | MetaID | Filename | Actual Bytes (MB) | Attempts | Download | Validation | Nominal UTC |
|---|---|---|---|---:|---:|---|---|---|
| `ACAD_17` | `2018_13 GAJA` (`SCS`) | `6733298` | `3DIMG_15NOV2018_1200_L1C_SGP_V01R00.h5` | `80,452,162` (`80.45 MB`) | `2` | `DOWNLOADED` | `VALIDATED_PASS` | `2018-11-15 12:00:00 UTC` |
| `ACAD_18` | `2019_02 Fani` (`ESCS+`) | `7193517` | `3DIMG_30APR2019_1200_L1C_SGP_V01R00.h5` | `82,268,709` (`82.27 MB`) | `2` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-04-30 12:00:00 UTC` |
| `ACAD_19` | `2019_02 Fani` (`ESCS+`) | `7206613` | `3DIMG_03MAY2019_0000_L1C_SGP_V01R00.h5` | `76,159,401` (`76.16 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-05-03 00:00:00 UTC` |
| `ACAD_20` | `2019_03 Vayu` (`SCS`) | `7414677` | `3DIMG_16JUN2019_0000_L1C_SGP_V01R00.h5` | `76,162,509` (`76.16 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-06-16 00:00:00 UTC` |
| `ACAD_21` | `2019_07 KYAAR` (`ESCS+`) | `7754755` | `3DIMG_27OCT2019_1500_L1C_SGP_V01R00.h5` | `72,404,171` (`72.4 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-10-27 15:00:00 UTC` |
| `ACAD_22` | `2019_07 KYAAR` (`SCS`) | `7769067` | `3DIMG_30OCT2019_1500_L1C_SGP_V01R00.h5` | `72,804,240` (`72.8 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2019-10-30 15:00:00 UTC` |
| `ACAD_23` | `2020_01 AMPHAN` (`ESCS+`) | `8344363` | `3DIMG_17MAY2020_2100_L1C_SGP_V01R00.h5` | `70,902,552` (`70.9 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2020-05-17 21:00:00 UTC` |
| `ACAD_24` | `2020_01 AMPHAN` (`ESCS+`) | `8346032` | `3DIMG_18MAY2020_1200_L1C_SGP_V01R00.h5` | `82,673,413` (`82.67 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2020-05-18 12:00:00 UTC` |
| `ACAD_25` | `2020_03 NISARGA` (`SCS`) | `8404410` | `3DIMG_03JUN2020_0000_L1C_SGP_V01R00.h5` | `76,577,905` (`76.58 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2020-06-03 00:00:00 UTC` |
| `ACAD_26` | `2020_03 NISARGA` (`SCS`) | `8405066` | `3DIMG_03JUN2020_0600_L1C_SGP_V01R00.h5` | `90,985,825` (`90.99 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2020-06-03 06:00:00 UTC` |
| `ACAD_27` | `2021_03 YAAS` (`SCS`) | `9311385` | `3DIMG_24MAY2021_2359_L1C_SGP_V01R00.h5` | `85,825,364` (`85.83 MB`) | `2` | `DOWNLOADED` | `VALIDATED_PASS` | `2021-05-24 23:59:00 UTC` |
| `ACAD_28` | `2024_11 DANA` (`SCS`) | `14504691` | `3RIMG_24OCT2024_2345_L1C_SGP_V01R00.h5` | `87,333,530` (`87.33 MB`) | `1` | `DOWNLOADED` | `VALIDATED_PASS` | `2024-10-24 23:45:00 UTC` |

---

## 4. Stop Gate
- Stopped cleanly after Batch 2 download and HDF5 validation (`Batch 3` NOT downloaded, `ACAD_10`/`ACAD_31` untouched, Batch 2 cropping NOT started, zero model training).
