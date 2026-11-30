# Phase 5D.1 — External `.npz` Upload Test Fixture Audit

## 1. Selected Existing Processed Fixture

- **Exact Project-Relative File Path:**
  `data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz`
- **File Size & Integrity:** `1,023,007` bytes | `SHA256 = c0573a38a1f23df6ea85c2eacac3ab2e6437c3cba2d1292683d652657ef6db04`
- **Training-Set Isolation (`EXTERNAL INPUT` Eligibility):**
  - Present in Protocol A (`42` observations): **No (`False`)**
  - Cyclone `2021_02` present among the `30` Protocol A training cyclones: **No (`False`)**
  - Originates from the earlier Phase 3B.1 acquisition (`queue_id = P3B1_03`, INSAT-3D L1C `3DIMG_L1C_SGP`, `hdf5_filename = 3DIMG_17MAY2021_0000_L1C_SGP_V01R00.h5`).

---

## 2. Array Schema, Spatial Coverage & Kelvin Bounds Verification

Validated directly against the on-disk `.npz` archive and `validate_npz_input()`:

| Array Key | Shape | Dtype | Finite / Valid Coverage | Minimum Value | Maximum Value | Mean Value |
| :--- | :--- | :--- | :---: | ---: | ---: | ---: |
| `TIR1_BT` | `(587, 557)` | `float32` | `100.00%` (`326,959 / 326,959` px) | `180.08902` K | `300.25208` K | `268.00146` K |
| `TIR2_BT` | `(587, 557)` | `float32` | `100.00%` (`326,959 / 326,959` px) | `180.08928` K | `298.85632` K | `265.14893` K |
| `WV_BT` | `(587, 557)` | `float32` | `100.00%` (`326,959 / 326,959` px) | `185.33450` K | `262.53333` K | `239.76854` K |
| `lat_1d` | `(587,)` | `float64` | `100.00%` finite | `8.50742` °N | `28.47624` °N | `18.68995` °N |
| `lon_1d` | `(557,)` | `float64` | `100.00%` finite | `61.50604` °E | `81.48644` °E | `71.49624` °E |
| `valid_mask` | `(587, 557)` | `bool` | `100.00%` `True` (`0` invalid px) | — | — | — |

- Prior Phase 3B.1 audit parity ([phase3b1_calibration_verification.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b1_calibration_verification.csv) & [phase3b1_geolocation_verification.csv](file:///c:/vscode/projects/Supervised/reports/mosdac/phase3b1_geolocation_verification.csv)): `verification_status = PASS`, `mask_parity_ok = True`, `double_calibration_detected = False`, `max_corner_discrepancy_deg = 0.0`, `viz_center_max_diff_km = 0.0`.
- Phase 4/5 input validation check (`validate_npz_input()`): **`validation_status = PASSED`**.

---

## 3. Documented Storm Metadata & Centre Bounds Check

From [mosdac_phase3b1_manifest.csv](file:///c:/vscode/projects/Supervised/data/interim/mosdac_phase3b1_manifest.csv) and [best_track.csv](file:///c:/vscode/projects/Supervised/data/processed/best_track.csv):
- **Cyclone ID / Name:** `2021_02` / **Tauktae**
- **IMD Source Record ID:** `bt_row_5808`
- **IMD Timestamp (UTC):** `2021-05-17 00:00:00`
- **IMD Classification Reference (Ground Truth):** `ESCS` (maps to `ESCS+` in 6-class taxonomy)
- **Documented Storm Centre Coordinates:**
  - `centre_latitude` = **`18.5`** °N (lies strictly inside crop latitude bounds `[8.50742, 28.47624]` °N; distinct from `lat_1d` midpoint/mean `18.69` °N)
  - `centre_longitude` = **`71.5`** °E (lies strictly inside crop longitude bounds `[61.50604, 81.48644]` °E; `imd_center_inside_crop = True`)

---

## 4. Legitimate Source Category & Reference for External Upload Testing

- **Centre Source Category:** `IMD_BEST_TRACK`
- **Centre Source Reference:**
  `IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)`
- **Justification:** Both storm-centre coordinates (`18.5°N, 71.5°E`) come verbatim from the audited IMD Best-Track record `bt_row_5808` linked to `P3B1_03` in `data/interim/mosdac_phase3b1_manifest.csv` and `reports/mosdac/phase3b1_geolocation_verification.csv`. Selecting `IMD_BEST_TRACK` with this exact record reference accurately documents provenance while keeping user-entered upload coordinates tagged `USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED` by the Phase 4D pipeline.

*(No datasets were modified, renamed, or moved; no models were retrained; inference code was untouched; and Phase 5D.1 stops here prior to running external upload testing.)*
