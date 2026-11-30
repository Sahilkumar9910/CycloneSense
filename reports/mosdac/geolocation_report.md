# MOSDAC Geolocation & Navigation Report

**Inspected File:** `data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`

## 1. Geolocation Mechanism
- **Explicit 2D Latitude/Longitude Arrays:** **Absent** (no `latitude` or `longitude` datasets exist in the HDF5 file).
- **Navigation / Projection Metadata:** **Present and Complete** under CF-1.6 conventions via:
  - `/Projection_Information` (grid mapping metadata)
  - `/X` (`shape=(3062,)`, `float64`, `units = m`, `standard_name = projection_x_coordinate`)
  - `/Y` (`shape=(3207,)`, `float64`, `units = m`, `standard_name = projection_y_coordinate`)

## 2. Verified Projection Parameters (`/Projection_Information`)
- **Grid Mapping:** `mercator`
- **Datum / Ellipsoid:** `WGS84` (`semi_major_axis = 6378137.0 m`, `semi_minor_axis = 6356752.3142 m`)
- **Longitude of Projection Origin:** `75.0° E`
- **Standard Parallel:** `0.0°`
- **False Easting / False Northing:** `0.0 m` / `0.0 m`
- **Upper-Left XY:** `(-6122571.99363 m, 6413524.594094 m)`

## 3. Grid Geometry & Orientation
- **Dimensions:** `3207` rows (`Y`) × `3062` columns (`X`)
- **X Range & Step:** `-6,122,571.99363 m` to `+6,122,571.99363 m`, mean step `+4000.3737 m` (**West-to-East ascending**)
- **Y Range & Step:** `+6,413,524.594094 m` to `-6,413,524.594094 m`, mean step `-4000.9511 m` (**North-to-South descending**, row `0` = North `50°N`, row `3206` = South `50°S`)
- **Derived Geographic Coverage:**
  - **Latitude:** `-50.0°` to `+50.0°` (`0` NaNs)
  - **Longitude:** `+20.0° E` to `+130.0° E` (`0` NaNs, `[-180, 180]` East convention)
  - Covers the entire North Indian Ocean (Arabian Sea and Bay of Bengal) with large margins.

## 4. Inverse Ellipsoidal Mercator Verification
Using `src/preprocessing/geolocation.py` (WGS84 ellipsoidal Mercator inverse on 1D `X` and `Y`), the computed corner coordinates were compared against the declared bounds in `/Projection_Information`:

| Corner | Computed `(lat, lon)` | Declared `(lat, lon)` | Discrepancy `(Δlat, Δlon)` |
|---|---|---|---|
| Upper-Left | `(50.000000°, 20.000000°)` | `[50.0, 20.0]` | `(0.0°, 0.0°)` |
| Upper-Right | `(50.000000°, 130.000000°)` | `[50.0, 130.0]` | `(0.0°, 0.0°)` |
| Lower-Left | `(-50.000000°, 20.000000°)` | `[-50.0, 20.0]` | `(0.0°, 0.0°)` |
| Lower-Right | `(-50.000000°, 130.000000°)` | `[-50.0, 130.0]` | `(0.0°, 0.0°)` |

**Conclusion:** Maximum corner discrepancy is **`0.0°`**. Exact separable 1D Mercator coordinate mapping fully supports storm-centred geographical cropping without needing 2D coordinate lookup tables.
