# MOSDAC Spectral Channel Analysis Report

**Inspected File:** `data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`

## 1. Band Availability Summary
| Standard INSAT-3D Imager Band | Present in File? | HDF5 Dataset Path |
|---|---|---|
| `TIR1` (Thermal Infrared 1) | **Yes** | `/TIR1_BT` |
| `TIR2` (Thermal Infrared 2) | **Yes** | `/TIR2_BT` |
| `WV` (Water Vapour) | **Yes** | `/WV_BT` |
| `VIS` (Visible) | **No** | — |
| `MIR` (Mid-Wave Infrared) | **No** | — |
| `SWIR` (Short-Wave Infrared) | **No** | — |

The suffix `_B346` in the downloaded filename corresponds to the subset containing only **TIR1, TIR2, and WV** — which matches the three channels required by `data/interim/mosdac_pilot_manifest.csv` (`channels_required = "TIR1,TIR2,WV"`).

## 2. Detailed Channel Specifications

### `/TIR1_BT` — Thermal Infrared 1 Brightness Temperature
- **Dimensions & Dtype:** `(1, 3207, 3062)` (`[time, Y, X]`), `float32`, chunked `(1, 101, 96)`, `gzip` level 6
- **Central Wavelength / Bandwidth:** `10.8288 µm` / `1.0 µm`
- **Nominal Resolution:** `4.0 km`
- **Units & Physical Quantity:** `K` (Calibrated Brightness Temperature)
- **Observed Valid Range:** `180.089 K` to `300.794 K` (mean `272.148 K`, std `22.690 K`)
- **Fill Value:** `_FillValue = -999.0` (`0` fill pixels, `0` NaNs)
- **Calibration Attributes:** `bits_per_pixel = 10`, `invert = "true"`, `radiance_units = "mW.cm-2.sr-1.micron-1"`, `lab_radiance_scale_factor = 0.00162628`, `lab_radiance_add_offset = -0.0199235`, `lab_radiance_quad = -3.8403e-07` (plus GSICS variants)

### `/TIR2_BT` — Thermal Infrared 2 Brightness Temperature
- **Dimensions & Dtype:** `(1, 3207, 3062)` (`[time, Y, X]`), `float32`, chunked `(1, 101, 96)`, `gzip` level 6
- **Central Wavelength / Bandwidth:** `11.9593 µm` / `1.0 µm`
- **Nominal Resolution:** `4.0 km`
- **Units & Physical Quantity:** `K` (Calibrated Brightness Temperature)
- **Observed Valid Range:** `180.089 K` to `299.152 K` (mean `270.521 K`, std `21.484 K`)
- **Fill Value:** `_FillValue = -999.0` (`0` fill pixels, `0` NaNs)
- **Calibration Attributes:** `bits_per_pixel = 10`, `invert = "true"`, `radiance_units = "mW.cm-2.sr-1.micron-1"`, `lab_radiance_scale_factor = 0.00143043`, `lab_radiance_add_offset = -0.0176359`, `lab_radiance_quad = -2.6063e-07` (plus GSICS variants)

### `/WV_BT` — Water Vapour Brightness Temperature
- **Dimensions & Dtype:** `(1, 3207, 3062)` (`[time, Y, X]`), `float32`, chunked `(1, 101, 96)`, `gzip` level 6
- **Central Wavelength / Bandwidth:** `6.8841 µm` / `0.6 µm`
- **Nominal Resolution:** `4.0 km` (L1C SGP resampled onto the 4 km Mercator sector grid)
- **Units & Physical Quantity:** `K` (Calibrated Brightness Temperature)
- **Observed Valid Range:** `179.887 K` to `264.275 K` (mean `240.785 K`, std `10.689 K`)
- **Fill Value:** `_FillValue = -999.0` (`0` fill pixels, `0` NaNs)
- **Calibration Attributes:** `bits_per_pixel = 10`, `invert = "true"`, `radiance_units = "mW.cm-2.sr-1.micron-1"`, `lab_radiance_scale_factor = 0.00084825`, `lab_radiance_add_offset = -0.00051525`, `lab_radiance_quad = -6.04138e-08` (plus GSICS variants)

## 3. Calibration Interpretation
- **Already Calibrated:** All three datasets (`TIR1_BT`, `TIR2_BT`, `WV_BT`) store **pre-calibrated Brightness Temperatures in Kelvin (`units = "K"`)** as `float32`, with root attribute `Radiometric_Calibration_Type = "LAB CALIBRATED"`.
- **Important Engineering Rule:** Do **not** apply `lab_radiance_scale_factor` / `add_offset` / `quad` to `*_BT` arrays — those coefficients describe the conversion from 10-bit raw `GreyCount` (`0..1023`) to radiance. Downstream preprocessing should mask `_FillValue == -999.0` and use the Kelvin values directly.
