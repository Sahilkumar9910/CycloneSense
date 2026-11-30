# CycloneAI — Phase 3B.1 Policy C Temporal Comparison (`INSAT-3DR` `-15m` vs `+15m`)

- **Generated (UTC):** 2026-11-26 13:55:10 UTC
- **Scope:** Actual HDF5 scan-window and storm-centred Kelvin Brightness Temperature comparison across all **4** Phase 3A.1 `INSAT-3DR` targets (`8` acquired & validated granules).

| Target (`cyclone_id`) | IMD Target UTC | Role (`Offset`) | Filename | Actual Scan Start -> End (UTC) | Crop Shape | `TIR1_BT` Min / Mean / Max (K) | `WV_BT` Mean (K) | Cold Convective `<210K` (%) |
|---|---|---|---|---|---|---|---|---|
| `bt_row_6207` (`2024_09` UNKNOWN) | 2024-10-13 12:00:00 UTC | `earlier_minus15` (`-15m`) | `3RIMG_13OCT2024_1145_L1C_SGP_V01R00.h5` | 2024-10-13 11:45:33 UTC -> 2024-10-13 12:12:27 UTC | `577x557` | `179.9 / 277.31 / 311.4` | `242.61` | `4.00%` |
| `bt_row_6207` (`2024_09` UNKNOWN) | 2024-10-13 12:00:00 UTC | `later_plus15` (`+15m`) | `3RIMG_13OCT2024_1215_L1C_SGP_V01R00.h5` | 2024-10-13 12:15:33 UTC -> 2024-10-13 12:42:27 UTC | `577x557` | `179.9 / 276.74 / 309.9` | `242.45` | `4.27%` |
| `bt_row_6214` (`2024_11` DANA) | 2024-10-24 00:00:00 UTC | `earlier_minus15` (`-15m`) | `3RIMG_23OCT2024_2345_L1C_SGP_V01R00.h5` | 2024-10-23 23:45:33 UTC -> 2024-10-24 00:12:27 UTC | `587x557` | `179.9 / 263.35 / 295.5` | `239.73` | `4.61%` |
| `bt_row_6214` (`2024_11` DANA) | 2024-10-24 00:00:00 UTC | `later_plus15` (`+15m`) | `3RIMG_24OCT2024_0015_L1C_SGP_V01R00.h5` | 2024-10-24 00:15:33 UTC -> 2024-10-24 00:42:26 UTC | `587x557` | `179.9 / 263.69 / 296.6` | `240.04` | `4.66%` |
| `bt_row_6380` (`2025_12` UNKNOWN) | 2025-10-26 12:00:00 UTC | `earlier_minus15` (`-15m`) | `3RIMG_26OCT2025_1145_L1C_SGP_V01R00.h5` | 2025-10-26 11:45:36 UTC -> 2025-10-26 12:12:30 UTC | `576x557` | `179.9 / 269.23 / 309.9` | `240.81` | `4.77%` |
| `bt_row_6380` (`2025_12` UNKNOWN) | 2025-10-26 12:00:00 UTC | `later_plus15` (`+15m`) | `3RIMG_26OCT2025_1215_L1C_SGP_V01R00.h5` | 2025-10-26 12:15:36 UTC -> 2025-10-26 12:42:29 UTC | `576x557` | `179.9 / 269.10 / 307.2` | `240.93` | `4.63%` |
| `bt_row_6477` (`2025_15` Ditwah) | 2025-11-29 12:00:00 UTC | `earlier_minus15` (`-15m`) | `3RIMG_29NOV2025_1145_L1C_SGP_V01R00.h5` | 2025-11-29 11:45:38 UTC -> 2025-11-29 12:12:32 UTC | `565x556` | `189.5 / 279.66 / 300.2` | `244.14` | `0.45%` |
| `bt_row_6477` (`2025_15` Ditwah) | 2025-11-29 12:00:00 UTC | `later_plus15` (`+15m`) | `3RIMG_29NOV2025_1215_L1C_SGP_V01R00.h5` | 2025-11-29 12:15:39 UTC -> 2025-11-29 12:42:32 UTC | `565x556` | `188.8 / 279.65 / 299.6` | `244.17` | `0.43%` |

## Empirical Timing & Scientific Interpretation
1. **Verified Physical Scan Windows:** Across all 8 `INSAT-3DR` granules, `Acquisition_Start_Time` begins **`+33` to `+35` seconds** after nominal slot start and scans for **`~26.9` minutes**.
   - Every **`-15 min` (`HH-1:45`)** granule scans roughly `T0 - 14.4 min` through `T0 + 12.5 min` (**bracketing** the IMD synoptic timestamp `T0`).
   - Every **`+15 min` (`HH:15`)** granule scans roughly `T0 + 15.6 min` through `T0 + 42.5 min` (occurring **entirely after** `T0`).
2. **L1C SGP Verification Limitation:** Per-pixel scan-line timestamps are not stored in `3RIMG_L1C_SGP` HDF5 files, so exact minute-of-capture at cyclone latitude cannot be claimed beyond sector start/end bounds.
3. **Value of Retaining Both under Policy C Pilot:** Retaining all 8 granules preserves both causal pre-synoptic-bracketing inputs (`-15m`) and 2025-pilot-parity post-synoptic inputs (`+15m`) for downstream sensitivity testing.
