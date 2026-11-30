# CycloneAI — Phase 3A.1: INSAT-3DR Temporal Tie Analysis

## 1. Purpose
During Phase 3A, all **4** representative `INSAT-3DR` (`3RIMG_L1C_SGP`) targets in 2024–2025 returned **two competing catalog granules** at equal absolute offsets (`-15.0 min` and `+15.0 min`) relative to 3-hourly IMD synoptic timestamps (`HH:00:00 UTC`). This report preserves both candidates, documents verified catalog vs. HDF5 scan-time semantics, and evaluates temporal matching policies without guessing.

---

## 2. Competing INSAT-3DR Granules Preserved (All 4 Sample Targets)

| Target ID (`cyclone_id`) | IMD Target UTC | Product ID | Previous Granule (`-15.0 min`) | Prev Catalog `<updated>` / `<dc:date>` | Next Granule (`+15.0 min`) | Next Catalog `<updated>` / `<dc:date>` |
|---|---|---|---|---|---|---|
| `bt_row_6207` (`2024_09`, `UNKNOWN`) | `2024-10-13 12:00:00 UTC` | `3RIMG_L1C_SGP` | `3RIMG_13OCT2024_1145_L1C_SGP_V01R00.h5` | `2024-10-13T11:45:00Z` (`11:45Z / 12:15Z`) | `3RIMG_13OCT2024_1215_L1C_SGP_V01R00.h5` | `2024-10-13T12:15:00Z` (`12:15Z / 12:45Z`) |
| `bt_row_6214` (`2024_11`, `DANA`) | `2024-10-24 00:00:00 UTC` | `3RIMG_L1C_SGP` | `3RIMG_23OCT2024_2345_L1C_SGP_V01R00.h5` | `2024-10-23T23:45:00Z` (`23:45Z / 00:15Z`) | `3RIMG_24OCT2024_0015_L1C_SGP_V01R00.h5` | `2024-10-24T00:15:00Z` (`00:15Z / 00:45Z`) |
| `bt_row_6380` (`2025_12`, `UNKNOWN`) | `2025-10-26 12:00:00 UTC` | `3RIMG_L1C_SGP` | `3RIMG_26OCT2025_1145_L1C_SGP_V01R00.h5` | `2025-10-26T11:45:00Z` (`11:45Z / 12:15Z`) | `3RIMG_26OCT2025_1215_L1C_SGP_V01R00.h5` | `2025-10-26T12:15:00Z` (`12:15Z / 12:45Z`) |
| `bt_row_6477` (`2025_15`, `Ditwah`) | `2025-11-29 12:00:00 UTC` | `3RIMG_L1C_SGP` | `3RIMG_29NOV2025_1145_L1C_SGP_V01R00.h5` | `2025-11-29T11:45:00Z` (`11:45Z / 12:15Z`) | `3RIMG_29NOV2025_1215_L1C_SGP_V01R00.h5` | `2025-11-29T12:15:00Z` (`12:15Z / 12:45Z`) |

*(All 8 catalog entries carry `<summary>: Level1 IMAGER 6 channel data of TIR1, TIR2, WV, VIS, SWIR, MIR Bands in Mercator projection` and `<georss:box>: 20.0,-50.0,130.0,50.0`.)*

---

## 3. Verified Scan-Time Semantics & Limitations
Cross-checking the live OpenSearch Atom entries against our 4 downloaded 2025 `INSAT-3DR` pilot HDF5 files (`3RIMG_29MAY2025_0015`, `0315`, `1815`, `0615`):
1. **What `<updated>` and `<dc:date>` Represent:**
   - `<updated>` (e.g., `2025-05-29T00:15:00Z`) equals the **nominal slot start time** (`Acquisition_Time_in_GMT = 0015`).
   - `<dc:date>` (e.g., `2025-05-29T00:15:00Z/2025-05-29T00:45:00Z`) denotes the **nominal 30-minute acquisition slot**.
