# CycloneAI Selection Comparison

## Proposed Classification Cyclone List (Subset C)
Total Cyclones: 37
|   cyclone_id | max_stage   | basin_std   |   observation_count |
|-------------:|:------------|:------------|--------------------:|
|      2016_01 | CS          | BOB         |                  32 |
|      2016_02 | D           | AS          |                   9 |
|      2016_05 | DD          | BOB         |                  22 |
|      2016_07 | D           | BOB         |                  20 |
|      2018_05 | D           | BOB         |                   3 |
|      2018_07 | D           | BOB         |                   4 |
|      2018_12 | VSCS        | BOB         |                  34 |
|      2018_13 | VSCS        | BOB         |                  63 |
|      2019_02 | ESCS        | BOB         |                  64 |
|      2019_03 | VSCS        | AS          |                  59 |
|      2019_07 | SUCS        | AS          |                  74 |
|      2019_10 | CS          | AS          |                  32 |
|      2019_11 | DD          | AS          |                   9 |
|      2020_01 | SUCS        | BOB         |                  44 |
|      2020_03 | SCS         | AS          |                  23 |
|      2021_02 | ESCS        | AS          |                   6 |
|      2021_03 | VSCS        | BOB         |                   5 |
|      2021_08 | D           | BOB         |                   2 |
|      2022_02 | DD          | BOB         |                   4 |
|      2022_04 | D           | BOB         |                   1 |
|      2022_05 | D           | AS          |                   2 |
|      2022_09 | DD          | BOB         |                   5 |
|      2022_11 | CS          | BOB         |                   4 |
|      2023_03 | ESCS        | AS          |                  97 |
|      2023_04 | DD          | BOB         |                  13 |
|      2023_08 | SCS         | BOB         |                  17 |
|      2023_09 | SCS         | BOB         |                  34 |
|      2024_06 | DD          | BOB         |                   3 |
|      2024_09 | D           | AS          |                   3 |
|      2024_11 | SCS         | BOB         |                   4 |
|      2024_12 | CS          | BOB         |                   7 |
|      2024_13 | D           | BOB         |                   2 |
|      2025_02 | DD          | BOB         |                   8 |
|      2025_09 | D           | BOB         |                   8 |
|      2025_12 | D           | AS          |                  50 |
|      2025_14 | CS          | BOB         |                  17 |
|      2025_15 | CS          | BOB         |                  41 |

## 1. Cyclone-Level Bias Comparison
| Metric | A. All 2016-2025 | B. Data-Rich 30 | C. Classification Rep |
|--------|------------------|-----------------|-----------------------|
| Count | 115 | 30 | 37 |
| Median Duration (h) | 66.0 | 118.5 | 78.0 |
| Median Max Wind (km/h) | 55.6 | 138.9 | 74.1 |
| Median Obs Count | 9.0 | 34.0 | 9.0 |
| Basin BOB% | 62.6% | 56.7% | 70.3% |
| Basin AS% | 26.1% | 43.3% | 29.7% |

## 2. Cyclone Max-Stage Distribution (Percentage of Cyclones)
| Max Stage | A. All Candidates | B. Data-Rich 30 | C. Classification Rep |
|-----------|-------------------|-----------------|-----------------------|
| D | 36.5% | 0.0% | 29.7% |
| DD | 20.9% | 0.0% | 18.9% |
| CS | 13.9% | 0.0% | 16.2% |
| SCS | 10.4% | 30.0% | 10.8% |
| VSCS | 10.4% | 40.0% | 10.8% |
| ESCS | 6.1% | 23.3% | 8.1% |
| SUCS | 1.7% | 6.7% | 5.4% |

## 3. Observation Class Distribution (Percentage of Observations)
| Stage | A. All Obs | B. Data-Rich Obs | C. Classification Obs |
|-------|------------|------------------|-----------------------|
| D | 32.9% (655) | 14.1% (159) | 28.2% (233) |
| DD | 16.2% (323) | 11.5% (129) | 15.5% (128) |
| CS | 21.9% (436) | 23.6% (266) | 23.6% (195) |
| SCS | 9.8% (194) | 17.0% (191) | 7.0% (58) |
| VSCS | 13.0% (258) | 22.9% (258) | 15.3% (126) |
| ESCS | 4.9% (98) | 8.7% (98) | 7.3% (60) |
| SUCS | 1.3% (25) | 2.2% (25) | 3.0% (25) |

## 4. Time Gap Investigation
The maximum time gap found within a single cyclone is 8748.0 hours.
This occurred in cyclone 1988_02 on 1989-06-12 12:00:00.
This is a genuine missing segment within the best-track data for that cyclone, rather than a gap *between* different cyclones.
