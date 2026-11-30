# MOSDAC HDF5 Inspection Report

## 1. File Information
- **Filename:** `3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`
- **Canonical Path:** `data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5`
- **File Size:** `61,877,118` bytes (`59.011 MB`)
- **Format / Library Version:** HDF5 (`Output_Format = hdf5-1.8.8`, `conventions = CF-1.6`)
- **Readability:** Verified readable in read-only mode via `h5py` (`src/data/inspect_mosdac.py`)

## 2. Verified vs. Inferred Metadata

### Verified Directly from HDF5 Attributes & Datasets
- **Satellite Name:** `INSAT-3D` (`Satellite_Name`)
- **Sensor Name / ID:** `IMAGER` / `IMG` (`Sensor_Name`, `Sensor_Id`)
- **Processing Level & Product Type:** `L1C` / `SECTOR` (`Imaging_Mode = FULL FRAME`)
- **Observation Date & Time (UTC):** `2023-06-06 00:00:00 UTC` (`Acquisition_Date = 06JUN2023`, `Acquisition_Time_in_GMT = 0000`)
- **Scan Window:** `06-JUN-2023T00:00:07` to `06-JUN-2023T00:26:58`
- **CF `time` Dataset:** `12322080.0` (`minutes since 2000-01-01 00:00:00` = `2023-06-06 00:00:00 UTC`)
- **Unique ID / Title:** `3DIMG_06JUN2023_0000_SGP` / `3DIMG_06JUN2023_0000_SGP_L1C`
- **Product Creation Time:** `2023-06-06T06:04:16`
- **Software Version:** `1.0`
- **Radiometric Calibration Type:** `LAB CALIBRATED`
- **Datum / Ellipsoid:** `WGS84` / `WGS84`
- **Institute / Ground Station:** `BES,SAC/ISRO,Ahmedabad,INDIA.`
- **Nominal / Observed Altitude:** `36000.0 km` / `35789.046757 km`
- **Coverage Bounds (Root Attrs):** Latitude `[-50.0°, 50.0°]`, Longitude `[20.0°, 130.0°]`

### Inferred / Filename-Derived Metadata
- **Product Version (`V01R00`):** Parsed from filename (matches `HDF_Product_File_Name = 3DIMG_06JUN2023_0000_L1C_SGP_V01R00.h5`).
- **Band Subset Suffix (`B346`):** Parsed from filename; confirmed by dataset inspection to correspond to the three present spectral channels (`TIR1_BT`, `TIR2_BT`, `WV_BT`), i.e., INSAT-3D Imager bands 3, 4, and 6.
- **MOSDAC Product Identifier:** `3DIMG_L1C_SGP` (manifest label) / `3DIMG_L1C_SECTOR` (from `Satellite_Name`/`Sensor_Id`/`Processing_Level`/`Product_Type`).

## 3. Internal Structure Summary
- **Groups (1):** `/` (no nested sub-groups)
- **Datasets (13 total):**

| Dataset Path | Shape | Dtype | Chunks | Compression | Fill Value (Attr / H5) |
|---|---|---|---|---|---|
| `/GreyCount` | `(1024,)` | `int32` | None | None | `None / 0` |
| `/Projection_Information` | `(1,)` | `int32` | `(1,)` | `gzip (1)` | `None / -1763284868` |
| `/Sat_Azimuth` | `(1, 3207, 3062)` | `uint16` | `(1, 171, 3062)` | `gzip (1)` | `65535 / 31552` |
| `/Sat_Elevation` | `(1, 3207, 3062)` | `int16` | `(1, 171, 3062)` | `gzip (1)` | `32767 / 31552` |
| `/Sun_Azimuth` | `(1, 3207, 3062)` | `uint16` | `(1, 171, 3062)` | `gzip (1)` | `65535 / 31552` |
| `/Sun_Elevation` | `(1, 3207, 3062)` | `int16` | `(1, 171, 3062)` | `gzip (1)` | `32767 / 31552` |
| `/TIR1_BT` | `(1, 3207, 3062)` | `float32` | `(1, 101, 96)` | `gzip (6)` | `-999.0 / 0.0` |
| `/TIR2_BT` | `(1, 3207, 3062)` | `float32` | `(1, 101, 96)` | `gzip (6)` | `-999.0 / 0.0` |
| `/WV_BT` | `(1, 3207, 3062)` | `float32` | `(1, 101, 96)` | `gzip (6)` | `-999.0 / 0.0` |
| `/X` | `(3062,)` | `float64` | None | None | `None / 0.0` |
| `/Y` | `(3207,)` | `float64` | None | None | `None / 0.0` |
| `/proj_dim` | `(1,)` | `int32` | None | None | `None / 0` |
| `/time` | `(1,)` | `float64` | None | None | `None / 0.0` |

## 4. Chunked Numerical Summary (All Datasets)

| Dataset | Valid Count | Fill Count | NaN / Inf | Min | Max | Mean | Std |
|---|---|---|---|---|---|---|---|
| `/TIR1_BT` | `9,819,834` | `0` | `0 / 0` | `180.089020` | `300.793823` | `272.148368` | `22.689899` |
| `/TIR2_BT` | `9,819,834` | `0` | `0 / 0` | `180.089279` | `299.151794` | `270.520829` | `21.483539` |
| `/WV_BT` | `9,819,834` | `0` | `0 / 0` | `179.887466` | `264.275269` | `240.784643` | `10.688940` |
| `/Sat_Azimuth` (raw `uint16`, scale `0.01`) | `9,819,834` | `0` | `0 / 0` | `0.0` | `45317.0` | `16938.606493` | `10122.152512` |
| `/Sat_Elevation` (raw `int16`, scale `0.01`) | `9,819,834` | `0` | `0 / 0` | `989.0` | `9097.0` | `4400.696714` | `1627.416328` |
| `/Sun_Azimuth` (raw `uint16`, scale `0.01`) | `9,819,834` | `0` | `0 / 0` | `2519.0` | `14187.0` | `7001.472138` | `1806.140083` |
| `/Sun_Elevation` (raw `int16`, scale `0.01`) | `9,819,834` | `0` | `0 / 0` | `49.0` | `5016.0` | `846.339487` | `1293.355808` |
| `/X` | `3,062` | `0` | `0 / 0` | `-6122571.99363` | `6122571.99363` | `0.0` | `3536023.208509` |
| `/Y` | `3,206` (1 pixel = `0.0` at center equator) | `1` (false-hit on HDF5 `fillvalue=0.0`) | `0 / 0` | `-6413524.594094` | `6413524.594094` | `0.0` | `3704582.568484` |
| `/time` | `1` | `0` | `0 / 0` | `12322080.0` | `12322080.0` | `12322080.0` | `0.0` |
| `/GreyCount` | `1,023` (index `0` = `0`) | `1` | `0 / 0` | `1.0` | `1023.0` | `512.0` | `295.314522` |

*(Note: `/Y` has an odd length of `3207`, so its middle coordinate is `0.0 m` [equator], which happens to equal HDF5's default `fillvalue=0.0`; `_FillValue` is not set on `/Y`, so all 3,207 coordinates are valid.)*
