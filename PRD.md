# CycloneAI — Product Requirements Document (PRD)

## 1. Project Overview
**Project:** CycloneAI  
**Problem Statement:** SIH 2026 PS 26070  
**Title:** AI/ML-based identification, classification and prediction of tropical cyclone patterns using multi-source satellite data  
**Organization:** Ministry of Earth Sciences (MoES)  
**Department:** India Meteorological Department (IMD)  
**Category:** Software  
**Theme:** Disaster Management  
**Primary academic context:** Supervised Learning course

CycloneAI will develop a research/academic prototype that combines IMD best-track labels, INSAT satellite observations, and selected atmospheric/environmental data to classify tropical cyclone intensity stages and predict short-term intensity change.

## 2. Problem Statement
The system should support:
1. Identification/classification of cyclone stages.
2. Use of multiple satellite-derived sources.
3. Supervised learning with labelled samples.
4. Per-class performance reporting.
5. Short-term intensity-change prediction.
6. Error analysis, especially between neighbouring cyclone stages.

## 3. Product Goals
### Primary goals
- Build a reproducible labelled cyclone dataset for the North Indian Ocean.
- Match satellite observations to IMD best-track observations by time and location.
- Extract image-derived and meteorological features.
- Train supervised ML classifiers for cyclone-stage classification.
- Train a regression/classification model for short-term intensity change.
- Evaluate models using class-aware metrics.
- Provide explainable error analysis.
- Provide a demonstration dashboard.

### Secondary goals
- Compare several supervised-learning algorithms.
- Preserve data provenance and metadata.
- Avoid leakage by splitting data by cyclone, not by individual image.
- Provide an extensible architecture for future CNN/deep-learning work.

## 4. Scope
### In scope
- North Indian Ocean / Indian-region cyclone data.
- IMD best-track data as the primary label source.
- INSAT-3D/3DR satellite products from MOSDAC.
- Selected ERA5 environmental variables.
- Optional IBTrACS cross-validation.
- Image cropping around cyclone centers.
- Feature engineering.
- Classification and intensity-change prediction.
- Streamlit-based visualization/demo.

### Out of scope for MVP
- Operational forecasting.
- Real-time disaster warning.
- Numerical weather prediction.
- Landfall prediction.
- Global all-ocean cyclone modeling.
- Training a large deep neural network from scratch.
- Claiming operational accuracy.

## 5. Target Users
- Course instructor/evaluator.
- Student development/research team.
- ML/meteorology researchers.
- Demonstration users.

## 6. Functional Requirements
### FR-01 Data ingestion
Import IMD best-track data and standardize dates, times, units, cyclone names, coordinates, wind and pressure.

### FR-02 Cyclone catalog
Create a standardized cyclone master table with cyclone ID, name, year, basin, start/end time, maximum wind, maximum stage and observation count.

### FR-03 Satellite matching
Match each selected IMD observation with the nearest valid satellite observation within a configurable time tolerance.

### FR-04 Spatial extraction
Use cyclone latitude/longitude to extract a storm-centered image patch from satellite data.

### FR-05 Feature extraction
Generate numerical image features and combine them with environmental variables.

### FR-06 Classification
Predict cyclone intensity stage.

### FR-07 Intensity-change prediction
Predict either:
- class: Intensifying / Stable / Weakening, or
- numerical change in maximum sustained wind.

### FR-08 Evaluation
Report accuracy, precision, recall, macro F1, confusion matrix and appropriate ROC-AUC where valid.

### FR-09 Error analysis
Analyze confusion between adjacent stages and identify common failure patterns.

### FR-10 Explainability
Provide feature importance and/or other model explanation.

### FR-11 Dashboard
Display cyclone observations, predicted stage, confidence/probabilities where supported, intensity-change prediction, satellite image and model explanation.

## 7. Non-Functional Requirements
- Reproducible preprocessing.
- Versioned configuration.
- Clear raw/intermediate/processed data separation.
- No modification of raw source files.
- Deterministic train/validation/test splits where practical.
- Data provenance for every derived sample.
- Clear distinction between research prototype and operational forecasting.

## 8. Success Criteria
The MVP is successful when:
- A clean labelled dataset can be regenerated from documented sources.
- At least several independent cyclones are held out for testing.
- Multiple supervised models are trained and compared.
- Per-class metrics and confusion matrices are generated.
- Neighbouring-stage errors are quantified.
- Intensity-change prediction is demonstrated.
- Results can be reproduced from the repository.

## 9. Constraints
- Satellite data access/download limits may constrain dataset size.
- Some intensity classes may be rare.
- Satellite and best-track timestamps may not exactly coincide.
- Historical products may differ in format and availability.
- Labels should follow the chosen authoritative IMD data consistently.

## 10. Key Design Principle
The IMD best-track dataset drives the selection of cyclone cases and target labels. Satellite/environmental data are then collocated to those observations. Do not download large satellite archives before defining the required cyclone/time windows.
