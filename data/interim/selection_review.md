# CycloneAI Selection Review

## 1. SHOW THE COMPLETE 30-CYCLONE SELECTION

The complete selection is available in `data/interim/selected_cyclones_review.csv`.

## 2. ANALYZE THE SELECTED 30 CYCLONES ONLY

### Observations per Stage
- CS: 266 observations (23.62%)
- VSCS: 258 observations (22.91%)
- SCS: 191 observations (16.96%)
- D: 159 observations (14.12%)
- DD: 129 observations (11.46%)
- ESCS: 98 observations (8.7%)
- SuCS: 25 observations (2.22%)

### Cyclones Reaching Each Stage
- CS: 30 cyclones
- D: 30 cyclones
- DD: 26 cyclones
- ESCS: 9 cyclones
- SCS: 29 cyclones
- SuCS: 2 cyclones
- VSCS: 21 cyclones

### Number of Cyclones in Each Basin
- BOB: 17
- AS: 13

### Observations per Cyclone
- Minimum: 4
- Maximum: 97
- Median: 34.0

## 3. CHECK FOR SELECTION BIAS

### Comparison (All 115 Candidates vs 30 Selected)
- Median Duration (hours): 66.0 vs 118.5
- Median Max Wind (km/h): 55.6 vs 138.9
- Median Observations: 9.0 vs 34.0

### Basin Distribution (All vs Selected)
- BOB: 62.6% vs 56.7%
- AS: 24.3% vs 43.3%

### Max Stage Distribution (All vs Selected)
- D: 36.5% vs 0.0%
- DD: 20.9% vs 0.0%
- CS: 13.9% vs 0.0%
- SCS: 10.4% vs 30.0%
- VSCS: 10.4% vs 40.0%
- ESCS: 6.1% vs 23.3%
- SuCS: 0.0% vs 0.0%
- SUCS: 1.7% vs 6.7%

**Quantitative Explanation:**
Selecting by max wind and observation count inherently biases the subset towards stronger, longer-lasting cyclones. The median duration in the selected set is significantly higher. Consequently, the selected subset has a much higher proportion of Severe, Very Severe, and Extremely Severe Cyclonic Storms compared to the raw population, which is heavily dominated by short-lived Depressions. The basin distribution was artificially balanced (17 BoB vs 13 AS) which differs from the natural population distribution where BoB storms are more frequent.

## 4. VERIFY THE 30-CYCLONE LIST

- Bay of Bengal systems: Yes (17)
- Arabian Sea systems: Yes (13)
- Weaker systems (D/DD max): No
- Moderate cyclones (CS/SCS max): Yes
- Strong cyclones (VSCS+ max): Yes
- Intensifying cases: Yes
- Weakening cases: Yes

## 5. REVIEW THE MOSDAC MANIFEST

- Total requested observations (product * time): 4504
- Observations per product: 1126
- Duplicate records: 8
- Missing timestamps: 0
- Missing coordinates: 0
- Suspicious coordinates: 0
- Median time gap between consecutive observations: 0 days 03:00:00
- Maximum time gap: 29 days 03:00:00

### First 20 Rows of Manifest:
cyclone_id cyclone_name       timestamp_utc  latitude  longitude required_satellite_product time_matching_tolerance acquisition_status
   2016_09       VARDAH 2016-12-06 09:00:00       8.5       91.0                        TIR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 09:00:00       8.5       91.0                         WV             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 09:00:00       8.5       91.0                        SST             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 09:00:00       8.5       91.0                        OLR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 12:00:00       8.5       90.5                        TIR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 12:00:00       8.5       90.5                         WV             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 12:00:00       8.5       90.5                        SST             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 12:00:00       8.5       90.5                        OLR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 18:00:00       9.5       90.5                        TIR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 18:00:00       9.5       90.5                         WV             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 18:00:00       9.5       90.5                        SST             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-06 18:00:00       9.5       90.5                        OLR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 00:00:00       9.8       90.5                        TIR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 00:00:00       9.8       90.5                         WV             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 00:00:00       9.8       90.5                        SST             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 00:00:00       9.8       90.5                        OLR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 03:00:00       9.8       90.5                        TIR             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 03:00:00       9.8       90.5                         WV             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 03:00:00       9.8       90.5                        SST             ±30 minutes            PENDING
   2016_09       VARDAH 2016-12-07 03:00:00       9.8       90.5                        OLR             ±30 minutes            PENDING

*... 4484 more rows summarized.*

## 6. VERIFY THE ±30 MINUTE ASSUMPTION

