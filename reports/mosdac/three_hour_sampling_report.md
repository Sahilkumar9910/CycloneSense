# CycloneAI — 3-Hour Sampling & Temporal Coverage Report

## 1. Synoptic Alignment
- **Total IMD Observations:** `825`
- **Off-3-Hour Synoptic Timestamps (`hour % 3 != 0` or `minute != 0`):** **`0`**
- All 825 IMD observations already align exactly with the 3-hour synoptic grid (`00, 03, 06, 09, 12, 15, 18, 21 UTC`). Zero timestamps were interpolated or fabricated.

## 2. Consecutive Observation Interval Distribution
| Interval | Count | Notes |
|---|---|---|
| `0h` | `1` | Duplicate timestamp (2023_09 Excel date typo) |
| `3h` | `590` | Standard 3-hour synoptic step |
| `6h` | `158` | Irregular synoptic gap preserved without interpolation |
| `9h` | `3` | Irregular synoptic gap preserved without interpolation |
| `12h` | `4` | Irregular synoptic gap preserved without interpolation |
| `18h` | `1` | Irregular synoptic gap preserved without interpolation |
| `21h` | `4` | Irregular synoptic gap preserved without interpolation |
| `24h` | `27` | Irregular synoptic gap preserved without interpolation |
| `NaN_first_obs` | `37` | Initial cyclone observation |

## 3. Tolerance Separation Policy
- **IMD Source Lookup Tolerance:** `±30 minutes` (used strictly to verify/match authoritative IMD records without guessing across duplicates).
- **Satellite Acquisition Tolerance:** `±30 minutes` around nominal `satellite_target_timestamp_utc`. Actual satellite times (`00:00` for INSAT-3D, `00:15`/`03:15`/`18:15`/`06:15` for INSAT-3DR) are preserved untouched.

## 4. Cyclones with Non-3h Gaps
- Total cyclones with `>3h` gaps: `36 / 37`.
