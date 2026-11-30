# CycloneAI — MOSDAC Pilot Quality Report

**Pilot Scope:** 8 L1C Sector HDF5 observations covering `2023_03` (`BIPARJOY`, Arabian Sea, `INSAT-3D`) and `2025_02` (`UNKNOWN`, Bay of Bengal, `INSAT-3DR`).  
**Batch Validation Status:** **`8 / 8` Validated** (`0` missing, `0` failed; each file carries status `WARNING` solely for the two documented structural traits: `_B346` thermal/WV band subset and projection-derived geolocation).

---

## 1. Per-File Data Quality Summary

| Filename | Satellite | Actual Sat UTC | Scan Dur (min) | Matched Cyclone (Offset) | `TIR1_BT` (K) | `TIR2_BT` (K) | `WV_BT` (K) | Missing / NaN | Corner Error | Crop px (`20°×20°`) |
|---|---|---|---|---|---|---|---|---|---|---|
| `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5` | INSAT-3D | `2023-06-06 00:00:00` | `26.85` | `2023_03 BIPARJOY` (`0.0m`) | `180.09–300.79` | `180.09–299.15` | `179.89–264.28` | `0.0% / 0` | `0.0°` | `567 × 557` (`100%`) |
| `3DIMG_11JUN2023_0000_L1C_SGP_V01R00_B346.h5` | INSAT-3D | `2023-06-11 00:00:00` | `26.83` | `2023_03 BIPARJOY` (`0.0m`) | `180.09–301.71` | `180.09–299.88` | `179.89–266.53` | `0.0% / 0` | `0.0°` | `584 × 557` (`100%`) |
| `3DIMG_12JUN2023_0300_L1C_SGP_V01R00_B346.h5` | INSAT-3D | `2023-06-12 03:00:00` | `26.85` | `2023_03 BIPARJOY` (`0.0m`) | `180.09–318.31` | `180.09–316.38` | `179.89–267.93` | `0.0% / 0` | `0.0°` | `591 × 556` (`100%`) |
| `3DIMG_19JUN2023_0000_L1C_SGP_V01R00_B346.h5` | INSAT-3D | `2023-06-19 00:00:00` | `26.83` | `2023_03 BIPARJOY` (`0.0m`) | `180.09–301.50` | `180.09–300.38` | `179.89–266.87` | `0.0% / 0` | `0.0°` | `622 × 556` (`100%`) |
| `3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5` | INSAT-3DR | `2025-05-29 00:15:00` | `26.90` | `2025_02 UNKNOWN` (`15.0m`) | `179.86–301.23` | `179.93–299.28` | `179.69–268.59` | `0.0% / 0` | `0.0°` | `596 × 556` (`100%`) |
| `3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5` | INSAT-3DR | `2025-05-29 03:15:00` | `26.88` | `2025_02 UNKNOWN` (`15.0m`) | `179.86–310.59` | `179.93–310.00` | `179.69–267.97` | `0.0% / 0` | `0.0°` | `598 × 556` (`100%`) |
| `3RIMG_29MAY2025_1815_L1C_SGP_V01R00_B346.h5` | INSAT-3DR | `2025-05-29 18:15:00` | `26.90` | `2025_02 UNKNOWN` (`15.0m`) | `179.86–303.39` | `179.93–302.30` | `179.69–269.00` | `0.0% / 0` | `0.0°` | `605 × 556` (`100%`) |
| `3RIMG_30MAY2025_0615_L1C_SGP_V01R00_B346.h5` | INSAT-3DR | `2025-05-30 06:15:00` | `26.90` | `2025_02 UNKNOWN` (`15.0m`) | `179.86–324.95` | `179.93–323.45` | `179.69–270.14` | `0.0% / 0` | `0.0°` | `615 × 556` (`100%`) |

---

## 2. Channel Consistency & Calibration
- Every file contains identical spectral dataset names (`TIR1_BT`, `TIR2_BT`, `WV_BT`), `float32` dtype, `_FillValue = -999.0`, `units = K`, and `Radiometric_Calibration_Type = LAB CALIBRATED`.
- Daytime scans (`03:00`, `03:15`, `06:15 UTC`) exhibit higher warm-land brightness temperature maxima (`310.6–324.9 K`) than night/pre-dawn scans (`300.8–303.4 K`), consistent with diurnal land-surface heating.
- Optical/mid-IR bands (`VIS`, `MIR`, `SWIR`) are absent in all 8 `_B346` subset files, which satisfies the pilot manifest (`TIR1,TIR2,WV`).

