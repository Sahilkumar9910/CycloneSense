# MOSDAC Satellite Visualization Report

**Visualization Script:** `src/visualization/visualize_mosdac.py`  
**Output Directory:** `reports/mosdac/visualizations/`

## 1. Generated Visualizations

| File | Channel(s) | View Type | Scientific Scaling & Units |
|---|---|---|---|
| `3DIMG_06JUN2023_0000_TIR1_BT_full_sector.png` | `TIR1_BT` (`10.83 µm`) | Full Mercator sector (`20°E–130°E`, `50°S–50°N`) | Calibrated Brightness Temperature (`K`), inverted `inferno_r` (`~180–305 K`), `2×` display decimation |
| `3DIMG_06JUN2023_0000_TIR2_BT_full_sector.png` | `TIR2_BT` (`11.96 µm`) | Full Mercator sector (`20°E–130°E`, `50°S–50°N`) | Calibrated Brightness Temperature (`K`), inverted `inferno_r` (`~180–305 K`), `2×` display decimation |
| `3DIMG_06JUN2023_0000_WV_BT_full_sector.png` | `WV_BT` (`6.88 µm`) | Full Mercator sector (`20°E–130°E`, `50°S–50°N`) | Calibrated Brightness Temperature (`K`), inverted `cividis_r` (`~180–264 K`), `2×` display decimation |
| `3DIMG_06JUN2023_0000_BIPARJOY_20x20_preview.png` | `TIR1_BT`, `TIR2_BT`, `WV_BT` | Full-resolution `20° × 20°` readiness preview (`567 × 557` px) | Calibrated Brightness Temperature (`K`), centered on IMD `BIPARJOY` (`11.3°N, 66.0°E`) |
| `3DIMG_06JUN2023_0000_channel_bt_distributions.png` | `TIR1_BT`, `TIR2_BT`, `WV_BT` | Valid Kelvin probability density histograms | Calibrated Brightness Temperature (`K`) |

## 2. Visual Verification Observations
- **Geolocation Alignment:** Coastlines and landmasses (Indian subcontinent, Arabian Peninsula, Horn of Africa, Southeast Asia) align accurately with the derived Mercator lat/lon axes.
- **Cyclone Signature:** At `2023-06-06 00:00:00 UTC` (stage `D`, `46.3 km/h`), developing convective cloud clusters of Cyclone **Biparjoy** (cold cloud tops `~180–210 K`) appear cleanly inside the `20° × 20°` dashed bounding box centered on IMD `(11.3°N, 66.0°E)` in the Arabian Sea across all three channels.
- **No Arbitrary Rescaling:** Original Kelvin brightness temperatures (`units = K`) are preserved and labeled with verified units; `_FillValue (-999.0)` masking is active.