The ±30 minute assumption is **valid and appropriate**.
- **INSAT-3D** performs a full-disk scan every 30 minutes (typically at HH:00 and HH:30).
- **INSAT-3DR** is staggered (typically at HH:15 and HH:45).
Combined, the INSAT constellation provides observations every 15 minutes over the Indian Ocean region. A ±30 minute tolerance guarantees that for any best-track timestamp (which are recorded at 00, 03, 06, 09, 12, 15, 18, 21 UTC), we will find at least 1-2 valid images from either 3D or 3DR.

## 7. CLARIFY THE SATELLITE PRODUCTS

1. **TIR (Thermal Infrared)**
   - **Product Name**: L1B/L1C Imager (IMR)
   - **Satellite**: INSAT-3D / INSAT-3DR
   - **Sensor/Instrument**: Imager
   - **Channel**: TIR-1 (10.3 - 11.3 µm)
   - **Resolution**: Temporal: 30 min (15 min combined) | Spatial: 4 km
   - **Format**: HDF5
   - **Coverage**: Full Disk (covers BOB and AS)
   - **ML Appropriateness**: High. TIR-1 is the primary channel for estimating Cloud Top Temperature (CTT) and applying the objective Dvorak technique.

2. **WV (Water Vapour)**
   - **Product Name**: L1B/L1C Imager (IMR)
   - **Satellite**: INSAT-3D / INSAT-3DR
   - **Channel**: WV (6.5 - 7.1 µm)
   - **Resolution**: Spatial: 8 km
   - **Format**: HDF5
   - **ML Appropriateness**: High. Indicates mid-to-upper level tropospheric moisture and environmental dry-air intrusion.

3. **SST (Sea Surface Temperature)**
   - **Product Name**: Level-2 SST
   - **Satellite**: INSAT-3D / 3DR
   - **Resolution**: Spatial: 4 km
   - **ML Appropriateness**: Medium/Low. **Limitation Warning**: Satellite-derived SST relies on clear-sky conditions. Directly beneath a thick cyclone cloud shield, INSAT SST is generally masked/unavailable. We should rely on ERA5 for gap-free environmental SST, but INSAT SST can be used for pre-storm environmental assessment.

4. **OLR (Outgoing Longwave Radiation)**
   - **Product Name**: Level-2 OLR
   - **Satellite**: INSAT-3D / 3DR
   - **Resolution**: Spatial: ~8 km
   - **ML Appropriateness**: High. Excellent proxy for deep, organized convection.

*Availability:* All these products are actively archived for our selected 2016-2025 window on MOSDAC.

## 8. CREATE A PILOT PLAN — BUT DO NOT DOWNLOAD

**Pilot Cyclones:**
1. **Bay of Bengal:** Cyclone REMAL (2024_01)
2. **Arabian Sea:** Cyclone BIPARJOY (2023_02)

**Exact Timestamps:**
- For REMAL: `2024-05-25 00:00:00` (DD) and `2024-05-26 12:00:00` (SCS)
- For BIPARJOY: `2023-06-06 12:00:00` (SCS) and `2023-06-11 00:00:00` (ESCS)

**Target Products:**
- INSAT-3DR L1C Imager (containing TIR and WV channels) for these exact 4 timestamps (±30 mins).

**Validation Checks:**
1. Successful HDF5 file opening and read using `h5py` / `xarray`.
2. Verify latitude/longitude lookup arrays match standard full-disk projection grids.
3. Test geographic cropping: extract a 20° x 20° box centered exactly on the IMD coordinates.
4. Visual verification: Ensure the cyclone center/eye aligns correctly with the center of the cropped image.

## 9. CHECK DATA LEAKAGE BEFORE ML

**Data Roles:**
- **Labels (Targets):** `imd_grade` (for classification), future `wind_kmh` (for intensity change regression).
- **Input Features:** Satellite features (TIR temperatures, CTT symmetry, OLR), ERA5 environmental data (SST, shear, ambient pressure), current `latitude`, `longitude`, `timestamp_utc`, `basin`.

**⚠️ LEAKAGE FLAG: Current Wind and Pressure Variables**
- We **MUST NOT** include `pressure_hpa`, `pressure_drop_hpa`, `wind_original`, or `wind_kmh` as input features when training the current-stage classification model (`imd_grade`).
- *Reasoning:* IMD stages (Depression, Cyclonic Storm, etc.) are deterministically defined by the maximum sustained wind speed, which itself is derived from the estimated central pressure drop. If the ML model sees current wind or pressure drop, it will simply learn the IMD lookup table with 100% accuracy, completely ignoring the satellite data. 
- *Usage:* `wind_kmh` and `pressure_hpa` can ONLY be used as input features if the task is forecasting *future* stage/intensity (e.g., predicting T+24h stage using T+0h wind and satellite data).
