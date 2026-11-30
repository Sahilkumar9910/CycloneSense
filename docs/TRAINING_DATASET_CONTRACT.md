# CycloneAI — Training-Ready Dataset Contract (Phase 3B.2)

## 1. Purpose & Scope
This document defines the canonical sample-level dataset contract for CycloneAI (`SIH 2026 Problem Statement 26070`). The metadata-only index is materialized at `data/interim/cycloneai_pilot_dataset_index.csv` (`12` validated Phase 3B.1 satellite crop samples linked to `8` IMD synoptic observations across `8` independent cyclones), without duplicating large image arrays into CSV.

---

## 2. Primary Keys & Deterministic ID Generation
- **Canonical Row Granularity:** One row per distinct validated satellite crop observation (`crop_file_path` `.npz`).
- **Deterministic `sample_id` Formula:**
  `CYC_{cyclone_id}_{imd_source_row_id}_{role_code}_{satellite_granule_id}`
  where `role_code` is `N00` (`primary_nearest` / `INSAT-3D`), `M15` (`earlier_minus15` / `INSAT-3DR`), or `P15` (`later_plus15` / `INSAT-3DR`).
- **Referential Foreign Keys:**
  - `imd_source_row_id` (`bt_row_<idx>`) $\rightarrow$ `data/processed/best_track.csv` row index & `data/interim/mosdac_manifest.csv`
  - `cyclone_id` $\rightarrow$ `data/interim/selected_cyclones_classification_identity_checked.csv` and `data/interim/cycloneai_proposed_group_splits.csv`
  - `satellite_granule_id` (`mosdac_metaid`) & `satellite_filename` $\rightarrow$ `reports/mosdac/phase3b1_download_log.csv`
  - `crop_file_path` $\rightarrow$ `data/processed/mosdac_phase3b_pilot/crops/*.npz`

---

## 3. Canonical Sample Schema (Groups A–E + Split Assignment)

### Group A — Identity & Provenance
| Column | Type | Constraint / Policy |
|---|---|---|
| `sample_id` | `str` | Deterministic unique primary key |
| `cyclone_id` | `str` | `YYYY_NN` grouping key (`cyclone_id`) |
| `cyclone_name` | `str` | Cleaned name (`UNKNOWN` preserved honestly when unnamed) |
| `cyclone_identity_status` | `str` | `INDEPENDENT`, `UNKNOWN_NAME`, or `SOURCE_NAME_ERROR` |
| `imd_source_row_id` | `str` | Immutable `bt_row_<idx>` pointer into `best_track.csv` |
| `satellite_granule_id` | `str` | MOSDAC UOPS/OpenSearch unique granule ID (`metaid`) |
| `satellite_filename` | `str` | Exact raw HDF5 filename (`*_V01R00.h5`, never renamed) |
| `satellite_product_id` | `str` | `3DIMG_L1C_SGP` or `3RIMG_L1C_SGP` |
| `satellite_name` | `str` | `INSAT-3D` or `INSAT-3DR` |
| `source_file_path` | `str` | Relative path to immutable raw HDF5 file |
| `crop_file_path` | `str` | Relative path to calibrated `.npz` crop |
| `source_manifest_id` | `str` | `mosdac_phase3b1_manifest:<queue_id>` provenance key |

### Group B — Temporal Metadata
| Column | Type | Constraint / Policy |
|---|---|---|
| `imd_observation_time_utc` | `str` | Authoritative IMD target time (`YYYY-MM-DD HH:MM:SS UTC`) |
| `satellite_nominal_time_utc` | `str` | HDF5 root nominal UTC slot (`Acquisition_Date` + `Time`) |
| `satellite_scan_start_utc` | `str` | Actual `Acquisition_Start_Time` (UTC) |
| `satellite_scan_end_utc` | `str` | Actual `Acquisition_End_Time` (UTC) |
| `satellite_scan_midpoint_utc` | `str` | Verified midpoint `(scan_start + scan_end) / 2` (UTC) |
| `temporal_offset_minutes` | `float` | `nominal_sat - target_imd` in minutes (`0.0`, `-15.0`, `+15.0`) |
| `temporal_role` | `str` | `EXACT_OR_NEAR_TARGET`, `BRACKETS_TARGET_TIME`, `POST_TARGET`, or `UNKNOWN_TEMPORAL_ROLE` |
| `time_matching_status` | `str` | `MATCHED_WITHIN_30M_UNAMBIGUOUS` or `MATCHED_WITHIN_30M_POLICY_C_TIE_RETAINED` |

### Group C — Geographic Metadata
| Column | Type | Constraint / Policy |
|---|---|---|
| `imd_latitude`, `imd_longitude` | `float` | IMD storm center coordinates (°N, °E) |
| `crop_latitude_min`, `crop_latitude_max` | `float` | Verified crop latitude extent (°N) |
| `crop_longitude_min`, `crop_longitude_max` | `float` | Verified crop longitude extent (°E) |
| `storm_center_pixel_row`, `storm_center_pixel_col` | `int` | Nearest grid index inside crop (`lat_1d`, `lon_1d`) |
| `geolocation_method` | `str` | `WGS84 Mercator (lon_0=75E)` (CF-1.6 inverse) |
| `center_alignment_error` | `float` | Max nearest-pixel alignment offset (`<= 0.017674 deg` in pilot) |

### Group D — Satellite Feature Metadata
| Column | Type | Constraint / Policy |
|---|---|---|
| `channel_names` | `str` | `TIR1_BT,TIR2_BT,WV_BT` |
| `channel_units` | `str` | `K` (Kelvin only) |
| `crop_height`, `crop_width` | `int` | Native `20° × 20°` crop shape (`565–600 × 556–557 px`) |
| `data_type` | `str` | `float32` |
| `valid_pixel_percentage` | `float` | Valid non-fill pixel % (`100.0%` across all 12 pilot crops) |
| `fill_value_policy` | `str` | Raw `1023` & LUT `999.0` masked to `NaN` + boolean `valid_mask` |
| `calibration_method` | `str` | `IMG_*_uint16_to_IMG_*_TEMP_float32_Kelvin_LUT` |
| `calibration_status` | `str` | `VERIFIED_LUT_KELVIN_NO_DOUBLE_CAL` (`0.000000 K` LUT diff) |
| `geolocation_status` | `str` | Preserves HDF5 `WARNING (CF1.6_MERCATOR_CORNER_ERR_0.0_DEG)` |

### Group E & Split — IMD Labels & Proposed Partition
| Column | Type | Constraint / Policy |
|---|---|---|
| `imd_grade_original` | `str` | Exact raw label (`D`, `CS`, `SCS`, `ESCS`, `SuCS`, etc.) |
| `classification_label` | `str` | Normalized 6-class taxonomy (`D`..`ESCS+`, or `UNKNOWN`) |
| `classification_label_id` | `int` | `0..5` (`-1` for `UNKNOWN`) |
| `wind_speed`, `central_pressure` | `float` | Reference target telemetry (never model input for stage classification!) |
| `intensity_change_target`, `target_horizon_hours` | `float/NaN` | Populated **only** when a strictly valid causal future observation exists (`NaN` in current pilot) |
| `intensity_change_feasibility` | `str` | Explicit status (`NOT_YET_FEASIBLE_IN_PILOT_MIXED_CADENCE_AND_POST_T0`) |
| `proposed_split` | `str` | Cyclone-grouped `train` / `val` / `test` assignment |