2. **Actual Physical Scan Timing inside Downloaded `INSAT-3DR` HDF5 Files:**
   - `Acquisition_Start_Time` begins **`+35 seconds`** after nominal slot start (`HH:15:35 UTC`).
   - `Acquisition_End_Time` finishes **`~26.90 minutes`** later (`HH:42:28` to `HH:42:29 UTC`).
   - **Implication for `-15 min` (`HH-1:45`) vs `+15 min` (`HH:15`):**
     - A **`-15 min` (`HH-1:45`)** slot physically scans from **`T_0 - 14m25s`** to **`T_0 + 12m29s`** (midpoint **`T_0 - 0m58s`**, bracketing the IMD synoptic timestamp $T_0$!).
     - A **`+15 min` (`HH:15`)** slot physically scans from **`T_0 + 15m35s`** to **`T_0 + 42m29s`** (midpoint **`T_0 + 29m02s`**, occurring entirely **after** $T_0$!).
3. **Unverified Scan-Line Limitation (Explicitly Stated):**
   - `3RIMG_L1C_SGP` HDF5 files store sector-level `Acquisition_Start_Time` and `Acquisition_End_Time`, **not** per-pixel or per-latitude scan-line timestamps. Thus, the exact minute at which a cyclone at `10°N–25°N` is imaged within the `26.90 min` scan cannot be verified solely from L1C SGP metadata without L1B line-time calibration tables.

---

## 4. Evaluation of Temporal Matching Policies (A vs. B vs. C)
- **Policy A — Earlier Observation (`-15.0 min`, `HH-1:45`):**
  - *Contemporaneous Classification (`imd_grade` at $T_0$):* Physically centered near $T_0$ (midpoint `~T_0 - 1 min`, `<dc:date>` brackets `[T_0 - 15m, T_0 + 15m]`).
  - *Future Intensity-Change Prediction ($T_0 \to T_0 + \Delta t$):* **Zero post-$T_0$ leakage risk** at the nominal timestamp (`-15 min <= 0`), and even accounting for the `26.9 min` scan duration it completes by `T_0 + 12.5 min` (with northern tropical latitudes likely imaged at or before $T_0$).
  - *Pilot Consistency Trade-off:* The 4 existing 2025 `2025_02` pilot files were manually downloaded at `+15 min` (`00:15, 03:15, 18:15, 06:15`), so adopting Policy A strictly would require either downloading the `-15 min` counterparts for `2025_02` or documenting a pilot offset difference.
- **Policy B — Later Observation (`+15.0 min`, `HH:15`):**
  - *Contemporaneous Classification:* Physically shifted `~15.6–42.5 min` *after* $T_0$ (less contemporaneous than `-15 min`, though still within `±30 min` nominal tolerance).
  - *Future Intensity-Change Prediction:* Uses satellite observations captured **15.6 to 42.5 minutes after** $T_0$. While still `~2.3–2.7 hours` prior to a `T_0 + 3h` target, it strictly occurs after $T_0$ and introduces mild post-synoptic temporal leakage relative to $T_0$.
  - *Pilot Consistency:* Matches the 4 existing 2025 pilot files, **but pilot convenience alone is not a sufficient scientific justification**.
- **Policy C — Retain Both Candidates (`-15.0 min` & `+15.0 min`) During Catalog/Audit & Defer Final Tie-Break (or Test Sensitivity):**
  - *Storage & Acquisition Impact:* Only `139` remaining `INSAT-3DR` targets (`2024–2025`) exist out of `815` total (`~17%` of unchecked targets; retaining both adds at most `139` files $\approx 8.9\text{ GB}$).
  - *Scientific Benefit:* Eliminates premature tie-breaking, allows empirical verification of `-15 min` vs `+15 min` scan-start times on actual HDF5 metadata, and enables a clean sensitivity check between contemporaneous classification and causal forecasting without data loss.

**Recommendation:** Do **not** auto-approve `+15 min` solely from pilot precedent. Recommend **Policy A (`-15.0 min`)** as the causally preferred single-granule rule for intensity forecasting, OR **Policy C (retain both `-15` and `+15` catalog records/granules for the 139 `INSAT-3DR` targets)** if `~8.9 GB` additional storage is acceptable — pending explicit user ratification prior to Phase 3B download.