---

## 3. INSAT-3D vs. INSAT-3DR Compatibility
Both platforms produce **identical CF-1.6 HDF5 container schemas** at L1C SGP (`(1, 3207, 3062)`, `4.0 km` Mercator sector, `lon_0 = 75.0°E`, `50°S–50°N`, `20°E–130°E`, identical `X`/`Y` coordinate vectors and `time` epoch), so the same reader and Mercator inverse geolocation module operate seamlessly on both. Verified sensor/orbital differences:
1. **Sub-satellite longitude:** `82.0°E` (INSAT-3D) vs. `74.0°E` (INSAT-3DR), slightly changing viewing azimuth/elevation angles (`Sat_Azimuth`, `Sat_Elevation`) without altering the resampled `75.0°E` Mercator grid.
2. **Central wavelengths:** `10.8288 / 11.9593 / 6.8841 µm` (INSAT-3D) vs. `10.7850 / 11.9660 / 6.8660 µm` (INSAT-3DR).
3. **10-bit calibration floor & radiance coefficients:** Slightly different lab/GSICS radiance polynomials and minimum BT floors (`~180.09 K` on 3D vs. `~179.86 K` on 3DR).
4. **Scan cadence:** INSAT-3D starts near `HH:00:02–07` (`0.0 min` offset to IMD), whereas INSAT-3DR starts at `HH:15:35` (`+15.0 min` offset to IMD, well within `±30 min`).

---

## 4. Geolocation Accuracy, Resolution & Crop Quality
- **Geolocation:** Explicit 2D `lat`/`lon` arrays are absent in all 8 files; inverse WGS84 ellipsoidal Mercator projection from `/Projection_Information`, `/X`, and `/Y` matches all declared sector corners to **`0.0°`** across all 8 files.
- **Spatial Resolution:** Native `~4.0 km` Mercator projection (`ΔX ≈ 4000.37 m`, `ΔY ≈ -4000.95 m`).
- **Missing Pixels:** `0` fill pixels (`-999.0`), `0` NaNs, and `0` Infs across every full-sector array (`9,819,834` px/channel) and every `20° × 20°` storm crop (`100.0%` valid coverage).
- **Crop Pixel Dimensions:** Because Mercator grid spacing in degrees varies with latitude ($\Delta\phi \propto \cos\phi$), a fixed `20° × 20°` geographic box yields `556–557` columns in longitude and `567–622` rows in latitude depending on cyclone latitude (`11.3°N` to `26.3°N`). Downstream CNN or fixed-shape models (if added later) will need explicit spatial resampling or grid-aware feature extraction, while native crops remain untouched here.

---

## 5. Timestamp Matching & Scientific Limitations
1. **Finite Scan Duration (`~26.83–26.90 min`):** Nominal timestamps (`HH:00` / `HH:15`) differ from physical pixel scan times across the sector by up to `~27 min`; both nominal time and scan start/end are preserved in metadata for future spatial-temporal analysis.
2. **INSAT-3DR `+15 min` Offset:** The 2025 `2025_02` observations occur `15 min` after IMD best-track synoptic times; this is valid under the `±30 min` tolerance, though fast-evolving convective tops can shift slightly over 15 minutes.
3. **Land-Influenced Late-Stage / Weak Systems:** `2023-06-19 00:00 UTC` (`BIPARJOY`, `26.3°N, 76.0°E`, post-landfall `D`) and `2025-05-30 06:15 UTC` (`2025_02`, `25.1°N, 90.2°E`, `D`) lie largely over land, so surface skin brightness temperatures inside the `20° × 20°` crop reflect diurnal land temperatures rather than ocean SST/background.
4. **No Visual-Only Inference:** Visual inspection confirms storm cloud-shield centering and coastline alignment; quantitative stage classification and intensity trends require the planned multi-source feature extraction and supervised modeling phases.
