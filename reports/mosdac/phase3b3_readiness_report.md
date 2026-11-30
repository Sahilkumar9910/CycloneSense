# CycloneAI — Phase 3B.3 Acquisition Readiness Report

## 1. Audit & Reconciliation Summary
- **Baseline Audited Pool:** `825` IMD best-track observations across `37` independent cyclones (`mosdac_manifest.csv`).
- **Completed & Immutable Pilots:** `8` unique targets (`8` `_B346.h5`) in original 2023+2025 pilot + `8` unique targets (`12` full-granule HDF5s) in Phase 3B.1 pilot (`16` unique targets covered, `20` HDF5 files verified).
- **Remaining Eligible Unique Targets:** **`807`** (`672` `INSAT-3D` + `135` `INSAT-3DR`), plus **`2`** excluded `2023_09 MICHAUNG` rows (`bt_row_6139`, `bt_row_6140`).
- **Existing Artifacts Untouched:** `0` downloads executed, `0` changes to `mosdac_manifest.csv` (`815` `AVAILABILITY_NOT_CHECKED` preserved), `0` changes to pilot HDF5/NPZ files, `0` model training, `0` ERA5 downloads.

---

## 2. Candidate Granule Count & Measured Storage Assumptions
Based on real on-disk Phase 3B.1 `mdapi.py` file sizes (`3DIMG_L1C_SGP` mean `86,666,216.5 B`, `3RIMG_L1C_SGP` mean `90,878,265.38 B`, `phase3b1` `.npz` mean `1,059,455.67 B`):
- **Policy A (`-15.0 min` `BRACKETS_TARGET_TIME` for `3DR`):** **`807` granules** = **`65.67 GiB` (`70.51 GB`)** raw HDF5 + `~0.855 GB` NPZ crops.
- **Policy C (Both `-15m` & `+15m` retained for `3DR`):** **`942` granules** = **`77.09 GiB` (`82.78 GB`)** raw HDF5 + `~0.998 GB` NPZ crops (`+135` files / `+11.43 GiB` / `+12.27 GB` delta).
- *(Manual UOPS `_B346` subsetting would require `~51.10 GB` Policy A / `~59.87 GB` Policy C, but `mdapi.py` only retrieves full 6-band granules.)*

---

## 3. Potential Temporal Leakage & Risk Mitigations
1. **`POST_TARGET` (`+15m`) Exposure:** Retaining `+15m` scans (`T0 + ~15.6m..T0 + ~42.5m`) under Policy C introduces post-$T_0$ leakage if included in intensity-change prediction inputs or mixed unlabelled into training. Mitigation: hard assertion `temporal_role != 'POST_TARGET'` in any forecasting loader and separate single-arm selection in classification.
2. **Bracketing `T0` Misclassification:** Even Policy A `-15m` scans (`T0 - ~14.4m..T0 + ~12.5m`) cross `T0` and finish `~12.5 min` after `T0`, and L1C SGP lacks pixel scan-line timestamps. Mitigation: preserve `temporal_role = BRACKETS_TARGET_TIME` explicitly; never label `-15m` as strictly pre-`T0`.
3. **Sequential Forecasting Horizon Alignment:** Uneven post-2020 IMD spacing (`Tauktae`, `DANA`, `2024–2025` depressions) requires exact `+6h`/`+12h`/`+24h` matching rather than arbitrary "next observation" targets.
4. **MICHAUNG Contamination:** Retaining `bt_row_6139`/`bt_row_6140` out of automated acquisition prevents contradictory `D` vs `DD` labels at `2023-12-01 00:00 UTC`.

---

## 4. Approval Gate (Stop Before Bulk Download)
Execution of `BATCH_1` (`23` targets) through `BATCH_4` awaits explicit user sign-off on:
1. Ratified `INSAT-3DR` policy choice (**Policy A** recommended at `70.51 GB` vs **Policy C** at `82.78 GB`).
2. Confirmation to launch `BATCH_1_REPRESENTATIVE` first (`23` targets / `~2.04 GB` Policy A or `~2.94 GB` Policy C) with open-catalog `gId` resolution prior to `mdapi.py` retrieval.
3. Confirmation on keeping `2023_09 MICHAUNG` (`bt_row_6139`, `bt_row_6140`) excluded pending external RSMC bulletin verification.
