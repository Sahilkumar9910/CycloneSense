# CycloneAI — Phase 3A: MOSDAC Archive Availability Audit

## 1. Objective & Protected Baseline
This audit evaluated live MOSDAC catalog availability on a representative sample of unchecked targets from `data/interim/mosdac_manifest.csv` without performing bulk downloads. All baselines remain untouched:
- **37** selected cyclone systems (`selected_cyclones_classification_identity_checked.csv`)
- **825** IMD Best Track observations (`best_track.csv`)
- **8** verified pilot HDF5 files (`data/raw/mosdac/`) and **8** native `.npz` crops (`data/processed/mosdac_pilot/crops/`)
- **2** unresolved `2023_09 MICHAUNG` (`2023-12-01 00:00:00 UTC`) records (`AMBIGUOUS` / `PENDING_MANUAL_REVIEW`)

## 2. Representative Sample Selection (`phase3a_sample_targets.csv`)
Selected **18** `AVAILABILITY_NOT_CHECKED` targets (`2` per active study year across `2016, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025`), excluding the 8 pilot rows and 2 ambiguous `MICHAUNG` rows:
- **Candidate Satellites:** `14` `INSAT-3D` (`3DIMG_L1C_SGP`, 2016–2023) and `4` `INSAT-3DR` (`3RIMG_L1C_SGP`, 2024–2025).
- **Basins:** `10` Bay of Bengal (`BOB`) and `8` Arabian Sea (`AS`).
- **Intensity Stages Covered:** All 7 IMD stages (`D=4, CS=4, SCS=4, ESCS=2, VSCS=2, SUCS=2` — note `DD` already covered in pilot & rest of manifest).
- **Lifecycle Phases Covered:** `early` (3), `middle` (10), `late` (4), `single_or_short` (1).

## 3. Live MOSDAC OpenSearch Catalog Results (`phase3a_availability_results.csv`)
Every target was queried against `https://mosdac.gov.in/apios/datasets.atom` (`HTTP 200` on all 18 queries) and filtered strictly within `±30 minutes`:
- **`AVAILABLE_VERIFIED` (Catalog Search Verified, Not Yet Downloaded):** **`14 / 18`**
  - All `14 / 14` `INSAT-3D` (`3DIMG_L1C_SGP`) targets across `2016–2023` matched an exact **`0.0 min` offset** granule (`HH:00` / `HH:30` cadence matches 3-hourly IMD synoptic times identically).
- **`PENDING_MANUAL_REVIEW` (Competing Equal-Offset Granules):** **`4 / 18`**
  - All `4 / 4` `INSAT-3DR` (`3RIMG_L1C_SGP`) targets in `2024–2025` returned **two** valid granules per target at exact **`-15.0 min`** (`HH-1:45`) and **`+15.0 min`** (`HH:15`) offsets (e.g., `3RIMG_13OCT2024_1145_L1C_SGP_V01R00.h5` and `3RIMG_13OCT2024_1215_L1C_SGP_V01R00.h5`).
  - Per Phase 3A strict ambiguity rules, equal-offset competing results were flagged `PENDING_MANUAL_REVIEW` rather than silently choosing one.
- **`UNAVAILABLE_VERIFIED`:** **`0 / 18`** (granules existed for 100% of sampled timestamps across 2016–2025).
- **Downloaded in Sample:** **`0 / 18`** (authenticated portal/cart order required; search verification is strictly separated from downloaded-file verification).

## 4. Key Feasibility Findings & Required Policy Decisions Before Phase 3B
1. **High Archive Continuity:** `3DIMG_L1C_SGP` (2016–2023) and `3RIMG_L1C_SGP` (2024–2025) both demonstrate 100% temporal coverage across all 18 sampled cyclone timestamps from May 2016 through November 2025.
2. **INSAT-3DR `±15 min` Tie-Breaking Rule Needed:** Because `INSAT-3DR` scans at `HH:15` and `HH:45`, every 3-hourly IMD synoptic target (`HH:00`) has competing `-15 min` and `+15 min` granules. Adopting an explicit deterministic tie-break rule (recommended: **`+15.0 min` post-synoptic `HH:15`**, matching the 4 validated 2025 pilot files) must be approved before Phase 3B.
3. **Authentication & Subset Verification:** OpenSearch confirms catalog existence and `Level1 IMAGER 6 channel` metadata, while `B346` band subsetting (`TIR1_BT`, `TIR2_BT`, `WV_BT`) and file-level HDF5 integrity can only be confirmed after authenticated download via MOSDAC `uops` or `mdapi.py`.
