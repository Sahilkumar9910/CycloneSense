# MOSDAC Preprocessing & Storm-Cropping Readiness Report

## 1. Storm-Centred Cropping Readiness (`2023-06-06 00:00 UTC`)
- **IMD Best Track Match (`data/processed/best_track.csv`):**
  - **Cyclone ID / Name:** `2023_03` / `BIPARJOY`
  - **Basin:** Arabian Sea (`AS`)
  - **IMD Timestamp:** `2023-06-06 00:00:00 UTC`
  - **Satellite Timestamp:** `2023-06-06 00:00:00 UTC`
  - **Time Difference:** `0.0 minutes` (strictly within `±30 min` tolerance)
  - **Storm Center (IMD):** `11.3° N, 66.0° E` (nearest grid pixel: row `1289`, col `1280` at `11.28688° N, 65.99804° E`)
  - **IMD Stage / Wind / Pressure:** `D` / `46.30 km/h` (`25 kt`) / `1000.0 hPa`
- **Requested `20° × 20°` Bounding Box:** `1.3° N – 21.3° N`, `56.0° E – 76.0° E`
- **Actual Discrete Grid Box:** `1.30249° N – 21.26970° N`, `56.00784° E – 75.98824° E`
- **Full-Resolution Pixel Slices:** `y[1001:1568]`, `x[1002:1559]` $\rightarrow$ **`567 × 557` pixels** (`315,819` pixels)
- **Channel Crop Completeness:**
  - `TIR1_BT`: `315,819 / 315,819` valid (`100.0%`), range `180.089 K – 299.153 K`
  - `TIR2_BT`: `315,819 / 315,819` valid (`100.0%`), range `180.089 K – 297.225 K`
  - `WV_BT`: `315,819 / 315,819` valid (`100.0%`), range `181.501 K – 259.013 K`

**Verdict:** `20° × 20°` storm-centred extraction is **fully feasible and verified** at native `~4 km` Mercator resolution with zero missing pixels. (No final training samples were generated or normalized yet, per Phase 7 constraints.)

## 2. Modular Preprocessing Pipeline Architecture Implemented & Prepared

| Stage | Module | Status | Notes |
|---|---|---|---|
| 1. HDF5 Reading | `src/data/mosdac_reader.py` | **Implemented** | Read-only `h5py` access, chunked numerical statistics, 2D slice reader |
| 2. Metadata & Channel Discovery | `src/data/mosdac_metadata.py` | **Implemented** | Verified vs. inferred metadata separation, CF `time` parsing, spectral channel detection |
| 3. Inspection CLI | `src/data/inspect_mosdac.py` | **Implemented** | Produces `reports/mosdac/inspection_summary.json` |
| 4. Calibration Verification | `src/preprocessing/satellite_calibration.py` | **Implemented** | Confirms L1C SGP `*_BT` datasets are pre-calibrated Kelvin (`K`); prevents double calibration |
| 5. Geolocation & Mercator Inverse | `src/preprocessing/geolocation.py` | **Implemented** | Exact WGS84 ellipsoidal Mercator inverse (`0.0°` corner error) + bbox-to-slice helper |
| 6. IMD Temporal Matching & Crop Readiness | `src/preprocessing/storm_cropping.py` | **Implemented** | `±30 min` IMD matching & `20° × 20°` readiness checks |
| 7. Quality Validation & Inventory | `src/data/validate_mosdac.py` | **Implemented** | PASS/WARNING/FAIL checks + `reports/mosdac/mosdac_file_inventory.csv` |
| 8. Visualization | `src/visualization/visualize_mosdac.py` | **Implemented** | Calibrated PNG generation under `reports/mosdac/visualizations/` |
| 9. Batch Cropping, Normalization, Dataset Fusion & ERA5 Integration | `src/preprocessing/` & `src/features/` | **Planned (Phase 4–7)** | To be activated after all 8 MOSDAC pilot `.h5` files are acquired and validated |

## 3. Blockers & Next Requirements Before Batch Extraction
1. Acquire and validate the **remaining 7 pilot timestamps** in `data/interim/mosdac_pilot_manifest.csv` (3 more for `2023_03 BIPARJOY` and 4 for `2025_02 UNKNOWN`).
2. Confirm whether `INSAT-3DR` (`3RIMG_L1C_SGP`) files downloaded for 2025 (or fallback slots) use the exact same CF-1.6 Mercator schema or include explicit `Latitude`/`Longitude` arrays, and extend `geolocation.py` if 3DR differs.
3. Regenerate `data/interim/mosdac_manifest.csv` against the audited **37-cyclone pool** (`data/interim/selected_cyclones_classification_identity_checked.csv`, 825 observations) rather than the legacy 30-cyclone subset before full acquisition.
