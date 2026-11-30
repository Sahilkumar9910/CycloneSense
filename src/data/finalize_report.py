import shutil

def finalize_report():
    with open('data/interim/selection_review_auto.md', 'r', encoding='utf-8') as f:
        content = f.read()
        
    additional_content = """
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
"""
    with open('data/interim/selection_review.md', 'w', encoding='utf-8') as f:
        f.write(content)
        f.write("\n")
        f.write(additional_content)

if __name__ == '__main__':
    finalize_report()
