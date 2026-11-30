# CycloneAI — Phase 2 Full Manifest Quality Report

- **Generated (UTC):** 2026-11-26 08:39:48 UTC
- **Manifest Path:** `data/interim/mosdac_manifest.csv`
- **Total Acquisition Targets:** **`825`** across **`37`** independent cyclones.

## 1. Archive Availability & Matching Status Summary
| Metric | Category | Count |
|---|---|---|
| Archive Availability | `AVAILABILITY_NOT_CHECKED` | `815` |
| Archive Availability | `AVAILABLE_VERIFIED` | `8` |
| Archive Availability | `PENDING_MANUAL_REVIEW` | `2` |
| Matching Status | `UNMATCHED` | `815` |
| Matching Status | `MATCHED` | `8` |
| Matching Status | `AMBIGUOUS` | `2` |
| Proposed Candidate Product (Era Strategy, Unverified) | `3DIMG_L1C_SGP` | `682` |
| Proposed Candidate Product (Era Strategy, Unverified) | `3RIMG_L1C_SGP` | `143` |

> **Candidate vs. Actual Distinction:** `candidate_satellite` / `candidate_product_identifier` indicate the proposed study-era product choice only (not confirmed archive availability). `satellite` and `product_identifier` remain `null` unless independently verified from an acquired file (`8` verified pilot rows).

## 2. Verified Satellite Offset Distribution
- Verified observations with actual satellite files: `8` (`{'+0.0_min': 4, '+15.0_min': 4}`).
- All `815` unchecked targets have explicit `null` values for `satellite`, `product_identifier`, `satellite_observation_timestamp_utc`, `satellite_filename`, and `satellite_offset_minutes` (zero fabricated filenames or offsets).

## 3. Intensity-Stage & Basin Distribution (825 Observations)

| Stage | Observations | % Obs | Cyclones | BOB Obs | AS Obs | Available Verified | Not Checked | Manual Review |
|---|---|---|---|---|---|---|---|---|
| `D` | 233 | 28.24% | 37 | 122 | 111 | 4 | 228 | 1 |
| `DD` | 128 | 15.52% | 24 | 93 | 35 | 2 | 125 | 1 |
| `CS` | 195 | 23.64% | 19 | 143 | 52 | 0 | 195 | 0 |
| `SCS` | 58 | 7.03% | 12 | 34 | 24 | 0 | 58 | 0 |
| `VSCS` | 126 | 15.27% | 9 | 26 | 100 | 0 | 126 | 0 |
| `ESCS` | 60 | 7.27% | 5 | 35 | 25 | 2 | 58 | 0 |
| `SUCS` | 25 | 3.03% | 2 | 8 | 17 | 0 | 25 | 0 |

## 4. Essential Metadata Null Check
- Null count across all 13 essential identity/IMD/target columns: `cyclone_id=0`, `cyclone_name=0`, `basin=0`, `imd_grade=0`, `imd_timestamp_utc=0`, `imd_latitude=0`, `imd_longitude=0`, `imd_wind_kmh=0`, `imd_pressure_hpa=0`, `imd_source_record_id=0`, `satellite_target_timestamp_utc=0`, `candidate_satellite=0`, `candidate_product_identifier=0`

## 5. Unresolved Data-Quality Concerns Requiring Review Before Phase 3 Bulk Download
1. **Live MOSDAC Portal/API Availability:** `815 / 825` targets remain `AVAILABILITY_NOT_CHECKED` because live MOSDAC credentials/downloads are out of scope for Phase 2.
2. **`2023_09 MICHAUNG` Duplicate `2023-12-01 00:00:00 UTC`:** `2` rows (`bt_row_6139`, `bt_row_6140`) are held in `PENDING_MANUAL_REVIEW` / `AMBIGUOUS` due to the upstream IMD 2023 Excel date typo.
3. **Sparse `SUCS` Class:** Only `2` independent systems (`25` observations, `3.03%`) exist in the 37-cyclone pool; downstream ML must still merge `SUCS` into `ESCS+` (`5` systems, `85` obs) per `DESIGN.md`.
