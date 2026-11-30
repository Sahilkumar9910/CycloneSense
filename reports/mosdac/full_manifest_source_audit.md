# CycloneAI — Phase 2 Source Audit Report

## 1. Recalculated Baseline Verification
- **Selected Cyclones (`selected_cyclones_classification_identity_checked.csv`):** `37` unique `cyclone_id`s / `37` unique `system_group_id`s.
- **IMD Best Track Observations (`data/processed/best_track.csv`):** **`825`** rows matching those 37 cyclones.
- **Basins (Cyclones):** Standardized `BOB = 26`, `AS = 11` (raw codes: `BOB = 26`, `AS = 10`, `ARB = 1` [`2016_02`]).
- **Missing Values in Source Fields:** `0` nulls in `timestamp_utc`, `latitude`, `longitude`, `wind_kmh`, `pressure_hpa`, and `imd_grade`.

## 2. Source Discrepancies Discovered During Audit
1. **Conflicting Duplicate IMD Record (`2023_09 MICHAUNG`, `2023-12-01 00:00:00`):** Found `2` conflicting rows in `best_track.csv` (`bt_row_6139` vs `bt_row_6140`), verified in the original 2023 IMD Excel sheet where the row following `2023-12-01 1800` was mistyped as `2023-12-01 0000` (`10.5°N, 84.1°E, DD, 55.56 km/h, 998 hPa`). **Action:** Neither row was dropped or altered; both are preserved and flagged `AMBIGUOUS` / `PENDING_MANUAL_REVIEW` via `find_nearest_imd_observation()`.
2. **Stringified `pandas.Series` in Legacy `name` Column:** Found `337` rows across 15 cyclones (years 2019–2021, 2024) where `ingest_imd.py` matched `'Unnamed'` columns via `'name' in c`. **Action:** Source CSVs were left unmodified; clean names were deterministically parsed from `validated_name` while keeping all `18` unnamed systems strictly as `UNKNOWN`.
3. **Minor Standardization Variants:** Raw basin `ARB` (`2016_02`, 9 rows) normalized to `AS` (with `basin_raw` preserved); raw grade `SuCS` (`25` rows) normalized to `SUCS` (with `imd_grade_raw` preserved).

## 3. Legacy `mosdac_manifest.csv` Audit (Before Replacement)
- Legacy 30-cyclone manifest was previously superseded.
