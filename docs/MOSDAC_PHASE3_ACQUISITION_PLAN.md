# CycloneAI — Phase 3 MOSDAC Acquisition Plan

## 1. Current Acquisition Readiness
- **Total Manifest Targets:** `825` (across `37` independent cyclones, 2016–2025)
  - Already downloaded, validated, & cropped (Pilot): **`8`** (`4` `INSAT-3D` 2023 + `4` `INSAT-3DR` 2025)
  - Pending manual IMD resolution (`2023_09 MICHAUNG`): **`2`**
  - Remaining targets to acquire in Phase 3B: **`815`** (`678` `INSAT-3D` `3DIMG_L1C_SGP` + `139` `INSAT-3DR` `3RIMG_L1C_SGP`)
- **Estimated Storage Volume:** Based on the 8 downloaded `_B346.h5` pilot files (`~60.4–70.9 MB`, mean `~64.0 MB`), acquiring `815` `_B346` thermal/WV files requires **`~52 GB`** (vs. `~70+ GB` for full 6-band granules).

## 2. Pre-Acquisition Gate (Required Approvals Before Phase 3B)
1. **Ratify `INSAT-3DR` `±15 min` Tie-Break Policy:** Explicitly approve preferring **`+15.0 min` (`HH:15`)** over `-15.0 min` (`HH-1:45`) for `3RIMG_L1C_SGP` targets (consistent with the 4 validated 2025 pilot files and avoiding pre-observation temporal leakage).
2. **Resolve `2023_09 MICHAUNG` (`2023-12-01 00:00:00 UTC`):** Review original IMD 2023 Excel sheet rows 289 & 294 (`bt_row_6139` vs `bt_row_6140`) before ordering satellite data for that timestamp.
3. **User MOSDAC Credentials:** Configure registered MOSDAC credentials in `mdapi`'s `config.json` strictly outside the repository (`.env` / untracked user directory).

## 3. Staged Phase 3B Acquisition Execution Plan
1. **Stage 1 — Full Catalog Check (`0` downloads):** Run `datasets.atom` across all `815` targets (using the approved `INSAT-3DR` tie-break policy) to populate `archive_availability_status` and exact target filenames before submitting download orders.
2. **Stage 2 — Wave-Based Download (`_B346` HDF5):**
   - **Wave 1 (Extreme & Rare Classes, `SUCS` + `ESCS` + `VSCS`):** Prioritize `2019–2021` and `2023` major storms (`KYAAR`, `AMPHAN`, `FANI`, `TAUKTAE`, `YAAS`, `TITLI`, `GAJA`, `VAYU`, `BIPARJOY`) to validate high-intensity feature pipelines early.
   - **Wave 2 (`SCS` + `CS`):** Acquire mid-tier systems (`2016–2025`).
   - **Wave 3 (`D` + `DD`):** Acquire remaining depressions/deep depressions (`2016–2025`).
   - Respect MOSDAC user quotas (documented 5,000 files/day max; our total is `815` files, easily fitting within 1–2 controlled batches).
3. **Stage 3 — Automated Validation & Cropping Gate:**
   - Place downloaded `.h5` files in `data/raw/mosdac/`.
   - Run `src/data/validate_mosdac_batch.py` (`TIR1_BT`, `TIR2_BT`, `WV_BT` presence, `0` NaN/corrupt check, `0.0°` Mercator corner check, `±30 min` matching).
   - Run storm-centred `20° × 20°` NPZ crop extraction only for validated files.
   - Update `data/interim/mosdac_manifest.csv` (`AVAILABLE_VERIFIED`, `MATCHED`, `EXTRACTED`) only after actual file verification passes.
