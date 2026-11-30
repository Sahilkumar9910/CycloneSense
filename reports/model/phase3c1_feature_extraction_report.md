# CycloneAI — Phase 3C.1 Feature Extraction Report (Phase 3C.3 Revalidated)

- **Generated (UTC):** `2026-11-27 16:32:02 UTC`
- **Protocol A Feature Matrix:** [phase3c1_feature_matrix_42.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3c1_feature_matrix_42.csv) (`42` rows × `37` physical features; excludes `ACAD_05`, `ACAD_10`, `ACAD_31`).
- **Protocol B Feature Matrix:** [phase3c1_feature_matrix_43.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3c1_feature_matrix_43.csv) (`43` rows × `37` physical features; includes `ACAD_05` tagged `TEMPORAL_POST_TARGET_ANOMALY_PLUS30`).
- **Native Resolution & Calibration Preserved:** All `43` NPZ crops verified at native `557–608 × 556–557` px (`TIR1_BT`, `TIR2_BT`, `WV_BT` in Kelvin `K`; zero `224×224` resizing).

## 1. Pixel Quality, Radial Origin & Annulus Verification

- **Extraction Failures:** `0` (`43/43` `SUCCESS`).
- **Invalid / Masked Pixels Inside Crops:** `0` across all `43` crops (`100.0%` valid pixels in every crop).
- **Missing Feature Values (`NaN` / non-finite):** Protocol A = `0`, Protocol B = `0`.
- **Radial Origin Audit (`verified_imd_centre_metadata`):** The `.npz` crop files store 1D `lat_1d` / `lon_1d` coordinate vectors extracted via discrete Mercator `bbox_to_slices(c_lat ± 10°, c_lon ± 10°)` (`src/preprocessing/storm_cropping.py`) and omit scalar centre coordinates. Comparing the NPZ bounding midpoint against the verified IMD storm centre (`centre_latitude`, `centre_longitude` in the Phase 3B.4 manifest) shows discrete grid-rounding + Mercator nonlinearity offsets up to `0.01481°` lat and `0.00967°` lon. Phase 3C.3 anchors all radial distances (`r_deg = hypot(lat - c_lat, (lon - c_lon) * cos(c_lat))`) at the **verified IMD storm centre** (`43/43`), without ever exposing raw coordinates as features.
- **Outer Radial Annulus Correction (`5.0° < r <= 10.0°`):** `outer_r5_10` strictly bounds `r_deg > 5.0` and `r_deg <= 10.0` (`182,868–209,545` valid pixels per sample), excluding `56,897–66,674` square-corner pixels per sample with `r_deg > 10.0°`. Both `tir1_outer_r5_10_mean_k` and `tir1_radial_contrast_outer_minus_core_k` use this exact bounded annulus.
- **Leakage Guard:** Excluded `cyclone_id`, `cyclone_name`, timestamps, file names, IMD grades, raw latitude/longitude coordinates, wind, pressure, and fold IDs from `FEATURE_COLUMNS`.

## 2. Physical Feature Definitions (`37` Features)

| Group | Count | Feature Names | Physical Interpretation |
|---|---:|---|---|
| Domain Kelvin Summary (`TIR1`, `TIR2`, `WV`) | `21` | `*_mean_k, *_std_k, *_min_k, *_q10_k, *_median_k, *_q90_k, *_max_k` | Cloud-top / ambient temperature levels and dynamic spread in `K` across 10.8 μm, 12.0 μm, and 6.8 μm bands |
| Storm-Centred Radial Structure | `9` | `tir1_core_r2_{mean,min,std}_k`, `tir1_collar_r2_5_mean_k`, `tir1_outer_r5_10_mean_k`, `tir1_radial_contrast_outer_minus_core_k`, `tir1_inner5_cold_fraction_220k`, `tir1_inner5_deep_cold_fraction_200k`, `wv_core_r2_mean_k` | Dvorak-inspired core (`r<=2°`) vs bounded outer annulus (`5°<r<=10°`) thermal contrast, deep convective cloud coverage (`<=220 K`, `<=200 K`), and core WV warmth |
| Inter-Channel Differences | `4` | `diff_tir1_minus_tir2_mean_k`, `diff_tir1_minus_tir2_core_r2_mean_k`, `diff_tir1_minus_wv_mean_k`, `diff_tir1_minus_wv_core_r2_mean_k` | Split-window cirrus optical depth vs thick CDO (`TIR1 - TIR2`) and tropopause penetration (`TIR1 - WV`) |
| Spatial Texture & Symmetry | `3` | `tir1_grad_mag_mean_k_per_px`, `tir1_grad_mag_core_r2_mean_k_per_px`, `tir1_core_r3_quadrant_asymmetry_k` | Native-grid BT gradient sharpness (eye/eyewall rim) and 4-quadrant azimuthal thermal asymmetry |

## 3. Feature Summary Ranges Across Primary Dataset (`Protocol A, n=42`)

| Feature | Min | Median | Max | Mean ± Std |
|---|---:|---:|---:|---|
| `tir1_min_k` | `179.859` | `180.089` | `195.840` | `180.687 ± 2.584` |
| `tir1_mean_k` | `243.540` | `267.326` | `287.554` | `265.396 ± 11.009` |
| `tir1_core_r2_mean_k` | `185.011` | `219.878` | `280.815` | `227.181 ± 23.605` |
| `tir1_radial_contrast_outer_minus_core_k` | `-14.737` | `45.277` | `76.599` | `41.696 ± 24.809` |
| `tir1_inner5_cold_fraction_220k` | `0.062` | `0.232` | `0.753` | `0.259 ± 0.149` |
| `wv_core_r2_mean_k` | `197.252` | `219.361` | `242.776` | `221.237 ± 11.236` |
| `diff_tir1_minus_tir2_core_r2_mean_k` | `-2.627` | `1.055` | `4.022` | `0.915 ± 1.764` |
| `diff_tir1_minus_wv_core_r2_mean_k` | `-19.030` | `4.774` | `39.133` | `5.944 ± 13.475` |
| `tir1_grad_mag_core_r2_mean_k_per_px` | `0.974` | `2.947` | `4.421` | `2.924 ± 0.799` |
| `tir1_core_r3_quadrant_asymmetry_k` | `3.927` | `15.456` | `37.123` | `17.681 ± 8.799` |
