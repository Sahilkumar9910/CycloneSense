# CycloneAI — Phase 3A.1: Sample Selection Rationale Audit

## 1. Audit Scope
Inspected all **18** rows of `reports/mosdac/phase3a_sample_targets.csv` against the authoritative `data/interim/mosdac_manifest.csv` (`imd_grade` and lifecycle rank within each cyclone). No underlying `cyclone_id`, `imd_grade`, `imd_timestamp_utc`, or `lifecycle_phase` values were altered.

## 2. Discrepancies Found & Corrected (4 of 18 Rows)

| `imd_source_record_id` | `cyclone_id` (`cyclone_name`) | Authoritative `imd_grade` | Authoritative `lifecycle_phase` | Previous `selection_rationale` | Corrected `selection_rationale` | Mismatch Reason |
|---|---|---|---|---|---|---|
| `bt_row_5126` | `2018_13` (`GAJA`) | `SCS` | `middle` | `2018 BOB VSCS middle (GAJA peak day)` | `2018 BOB SCS middle (GAJA intensifying phase)` | Rationale claimed `VSCS` when row `bt_row_5126` (`2018-11-15 12:00 UTC`) is `SCS`. |
| `bt_row_5397` | `2019_07` (`KYAAR`) | `SUCS` | `early` | `2019 AS SUCS middle (KYAAR Super Cyclonic Storm)` | `2019 AS SUCS early (KYAAR Super Cyclonic Storm)` | Rationale claimed `middle` when row rank `25/74` (`frac=0.329 <= 0.33`) is `early`. |
| `bt_row_5853` | `2022_05` (`UNKNOWN`) | `D` | `single_or_short` | `2022 AS D early (short depression)` | `2022 AS D single_or_short (2-observation depression)` | Rationale said `early` instead of `single_or_short` (`c_obs = 2 <= 2`). |
| `bt_row_6134` | `2023_08` (`MIDHILI`) | `SCS` | `late` | `2023 BOB SCS middle (MIDHILI)` | `2023 BOB SCS late (MIDHILI)` | Rationale claimed `middle` when row rank `13/17` (`frac=0.75 > 0.67`) is `late`. |

## 3. Unchanged Verified Rows (14 of 18 Rows)
All remaining 14 rows (`2016_01`, `2016_02`, `2018_12`, `2019_02`, `2020_01`, `2020_03`, `2021_02`, `2021_03`, `2022_11`, `2023_03`, `2024_09`, `2024_11`, `2025_12`, `2025_15`) already matched `imd_grade` and `lifecycle_phase` accurately and were preserved unchanged.
