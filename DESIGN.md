# CycloneAI — Detailed Design

## 1. Dataset Design

### cyclone_master.csv
Columns:
- cyclone_id
- name
- year
- basin
- start_time_utc
- end_time_utc
- max_wind_kmh
- max_pressure_hpa
- max_stage
- observation_count

### best_track.csv
Columns:
- cyclone_id
- name
- timestamp_utc
- latitude
- longitude
- wind_original
- wind_kmh
- pressure_hpa
- pressure_drop_hpa
- imd_grade
- source_file

### observations.csv
Columns:
- observation_id
- cyclone_id
- timestamp_utc
- track_lat
- track_lon
- satellite_timestamp_utc
- time_difference_minutes
- satellite_product
- source
- file_path
- spatial_match_status

### classification_dataset.parquet
Contains:
- observation identifiers
- image-derived features
- satellite-derived numerical features
- ERA5 features
- current wind/stage features allowed by the feature policy
- target_stage

### intensity_dataset.parquet
Contains:
- observation identifiers
- current-time features
- future target timestamp
- future wind
- delta_wind
- intensity_change_class

## 2. Initial Satellite Products
Mandatory MVP:
1. Thermal infrared / TIR product
2. Water-vapour product
3. Sea-surface temperature
4. Outgoing Longwave Radiation

Later/optional:
5. Quantitative precipitation estimate
6. Cloud Motion Vector
7. Water Vapour Wind
8. Upper Tropospheric Humidity

## 3. ERA5 Variables
Initial:
- 10m U wind
- 10m V wind
- mean sea-level pressure
- sea surface temperature
- 2m temperature
- 2m dewpoint temperature
- total precipitation

Pressure-level extension:
- U/V at 850 hPa
- U/V at 200 hPa
- derived vertical wind shear

## 4. Image Processing
1. Read scientific satellite product.
2. Validate geolocation/calibration.
3. Match cyclone center.
4. Extract configurable storm-centered geographic window.
5. Convert/normalize for analysis.
6. Save crop with metadata.
7. Extract numerical image features.

Do not use screenshots of web pages as scientific training data.

## 5. Feature Engineering
Possible image features:
- minimum cloud-top temperature
- mean cloud-top temperature
- standard deviation
- cold-cloud area
- cloud symmetry
- texture features
- edge/shape descriptors
- radial statistics

Environmental features:
- SST
- OLR
- rainfall
- humidity
- pressure
- wind speed/direction
- vertical wind shear
- location

Temporal features:
- previous wind
- wind change over previous interval
- previous stage
- recent pressure change
- recent cloud-feature change

Temporal features must obey leakage rules.

## 6. Classification Design
Initial labels may use a reduced, data-supported taxonomy such as:
- Depression
- Deep Depression
- Cyclonic Storm
- Severe+ Cyclone

Only use this reduction after inspecting class counts. If sufficient samples exist, retain more IMD categories.

## 7. Intensity-Change Design
Class target:
- Intensifying
- Stable
- Weakening

Regression target:
delta_wind = future_wind - current_wind

The forecast horizon must be fixed and documented, e.g. next available observation or a chosen number of hours.

## 8. Evaluation
Classification:
- Accuracy
- Macro precision
- Macro recall
- Macro F1
- Per-class metrics
- Confusion matrix
- ROC-AUC where technically appropriate

Regression:
- MAE
- RMSE
- R²

Also report:
- class distribution
- missing-data rate
- number of independent test cyclones
- neighbouring-stage confusion rates

## 9. Dashboard
Views:
1. Project overview
2. Cyclone selector
3. Satellite image
4. Current stage prediction
5. Intensity-change prediction
6. Model confidence/probabilities
7. Feature importance
8. Confusion matrix
9. Historical track

The dashboard is a demonstration interface, not an operational warning system.
