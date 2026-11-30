# MOSDAC Pilot Report

## 1. Selected Cyclones & Validation
- **2023_03 (BIPARJOY)**: Max Stage ESCS, Obs: 97
- **2025_02 (UNKNOWN)**: Max Stage DD, Obs: 8

## 2. Official Product Identifiers Verified
The official MOSDAC identifiers for standard L1C Imager products have been verified as:
- INSAT-3D: `3DIMG_L1C_SGP`
- INSAT-3DR: `3RIMG_L1C_SGP`

A single HDF5 file corresponding to this identifier contains the TIR and WV channels. Therefore, TIR and WV do not require separate file acquisitions; the manifest uses the exact same filename pattern for both rows corresponding to a single timestamp.

## 3. Acquisition Success/Failure
**Status**: PENDING_MANUAL_DOWNLOAD
Automated downloading requires tokens/interactive login, preventing programmatic acquisition. Proceed with manual download.

## 4. Recommended Next Step (Manual Checklist)
1. Log in to the MOSDAC Data Portal.
2. Search for the IMAGER L1C SGP products (`3DIMG_L1C_SGP` or `3RIMG_L1C_SGP`).
3. Download the files closest to the 8 target timestamps in `mosdac_pilot_manifest.csv`.
4. Place the downloaded `.h5` files into `data/raw/satellite/`.
