# CycloneAI — Phase 3B Acquisition Policy

## 1. Product Selection Rules
- **INSAT-3D (`2016-05` to `2023-12`):** Primary candidate `3DIMG_L1C_SGP` (82.0°E, `HH:00`/`HH:30` cadence).
- **INSAT-3DR (`2024-01` to `2025-12`):** Primary candidate `3RIMG_L1C_SGP` (74.0°E, `HH:15`/`HH:45` cadence).
- **Alternate Platform Substitution Rule:** Never silently substitute `INSAT-3D` for `INSAT-3DR` or vice versa. Any fallback requires documented catalog unavailability (`UNAVAILABLE_VERIFIED`) on the primary candidate and explicit provenance recording.
- **Required Band Subset:** `TIR1_BT`, `TIR2_BT`, `WV_BT` (`_B346` HDF5 subset or full 6-band L1C SGP containing those 3 channels).

## 2. Timestamp Matching & Equal-Offset Ambiguity Rules
- **Tolerance:** `±30 minutes` around `satellite_target_timestamp_utc` (`imd_timestamp_utc`), kept separate from IMD source matching rules.
- **Timestamp Preservation:** Always record actual catalog/HDF5 observation timestamps (`satellite_observation_timestamp_utc`) and signed offsets (`satellite_offset_minutes`); never overwrite actual times with nominal target times.
- **Equal-Offset Ambiguity Handling (`INSAT-3DR` `±15 min` Tie):**
  - Any equal-offset competing granules within `±30 min` MUST be flagged `AMBIGUOUS` / `PENDING_MANUAL_REVIEW` unless an approved deterministic policy is active.
  - **Pending Ratification Gate:** Before Phase 3B bulk acquisition begins on `2024–2025` `INSAT-3DR` targets, the project lead must ratify **Policy A (`-15.0 min` causal pre-synoptic)**, **Policy B (`+15.0 min` pilot-aligned)**, or **Policy C (retain both `-15` and `+15` granules)** from `reports/mosdac/phase3a1_matching_policy_comparison.csv`. Until ratified, `INSAT-3DR` ties remain `PENDING_MANUAL_REVIEW`.
- **1-to-1 File Assignment:** A single downloaded file may not be silently assigned to multiple targets without an explicit multi-storm policy.

## 3. Future-Information & Leakage Safeguards
- For intensity-change forecasting ($T_0 \to T_0 + \Delta t$), records with `satellite_offset_minutes > 0` (especially `INSAT-3DR` `+15 min` scans running `T_0 + 15m35s` to `T_0 + 42m29s`) must carry their exact `satellite_offset_minutes` and `Scan_end_UTC` so downstream ML pipelines can enforce strict causal filtering or sensitivity checks.
- Never allow current IMD `wind_kmh` or `pressure_hpa` into contemporaneous stage classification features.

## 4. Download Verification & HDF5 Validation Requirements
Every downloaded file placed in `data/raw/mosdac/` must pass `src/data/validate_mosdac_batch.py` before being marked acquired/validated:
1. Opens cleanly in read-only `h5py` (no corrupt/truncated downloads).
2. Contains `TIR1_BT`, `TIR2_BT`, `WV_BT` (`float32`, `units = K`, `_FillValue = -999.0`).
3. Uniform 3D shape `[1, 3207, 3062]` and valid Kelvin ranges (no double calibration).
4. Valid CF-1.6 WGS84 Mercator projection (`Projection_Information`, `X`, `Y`) with corner discrepancy `< 0.01°`.
5. Filename, root attrs, and CF `time` dataset agree on UTC timestamp, and match manifest within `±30 min`.

## 5. Handling Unavailable Granules, Auth Failures & Unresolved Records
- **Unavailable Granules (`0` catalog matches in `±30 min`):** Mark `UNAVAILABLE_VERIFIED` with exact OpenSearch URL/HTTP 200 evidence; check alternate platform only diagnostically unless explicitly approved.
- **Authentication / Network / Quota Failures:** Keep credentials strictly outside Git (`.env` or untracked `mdapi` `config.json`). Failed downloads must be logged with error details and remain `AVAILABILITY_NOT_CHECKED` or `DOWNLOAD_FAILED` (never marked validated).
- **`2023_09 MICHAUNG` (`2023-12-01 00:00:00 UTC`):** Both conflicting rows (`bt_row_6139`, `bt_row_6140`) remain `PENDING_MANUAL_REVIEW` until explicitly resolved against authoritative IMD records.

## 6. Manifest Status Governance (Catalog vs. Downloaded File)
- `CATALOG_SEARCH_ONLY` / `AVAILABILITY_NOT_CHECKED`: Never label an un-downloaded OpenSearch result as a downloaded or validated file. In Phase 3B acquisition tracking, distinguish **catalog search verified** (metadata exists on MOSDAC) from **downloaded & HDF5-validated** (`ACQUIRED_VERIFIED` / `AVAILABLE_VERIFIED` with local `satellite_filename`, `validation_status`, and `crop_status`).
- `UNAVAILABLE_VERIFIED`: Confirmed absent in live MOSDAC catalog query.
- `PENDING_MANUAL_REVIEW`: Equal-offset ambiguity (`INSAT-3DR` `±15 min` until ratified) or IMD source conflict (`MICHAUNG`).
