# CycloneAI — Phase 3B.3 Academic Dataset Selection

## 1. Existing Verified Baseline vs. New Academic Queue

| Pool Segment | Primary IMD Targets | HDF5 Files | Budget Impact | Current Status |
|---|---|---|---|---|
| Original Pilot (`data/raw/mosdac/`) | `8` (`2023_03`, `2025_02`) | `8` (`_B346.h5`) | `$0$ new` (pre-existing) | Validated & Cropped |
| Phase 3B.1 Controlled Pilot (`data/raw/mosdac/phase3b_pilot/`) | `8` (`4` 3D + `4` 3DR Policy A arm; `+4` `+15m` sensitivity crops kept separate) | `12` (`*_V01R00.h5`) | `$0$ new` (pre-existing) | Validated & Cropped |
| **New Phase 3B.3 Academic Selection (`reports/mosdac/phase3b3_academic_candidate_selection.csv`)** | **`45`** (`36` `INSAT-3D` + `9` `INSAT-3DR`) | **`45`** (planned) | **`3.9379 GB` (`3.6674 GiB`)** *(worst-case `4.3757 GB < 5 GB`)* | Planned (`NOT_DOWNLOADED`) |
| **Combined Primary Academic ML Dataset** | **`61`** (`35` independent cyclones) | **`61` primary crops** | **`< 4.0 GB` new raw HDF5** | Pending Approval |

---

## 2. Six-Class, Cyclone, Basin, Year & Platform Coverage (`61` Combined Samples)

| Metric | Existing `16` Targets | Planned `45` New Granules | **Combined `61` Primary Samples** | Cyclones Represented |
|---|---|---|---|---|
| **`D`** (`0`) | `6` | `10` | **`16`** (`26.2%`) | `14` cyclones |
| **`DD`** (`1`) | `2` | `7` | **`9`** (`14.8%`) | `8` cyclones |
| **`CS`** (`2`) | `2` | `7` | **`9`** (`14.8%`) | `7` cyclones |
| **`SCS`** (`3`) | `2` | `7` | **`9`** (`14.8%`) | `7` cyclones |
| **`VSCS`** (`4`) | `0` | `9` | **`9`** (`14.8%`) | `7` cyclones |
| **`ESCS+`** (`5`) | `4` | `5` (`3` `ESCS` + `2` `SuCS`) | **`9`** (`14.8%`) | `5` cyclones (`100%` of `ESCS+` pool) |
| **Basin (`BOB` / `AS`)** | `8` / `8` | `33` / `12` | **`41` BOB (`67.2%`) / `20` AS (`32.8%`)** | Both North Indian Ocean basins |
| **Platform (`INSAT-3D` / `INSAT-3DR`)** | `8` / `8` | `36` / `9` | **`44` 3D (`72.1%`) / `17` 3DR (`27.9%`)** | Spans `2016, 2018–2025` |

---

## 3. Staged Acquisition Batches (`reports/mosdac/phase3b3_acquisition_batches.csv`)

| Batch | Granules | Unique Cyclones | `3D` / `3DR` | Est. GB (`GiB`) | Class Targets (`D/DD/CS/SCS/VSCS/ESCS+`) | Selection Purpose |
|---|---|---|---|---|---|---|
| **`BATCH_1_MISSING_CLASSES`** | `16` | `14` | `13` / `3` | `1.3993 GB` (`1.3032 GiB`) | `0 / 7 / 0 / 0 / 9 / 0` | Immediately resolve `VSCS=0` (`+9`) and bring `DD` from `2 -> 9` across `14` cyclones |
| **`BATCH_2_RARE_AND_BASIN`** | `12` | `8` | `11` / `1` | `1.0442 GB` (`0.9725 GiB`) | `0 / 0 / 0 / 7 / 0 / 5` | Acquire balanced rare `SCS` (`+7`) and `ESCS+` (`+5`: `3 ESCS + 2 SuCS`) samples |
| **`BATCH_3_CYCLONE_DIVERSITY`** | `17` | `17` | `12` / `5` | `1.4944 GB` (`1.3918 GiB`) | `10 / 0 / 7 / 0 / 0 / 0` | Broaden `CS` (`+7`) & `D` (`+10`), maximize multi-year `2016–2025` & `INSAT-3DR` cyclone diversity (`9` Phase 3A catalog matches reused) |

---

## 4. Explicit Limitations Documented Without Fabrication
1. **Unrepresented Cyclones (`2 / 37`):** `2023_09 MICHAUNG` is intentionally excluded due to unresolved duplicate conflict (`bt_row_6139`/`bt_row_6140`), and `2022_04` (`1` depression `D` observation) remains unselected under the strict `45`-granule budget cap so `D` stays controlled (`16/61` vs `9` each for `DD..ESCS+`); combined pool covers **`35 / 37`** independent systems.
2. **Sample Size Constraint per Class (`9–16` samples/class):** Appropriate for an academic comparative prototype (`Random Forest` vs `3-Channel CNN` under `GroupKFold` + held-out test cyclones), not for claiming operational forecasting accuracy.
3. **Catalog Verification Pending for `36 / 45` Targets:** `9` targets are already `CATALOG_AVAILABLE_VERIFIED` from Phase 3A; the remaining `36` must pass live OpenSearch `datasets.json` `gId` checks before `mdapi.py` download execution.
