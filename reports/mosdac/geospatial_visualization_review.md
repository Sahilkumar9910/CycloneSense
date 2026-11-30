# CycloneAI — Geospatial Visualization & IMD Matching Review

## 1. Root Cause of Previous Geographic Visualization Distortion
- **Projection of Native MOSDAC L1C SGP Grids:** CF-1.6 **WGS84 Ellipsoidal Mercator** (`semi_major_axis = 6378137.0 m`, `semi_minor_axis = 6356752.3142 m`, `longitude_of_projection_origin = 75.0°E`, `standard_parallel = 0.0°`, `false_easting = 0.0 m`, `false_northing = 0.0 m`).
- **Why Previous `imshow()` Distorted Latitude:** While Mercator `X` is linear in longitude ($X = a \cdot (\lambda - \lambda_0)$), Mercator `Y` is **non-linear** in latitude:
  $$Y(\phi) = a \ln\!\left[\tan\left(\frac{\pi}{4} + \frac{\phi}{2}\right)\left(\frac{1 - e\sin\phi}{1 + e\sin\phi}\right)^{e/2}\right]$$
- Passing `extent=[lon_min, lon_max, lat_min, lat_max]` to `matplotlib.pyplot.imshow()` stretched rows linearly in latitude rather than linearly in Mercator `Y`.
- **Measured Full-Sector Error Before Fix (`50°S–50°N`):**
  - At `25.0°N` (row `889`, true `24.9917°N`), linear `imshow()` placed the pixel at `22.2707°N` (**`2.721°` / ~302 km error**).
  - At `11.3°N` (`BIPARJOY`, 2023-06-06 00:00 UTC), linear `imshow()` placed the pixel at `9.7941°N`, creating a **`1.4927°` (~166 km) marker-to-imagery offset** against the `11.3°N` plotted marker.

---

## 2. Corrected Coordinate Transformation & Plotting Method (Task 2)
We implemented the preferred **native projected-coordinate plotting** method without resampling or altering any brightness temperature arrays:
1. **Native Projected Extent (`src/preprocessing/geolocation.py`):**
   - Added `MercatorGrid.xy_extent_for_slices()` computing outer pixel edges `[x_left, x_right, y_bottom, y_top]` directly from HDF5 `/X` (`-6,122.57 km` to `+6,122.57 km`) and `/Y` (`-6,413.52 km` to `+6,413.52 km`) in **kilometers**.
2. **Forward Geodetic-to-Mercator Transformation (`MercatorGrid.latlon_to_xy`):**
   - Implemented `_forward_ellipsoidal_mercator()` using the exact WGS84 ellipsoid parameters from `/Projection_Information` (round-trip inverse/forward precision `< 1e-9°`).
   - All IMD storm-centre coordinates `(imd_latitude, imd_longitude)`, `20° × 20°` crop box bounds, and secondary geographic reference ticks (`Longitude °E`, `Latitude`) are projected into the identical Mercator `(X, Y)` kilometer frame before plotting.
3. **Conformal Aspect & Resampling Policy (`src/visualization/visualize_mosdac.py`):**
   - `ax.set_aspect("equal", adjustable="box")` preserves conformal Mercator local shapes.
   - **Resampling Method:** **None** (no reprojection onto a geographic grid). Combined 3-channel storm crops are rendered at **native `~4.0 km` resolution** (`display_decimation = 1`); full-sector overview PNGs use `2×` stride display decimation (`~8.0 km` display step) strictly for image file sizing while retaining exact outer pixel-edge Mercator bounds.
   - Underlying native `.npz` crops and raw `.h5` files remain completely untouched.

---

## 3. Display Resolution & Marker Alignment Verification
- **Full-Sector Channels (`TIR1_BT`, `TIR2_BT`, `WV_BT`):** `1604 × 1531` displayed pixels (`2×` decimation of `3207 × 3062` native `4.0 km` grid), exact `[-6124.57, 6124.57, -6415.52, 6415.52]` km extent.
- **Combined 3-Channel Storm Crops:** Native `4.0 km` pixel grids (`567×557` to `622×556` px) rendered at `display_decimation = 1`.
- **Marker Alignment Check:** Automated unit tests confirm that for `BIPARJOY` (`11.3°N, 66.0°E`) and `2025_02` (`21.3°N, 88.3°E`), the forward-projected `(c_x, c_y)` falls within `≤ 0.5` pixel (`≤ 2.0 km`) of the nearest `/X, /Y` pixel center and aligns identically with the storm's convective center in both full-sector and `20° × 20°` crop plots.

---

## 4. IMD Matching Safeguards (`src/preprocessing/storm_cropping.py`)
`find_nearest_imd_observation()` now returns explicit, unambiguous statuses (`MATCHED`, `AMBIGUOUS`, `OUTSIDE_TOLERANCE`, `INVALID_COORDINATES`, `MISSING_TIMESTAMP`, `NO_CYCLONE_RECORD`):
- Rejects missing/unparseable satellite or IMD timestamps.
- Validates finite `latitude ∈ [-90, 90]` and `longitude ∈ [-180, 360]`.
- Detects duplicate IMD records: safely collapses identical duplicates with a warning, and flags conflicting duplicates or tied nearest candidates as `AMBIGUOUS` rather than guessing.
- Keeps IMD matching tolerance (`±30 min`) decoupled from satellite acquisition logic and preserves all 8 pilot matches (`2023_03` at `0.0 min`, `2025_02` at `15.0 min`).

---

### 5. Limitations
1. Secondary degree ticks on the top/right axes reflect exact Mercator-projected positions (`Y` spacing widens poleward), so tick spacing on the right latitude axis is visibly non-uniform (which is physically accurate for Mercator).
2. Full-sector PNGs use `2×` display decimation for rendering efficiency; scientific feature extraction must always read the native `.npz` crops or `.h5` arrays, never PNGs.
3. Because Mercator scale varies with $\cos(\phi)$, native `20° × 20°` crops vary in pixel height (`567–622` rows) across cyclone latitudes.
