# CycloneAI — Phase 3B.2 Pilot Index Validation Report

- **Generated (UTC):** 2026-11-26 16:14:35 UTC
- **Validation Outcome:** **`PASS`** (`0` errors, `2` methodology warnings)
- **Pilot Index Path:** `data/interim/cycloneai_pilot_dataset_index.csv` (`12` rows)
- **Unique IMD Targets / Cyclones in Pilot:** `8` targets across `8` cyclones
- **Proposed Group Split Pool:** `37` independent cyclones (`0` cross-split cyclone overlap)

## Checks Executed
1. Unique `sample_id`, `satellite_granule_id`, `satellite_filename`, and `crop_file_path`: **`PASS`**
2. `INSAT-3DR` `-15m` (`BRACKETS_TARGET_TIME`) vs `+15m` (`POST_TARGET`) separation across 4 targets: **`PASS`**
3. Best-track referential integrity (`imd_source_row_id`, coordinates, grade mapping) & Kelvin NPZ checks (`TIR1_BT`, `TIR2_BT`, `WV_BT` in `[160 K, 340 K]`): **Verified**
4. Cyclone-level split disjointness & 6-class representation across `train`/`val`/`test`: **Verified**

## Temporal Role & Class Counts (12-Row Pilot Index)
- **Temporal Roles:** `{"EXACT_OR_NEAR_TARGET": 4, "BRACKETS_TARGET_TIME": 4, "POST_TARGET": 4}`
- **Classification Labels:** `{"D": 4, "CS": 3, "SCS": 3, "ESCS+": 2}`

## Warnings Preserved
- 4 INSAT-3DR observations have temporal_role=POST_TARGET (physical scan T0+15.6m..T0+42.5m); exclude them from strict pre-T0 causal forecasting inputs.
- Unnamed/SOURCE_NAME_ERROR cyclones are retained transparently without synthetic renaming.
