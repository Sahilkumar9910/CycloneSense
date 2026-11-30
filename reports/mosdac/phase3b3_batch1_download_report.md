# CycloneAI — Phase 3B.3 Batch 1 Controlled Download Report

**Execution Timestamp:** `2026-11-26 18:02:25 UTC`
**Authorized Scope:** `15` unambiguous `CATALOG_AVAILABLE` granules from `BATCH_1_MISSING_CLASSES` (`ACAD_10` / `bt_row_5643` excluded; Batch 2 & Batch 3 NOT downloaded).
**Client & Output Directory:** `C:\Users\Sahil Kumar\mosdac_client` (`mdapi.py`) -> `data/raw/mosdac/phase3b3_batch1`

## 1. Pre-Download Gate & Execution Summary
- **OpenSearch Non-Truncation Check:** `16` UTC dates checked, `0` truncated (`PASS`).
- **Downloads Succeeded / Failed:** **`15` / `0`** (of `15` authorized).
- **Post-Download HDF5 Validation Passed / Failed:** **`15` / `0`**.
- **Actual Batch 1 Storage:** **`1,228,827,200 bytes`** (**`1.2288 GB`** / **`1.1444 GiB`**) vs estimate `1,312,629,387 B`.
- **Remaining 5 GB Project Budget:** **`3,771,172,800 bytes`** (**`3.7712 GB`** / **`3.5122 GiB`**).

## 2. Downloaded Granule Ledger ([phase3b3_batch1_download_ledger.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_batch1_download_ledger.csv))

| Seq | Cyclone | MetaID | Filename | Actual Bytes (MB) | Download | Validation | Nominal UTC |
|---|---|---|---|---:|---|---|---|
| `ACAD_01` | `2016_05 UNKNOWN` | `3851457` | `3DIMG_18AUG2016_0000_L1C_SGP_V01R00.h5` | `75,825,306` (`75.83 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2016-08-18 00:00:00 UTC` |
| `ACAD_02` | `2018_12 TITLI` | `6603727` | `3DIMG_10OCT2018_0600_L1C_SGP_V01R00.h5` | `91,458,563` (`91.46 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2018-10-10 06:00:00 UTC` |
| `ACAD_03` | `2018_12 TITLI` | `6604997` | `3DIMG_10OCT2018_0900_L1C_SGP_V01R00.h5` | `89,793,026` (`89.79 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2018-10-10 09:00:00 UTC` |
| `ACAD_04` | `2018_13 GAJA` | `6734044` | `3DIMG_15NOV2018_1500_L1C_SGP_V01R00.h5` | `72,295,840` (`72.3 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2018-11-15 15:00:00 UTC` |
| `ACAD_05` | `2019_02 Fani` | `7189632` | `3DIMG_29APR2019_2130_L1C_SGP_V01R00.h5` | `70,404,629` (`70.4 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2019-04-29 21:30:00 UTC` |
| `ACAD_06` | `2019_02 Fani` | `7190032` | `3DIMG_30APR2019_0000_L1C_SGP_V01R00.h5` | `76,206,258` (`76.21 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2019-04-30 00:00:00 UTC` |
| `ACAD_07` | `2019_03 Vayu` | `7397306` | `3DIMG_12JUN2019_1800_L1C_SGP_V01R00.h5` | `71,338,329` (`71.34 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2019-06-12 18:00:00 UTC` |
| `ACAD_08` | `2019_10 PAWAN` | `7903450` | `3DIMG_04DEC2019_1800_L1C_SGP_V01R00.h5` | `69,962,817` (`69.96 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2019-12-04 18:00:00 UTC` |
| `ACAD_09` | `2019_11 UNKNOWN` | `7899831` | `3DIMG_04DEC2019_0600_L1C_SGP_V01R00.h5` | `89,641,748` (`89.64 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2019-12-04 06:00:00 UTC` |
| `ACAD_11` | `2021_03 YAAS` | `9313355` | `3DIMG_26MAY2021_0000_L1C_SGP_V01R00.h5` | `85,685,269` (`85.69 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2021-05-26 00:00:00 UTC` |
| `ACAD_12` | `2022_02 UNKNOWN` | `10073812` | `3DIMG_21MAR2022_0000_L1C_SGP_V01R00.h5` | `84,458,801` (`84.46 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2022-03-21 00:00:00 UTC` |
| `ACAD_13` | `2023_03 BIPARJOY` | `11800304` | `3DIMG_14JUN2023_1200_L1C_SGP_V01R00.h5` | `90,805,098` (`90.81 MB`) | `DOWNLOADED` | `VALIDATED_PASS` | `2023-06-14 12:00:00 UTC` |
| `ACAD_14` | `2024_06 UNKNOWN` | `14127881` | `3RIMG_08SEP2024_2345_L1C_SGP_V01R00.h5` | `86,850,486` (`86.85 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2024-09-08 23:45:00 UTC` |
| `ACAD_15` | `2024_12 Fengal` | `14672293` | `3RIMG_26NOV2024_2345_L1C_SGP_V01R00.h5` | `87,484,842` (`87.48 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2024-11-26 23:45:00 UTC` |
| `ACAD_16` | `2025_14 SENYAR` | `16685696` | `3RIMG_26NOV2025_2345_L1C_SGP_V01R00.h5` | `86,616,188` (`86.62 MB`) | `ALREADY_PRESENT` | `VALIDATED_PASS` | `2025-11-26 23:45:00 UTC` |

---

## 3. Stop Gate
- Stopped after Batch 1 download and post-download validation (`Batch 2`, `Batch 3`, cropping/training NOT started). Awaiting user review.
