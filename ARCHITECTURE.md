# CycloneAI — System Architecture

## 1. High-Level Architecture

IMD Best Track
      |
      v
Cyclone Master Catalog
      |
      v
Selected Cyclones + Timestamps
      |
      +--------------------+
      |                    |
      v                    v
MOSDAC INSAT           ERA5
Satellite Data        Environmental Data
      |                    |
      +---------+----------+
                |
                v
        Time/Space Collocation
                |
                v
        Storm-Centered Crops
                |
                v
        Feature Extraction
                |
                v
          Feature Fusion
                |
                v
       Supervised ML Dataset
                |
        +-------+--------+
        |                |
        v                v
 Classification      Intensity Change
        |                |
        +-------+--------+
                |
                v
       Evaluation + Explainability
                |
                v
        Streamlit Dashboard

## 2. Data Layers
### Raw
Immutable downloaded source files.

### Interim
Matched observations, cropped images, converted scientific data and extracted intermediate features.

### Processed
Final ML-ready CSV/Parquet datasets.

## 3. Proposed Repository

cyclone-ai/
├── data/
│   ├── raw/
│   │   ├── imd/
│   │   ├── mosdac/
│   │   │   ├── tir/
│   │   │   ├── wv/
│   │   │   ├── sst/
│   │   │   └── olr/
│   │   ├── era5/
│   │   │   ├── surface/
│   │   │   └── pressure_levels/
│   │   └── ibtracs/
│   ├── interim/
│   │   ├── matched_observations/
│   │   ├── cyclone_crops/
│   │   └── extracted_features/
│   └── processed/
│       ├── cyclone_master.csv
│       ├── best_track.csv
│       ├── observations.csv
│       ├── classification_dataset.parquet
│       └── intensity_dataset.parquet
├── notebooks/
├── src/
│   ├── data/
│   ├── preprocessing/
│   ├── features/
│   ├── models/
│   ├── evaluation/
│   └── visualization/
├── models/
├── dashboard/
├── configs/
├── docs/
├── tests/
├── requirements.txt
└── README.md

## 4. ML Architecture
### Classification
Baseline:
- Logistic Regression
- Decision Tree

Primary comparisons:
- Random Forest
- SVM
- XGBoost/gradient boosting if permitted

Target:
Cyclone intensity stage.

### Intensity Change
Option A:
- Classification: Intensifying / Stable / Weakening

Option B:
- Regression: Δ maximum sustained wind over a defined forecast horizon.

Start with Option A for the course MVP; add regression as an extension.

## 5. Data Split
Split by cyclone identity:
- Training cyclones
- Validation cyclones
- Test cyclones

Never randomly split individual observations from the same cyclone across train and test.

## 6. Future Extension
Optional:
Satellite image -> CNN feature extractor -> concatenate with environmental features -> supervised classifier/regressor.
