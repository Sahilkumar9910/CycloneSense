# CycloneAI — Phase 3B.3 Academic Acquisition Policy

## 1. Objective & Scope
CycloneAI targets **six-class tropical cyclone intensity classification (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`)** using calibrated INSAT infrared/water-vapour satellite imagery (`TIR1_BT`, `TIR2_BT`, `WV_BT` in Kelvin) and authoritative IMD best-track labels for an academic college presentation and project report (SIH 2026 PS 26070).

---

## 2. Hard 5 GB Storage Budget Policy
- **Hard Maximum Additional Raw HDF5 Limit:** `5.0 GB` (`5,000,000,000 bytes`).
- **Planned Acquisition Target:** `~4.0 GB` (`3.9379 GB` / `3.6674 GiB` across **`45` new granules**), preserving **`1.0621 GB` contingency reserve** for size variance (`worst_case_max = 4.3757 GB < 5.0 GB`).
- **Baseline Measurement Basis:** Mean observed `mdapi.py` full HDF5 sizes (`3DIMG_L1C_SGP = 86,666,216.5 B`, `3RIMG_L1C_SGP = 90,878,265.38 B`). Existing `8` original pilot (`~511.8 MB`) and `12` Phase 3B.1 (`~1,073.7 MB`) files do not count toward the new `5 GB` budget.
- **Cumulative Ledger Enforcement:** Executed via `validate_academic_storage_budget()` in `src/data/plan_phase3b3_academic.py` (hard failure if cumulative planned bytes exceed `5,000,000,000 B`). Actual downloaded byte sizes must be logged into the ledger after each batch before downloading the next batch.

---

## 3. Temporal Policy (`Policy A` Enforced for Primary Acquisition)
- **INSAT-3D (`3DIMG_L1C_SGP`):** Nearest `±30 min` candidate (`0.0 min` offset) assigned `temporal_role = EXACT_OR_NEAR_TARGET`.
- **INSAT-3DR (`3RIMG_L1C_SGP`):** Strictly **Policy A** (`-15.0 min` / `HH-1:45` nominal slot), assigned `temporal_role = BRACKETS_TARGET_TIME` because actual HDF5 sector scans span `T0 - ~14.4 min` through `T0 + ~12.5 min`. It is **never** labelled strictly pre-$T_0$.
- **`+15 min` (`POST_TARGET`) Granules Excluded:** Additional `+15 min` (`T0 + ~15.6m..T0 + ~42.5m`) candidates are **excluded** from the `5 GB` academic budget; existing Phase 3B.1 paired granules remain untouched.

---

## 4. Label & Anti-Leakage Governance
- **Six-Class Label Policy:** Preserves `imd_grade_original` (explicitly preserving `ESCS` vs `SuCS`) while normalizing `SuCS`/`ESCS -> ESCS+` (`5`), `VSCS -> 4`, `SCS -> 3`, `CS -> 2`, `DD -> 1`, `D -> 0`.
- **Forbidden Input Features:** `imd_grade_original`, `wind_speed`, and `central_pressure` are strictly retained as labels/metadata/evaluation references only and **forbidden** from model feature matrices (`X`).
- **Grouping & Split Policy:** Mandatory grouping by `cyclone_id` across all splits and cross-validation folds (`0` storm overlap). Reassesses Phase 3B.2's single split for the `61`-sample expanded dataset by keeping the held-out `8`-cyclone test partition (`13` samples) untouched and replacing the small `val` slice (`14` samples, `DD=1`, `SCS=1`) with **5-fold Stratified `GroupKFold`** inside the `27`-cyclone (`48`-sample) development pool (`train` `20` cyclones / `34` samples + `val` `7` cyclones / `14` samples).

---

## 5. Status & Unresolved Record Rules
- **MICHAUNG (`2023_09`) Excluded:** Because `bt_row_6139` vs `bt_row_6140` (`2023-12-01 00:00 UTC`) conflict remains manually unresolved, the entire `2023_09` cyclone is excluded (`0` automatic selections).
- **Separate States:** `catalog_availability_status` (`CATALOG_AVAILABLE_VERIFIED` vs `AVAILABILITY_NOT_CHECKED`), `download_status` (`NOT_DOWNLOADED`), and `validation_status` (`NOT_VALIDATED`) stay strictly independent.
