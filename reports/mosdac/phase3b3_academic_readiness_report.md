# CycloneAI — Phase 3B.3 Academic Acquisition Readiness Report

## 1. Executive Summary & Budget Compliance
- **Hard Limit:** `5.0 GB` (`5,000,000,000 bytes`) maximum new raw HDF5 data.
- **Proposed New Acquisition:** **`45` Policy A granules** (`36` `INSAT-3D` + `9` `INSAT-3DR` `-15m` `BRACKETS_TARGET_TIME`).
- **Expected Storage Footprint:** **`3.9379 GB` (`3.6674 GiB`)** — leaves **`1.0621 GB` contingency reserve** below `5.0 GB`.
- **Worst-Case Upper Bound:** **`4.3757 GB`** (if every file hit historical Phase 3B.1 maximum bytes) — **still `0.624 GB` below `5.0 GB`**.
- **Combined Primary Academic Dataset:** `16` verified pre-existing targets + `45` planned new targets = **`61` samples** across **`35 / 37` independent cyclones**.

---

## 2. Coverage Summary (`16` Existing + `45` Planned = `61` Combined)
- **Six-Class Balance (`cyclones per class`):**
  - `D`: `16` (`14` cyclones) | `DD`: `9` (`8` cyclones) | `CS`: `9` (`7` cyclones)
  - `SCS`: `9` (`7` cyclones) | `VSCS`: `9` (`7` cyclones) | `ESCS+`: `9` (`5` cyclones; raw `ESCS` & `SuCS` both represented)
- **Basins (`61` combined):** `BOB: 41` (`67.2%`), `AS: 20` (`32.8%`).
- **Platforms (`61` combined):** `INSAT-3D: 44` (`36` new), `INSAT-3DR: 17` (`9` new, all `BRACKETS_TARGET_TIME`, zero `+15m` `POST_TARGET`).
- **Temporal Roles (`45` new):** `EXACT_OR_NEAR_TARGET: 36`, `BRACKETS_TARGET_TIME: 9`.

---

## 3. Staged Batch Execution Summary ([phase3b3_acquisition_batches.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b3_acquisition_batches.csv))
1. **`BATCH_1_MISSING_CLASSES` (`16` granules / `14` cyclones / `1.3993 GB`):** `9 VSCS` + `7 DD` (closes `VSCS=0` gap immediately and brings `DD` to `9`).
2. **`BATCH_2_RARE_AND_BASIN` (`12` granules / `8` cyclones / `1.0442 GB`):** `7 SCS` + `5 ESCS+` (`2 SuCS` + `3 ESCS`).
3. **`BATCH_3_CYCLONE_DIVERSITY` (`17` granules / `17` cyclones / `1.4944 GB`):** `10 D` + `7 CS` across remaining uncovered cyclones (`9` pre-verified from Phase 3A OpenSearch).

---

## 4. Boundaries, Limitations & Pre-Download Gate
- **Untouched Assets:** `0` downloads executed, `0` ERA5 downloads, `0` models trained, baseline `825`-row manifest (`815` unchecked) untouched, `8` original pilot & `12` Phase 3B.1 files untouched, `2023_09 MICHAUNG` excluded without auto-resolution (`2022_04` is the sole additional unselected single-observation `D` system under the `45`-granule cap).
- **Pending Verification Step Before Batch 1 Download:** Pre-resolve `gId` (`mosdac_metaid`) identifiers via public MOSDAC OpenSearch for the `36` unchecked targets (`9` of `45` already have verified archive identifiers from Phase 3A) and obtain user approval to begin downloading **`BATCH_1_MISSING_CLASSES` (`16` granules, `~1.40 GB`)**.
