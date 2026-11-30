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