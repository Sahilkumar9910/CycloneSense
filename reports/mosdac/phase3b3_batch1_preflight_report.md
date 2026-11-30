# CycloneAI — Phase 3B.3 Batch 1 Pre-Download Archive Verification Report

**Verification Timestamp:** `2026-11-26 17:18:19 UTC`
**Download Execution:** `NONE` (Public MOSDAC OpenSearch metadata audit only; all `download_status=NOT_DOWNLOADED`, `validation_status=NOT_VALIDATED`).

---

## 1. Batch 1 (`BATCH_1_MISSING_CLASSES`) Confirmation Summary
- **Planned Batch 1 Targets:** `16` (`9 VSCS` + `7 DD`; `13 INSAT-3D` + `3 INSAT-3DR`)
- **Confirmed (`CATALOG_AVAILABLE`):** **`15`** (`13` newly verified via live OpenSearch + `2` preserved from Phase 3A)
- **Unavailable (`NOT_FOUND_IN_CATALOG`):** **`0`**
- **Ambiguous (`AMBIGUOUS_CANDIDATE`):** **`1`**
- **Query Errors (`CATALOG_QUERY_ERROR`):** **`0`**
- **Estimated Batch 1 Storage:** **`1.3993 GB`** (`1.3032 GiB`, `1,399,295,603 B`)
- **Ready for User Download Authorization:** **`False`**

### Batch 1 Granule Inventory (`16` Targets)

| Seq | Target ID | Cyclone | Class | Platform | Archive Granule ID | `gId` / MetaID | Offset (m) | Status |
|---|---|---|---|---|---|---|---:|---|
| `ACAD_01` | `bt_row_4579` | `2016_05 UNKNOWN` | `DD` | `INSAT-3D` | `3DIMG_18AUG2016_0000_L1C_SGP_V01R00.h5` | `3851457` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_02` | `bt_row_5066` | `2018_12 TITLI` | `VSCS` | `INSAT-3D` | `3DIMG_10OCT2018_0600_L1C_SGP_V01R00.h5` | `6603727` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_03` | `bt_row_5067` | `2018_12 TITLI` | `VSCS` | `INSAT-3D` | `3DIMG_10OCT2018_0900_L1C_SGP_V01R00.h5` | `6604997` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_04` | `bt_row_5127` | `2018_13 GAJA` | `VSCS` | `INSAT-3D` | `3DIMG_15NOV2018_1500_L1C_SGP_V01R00.h5` | `6734044` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_05` | `bt_row_5229` | `2019_02 Fani` | `VSCS` | `INSAT-3D` | `3DIMG_29APR2019_2130_L1C_SGP_V01R00.h5` | `7189632` | `+30.0` | `CATALOG_AVAILABLE` |
| `ACAD_06` | `bt_row_5230` | `2019_02 Fani` | `VSCS` | `INSAT-3D` | `3DIMG_30APR2019_0000_L1C_SGP_V01R00.h5` | `7190032` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_07` | `bt_row_5286` | `2019_03 Vayu` | `VSCS` | `INSAT-3D` | `3DIMG_12JUN2019_1800_L1C_SGP_V01R00.h5` | `7397306` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_08` | `bt_row_5567` | `2019_10 PAWAN` | `DD` | `INSAT-3D` | `3DIMG_04DEC2019_1800_L1C_SGP_V01R00.h5` | `7903450` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_09` | `bt_row_5591` | `2019_11 UNKNOWN` | `DD` | `INSAT-3D` | `3DIMG_04DEC2019_0600_L1C_SGP_V01R00.h5` | `7899831` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_10` | `bt_row_5643` | `2020_01 AMPHAN` | `VSCS` | `INSAT-3D` | `(unresolved: Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_20MAY2020_1130_L1C_SGP_V01R00.h5', '3DIMG_20MAY2020_1230_L1C_SGP_V01R00.h5'])` | `-` | `+0.0` | `AMBIGUOUS_CANDIDATE` |
| `ACAD_11` | `bt_row_5814` | `2021_03 YAAS` | `VSCS` | `INSAT-3D` | `3DIMG_26MAY2021_0000_L1C_SGP_V01R00.h5` | `9313355` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_12` | `bt_row_5843` | `2022_02 UNKNOWN` | `DD` | `INSAT-3D` | `3DIMG_21MAR2022_0000_L1C_SGP_V01R00.h5` | `10073812` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_13` | `bt_row_6012` | `2023_03 BIPARJOY` | `VSCS` | `INSAT-3D` | `3DIMG_14JUN2023_1200_L1C_SGP_V01R00.h5` | `11800304` | `+0.0` | `CATALOG_AVAILABLE` |
| `ACAD_14` | `bt_row_6197` | `2024_06 UNKNOWN` | `DD` | `INSAT-3DR` | `3RIMG_08SEP2024_2345_L1C_SGP_V01R00.h5` | `14127881` | `-15.0` | `CATALOG_AVAILABLE` |
| `ACAD_15` | `bt_row_6218` | `2024_12 Fengal` | `DD` | `INSAT-3DR` | `3RIMG_26NOV2024_2345_L1C_SGP_V01R00.h5` | `14672293` | `-15.0` | `CATALOG_AVAILABLE` |
| `ACAD_16` | `bt_row_6451` | `2025_14 SENYAR` | `DD` | `INSAT-3DR` | `3RIMG_26NOV2025_2345_L1C_SGP_V01R00.h5` | `16685696` | `-15.0` | `CATALOG_AVAILABLE` |

---

## 2. Full 45-Target Verification Summary (`9` Preserved + `36` Live Queried)

| Batch | Total | Confirmed | Unavailable | Ambiguous | Query Errors | Est. Storage (GB) |
|---|---:|---:|---:|---:|---:|---:|
| `BATCH_1_MISSING_CLASSES` | `16` | `15` | `0` | `1` | `0` | `1.3993` |
| `BATCH_2_RARE_AND_BASIN` | `12` | `12` | `0` | `0` | `0` | `1.0442` |
| `BATCH_3_CYCLONE_DIVERSITY` | `17` | `16` | `0` | `1` | `0` | `1.4944` |

---

## 3. Unresolved Targets Across Full 45-Row Queue
- `ACAD_10` (`bt_row_5643`, `BATCH_1_MISSING_CLASSES`, `2020_01`, `2020-05-20 12:00:00 UTC`): **AMBIGUOUS_CANDIDATE** — Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_20MAY2020_1130_L1C_SGP_V01R00.h5', '3DIMG_20MAY2020_1230_L1C_SGP_V01R00.h5']
- `ACAD_31` (`bt_row_4642`, `BATCH_3_CYCLONE_DIVERSITY`, `2016_07`, `2016-11-04 03:00:00 UTC`): **AMBIGUOUS_CANDIDATE** — Ambiguous equal-offset INSAT-3D candidates at ±30.0 min: ['3DIMG_04NOV2016_0230_L1C_SGP_V01R00.h5', '3DIMG_04NOV2016_0330_L1C_SGP_V01R00.h5']

---

## 4. Safety & Budget Verification
- Combined `45`-target expected raw storage: **`3.9379 GB`** (worst-case **`4.3757 GB`**) vs hard limit `5.0 GB` (`within_5gb_hard_limit=True`).
- Baseline `825`-row manifest, original `8`-file pilot, Phase 3B.1 `12`-file pilot, and `2023_09 MICHAUNG` exclusion remain untouched.
- **Execution Stop Gate:** Zero `mdapi.py` downloads were run. Awaiting explicit user authorization to proceed with downloading Batch 1.
