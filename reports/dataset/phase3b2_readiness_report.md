# CycloneAI — Phase 3B.2 Training-Ready Dataset Readiness Report

## 1. Executive Summary
- **Phase Status:** **Design & Pilot Index Validated (`PASS`)** — metadata-only pilot contract implemented, verified across all 12 calibrated crops, and cyclone-level group split plan built across all 37 audited systems.
- **Scope Preserved:** Zero additional MOSDAC downloads, zero ERA5 downloads, zero model training, and zero edits to raw HDF5s, NPZ crops, the 825-row baseline manifest, the 37-cyclone selection, or the original 8 pilot files.

---

## 2. Pilot Index & Label Readiness (`12` Samples / `8` Targets / `8` Cyclones)
- **Canonical Index:** `data/interim/cycloneai_pilot_dataset_index.csv` (`12` unique `sample_id` rows linking `12` unique `mosdac_metaid` granules and `12` calibrated Kelvin `.npz` files; `0` missing files, `0` duplicate keys, `100.0%` valid pixels across all 3 channels `TIR1_BT`, `TIR2_BT`, `WV_BT`).
- **Temporal Role Distribution:**
  - `EXACT_OR_NEAR_TARGET`: `4` (`INSAT-3D` `0.0m`: `2016_01`, `2019_07`, `2021_02`, `2023_08`)
  - `BRACKETS_TARGET_TIME`: `4` (`INSAT-3DR` `-15.0m` scanning `T0-14.4m..T0+12.5m`: `2024_09`, `2024_11`, `2025_12`, `2025_15`)
  - `POST_TARGET`: `4` (`INSAT-3DR` `+15.0m` scanning `T0+15.6m..T0+42.5m`: `2024_09`, `2024_11`, `2025_12`, `2025_15`)
- **Label Coverage (`D`, `DD`, `CS`, `SCS`, `VSCS`, `ESCS+`):**
  - Pilot 12 crops: `D: 4`, `CS: 3`, `SCS: 3`, `ESCS+: 2` (`1` `ESCS` + `1` `SuCS`), **`DD: 0`, `VSCS: 0`**.
  - Full 37-cyclone baseline (`825` obs): `D: 233`, `DD: 128`, `CS: 195`, `SCS: 58`, `VSCS: 126`, `ESCS+: 85` (`60` `ESCS` + `25` `SUCS`).

---

## 3. Group Split Readiness (`37` Independent Cyclones)
- Recommended **Stratified Group Split** (`cyclone_id` strictly disjoint across `train=22`, `val=7`, `test=8` cyclones; stratified by `max_class_merged`):
  - Every split (`train`, `val`, `test`) includes observations across **all 6 normalized intensity stages (`D`..`ESCS+`)**.
  - Rejects unstratified group-random splitting (risk of `0` `ESCS+` in val/test) and chronological 2024–2025 holdout (`0` `ESCS+` & `0` `VSCS` in 2024–2025).

---

## 4. Prediction Task Readiness Verdict

| Task | Verdict | Key Blocker / Prerequisite for Training |
|---|---|---|
| Intensity Classification (`D..ESCS+`) | **CONTRACT_READY** | Expand beyond 12-crop pilot (`DD=0, VSCS=0`) via approved Phase 3B.3 acquisition + extract tabular/spatial IR/WV features |
| Future Intensity Change ($\Delta V_{max}$) | **NOT_YET_FEASIBLE** | Needs multi-timestep sequences per cyclone, strict exclusion of `POST_TARGET` inputs, and harmonized target horizon (`+6h`/`+12h`/`+24h`) |
| Development-Stage Trajectory | **NOT_YET_FEASIBLE** | Needs sequential multi-hour observations per storm |
| Multi-Source Satellite + ERA5 Fusion | **NOT_YET_FEASIBLE** | Awaits Phase 5 Copernicus CDS ERA5 acquisition (`SST`, `MSLP`, `10m U/V`, `850/200 hPa` shear) |

---

## 5. Gate Conditions Before Phase 3B.3
1. Approve the dataset schema contract (`docs/TRAINING_DATASET_CONTRACT.md`) and 6-class label mapping (`SuCS`/`ESCS` $\rightarrow$ `ESCS+`).
2. Confirm Policy A (`-15m` single-granule) vs. Policy C (`-15m` + `+15m` sensitivity retention) for the remaining `139` `INSAT-3DR` targets.
3. Resolve `2023_09 MICHAUNG` (`bt_row_6139` vs. `bt_row_6140`) from authoritative 2023 IMD sheets before full ingestion.
4. Proceed to controlled Phase 3B.3 bulk MOSDAC retrieval & feature extraction (covering `DD`, `VSCS`, and full multi-timestep sequences).
