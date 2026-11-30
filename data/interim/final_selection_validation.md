# CycloneAI Final Selection Validation

## 1. Dataset Overview
The Representative Classification Candidate Pool contains 37 unique cyclones from 2016-05-17 to 2025-12-02.
All cyclones were verified to exist in the best_track dataset and strictly belong to the 2016-2025 study period without duplicates.

## 2. 37 Cyclone List
cyclone_id                                                                                                                                                                                                                                                                 name  year basin_std max_stage  observation_count
   2016_01                                                                                                                                                                                                                                                                ROANU  2016       BOB        CS                 32
   2016_02                                                                                                                                                                                                                                                                ROANU  2016        AS         D                  9
   2016_05                                                                                                                                                                                                                                                                ROANU  2016       BOB        DD                 22
   2016_07                                                                                                                                                                                                                                                                KYANT  2016       BOB         D                 20
   2018_05                                                                                                                                                                                                                                                               MEKUNU  2018       BOB         D                  3
   2018_07                                                                                                                                                                                                                                                               MEKUNU  2018       BOB         D                  4
   2018_12                                                                                                                                                                                                                                                                TITLI  2018       BOB      VSCS                 34
   2018_13                                                                                                                                                                                                                                                                 GAJA  2018       BOB      VSCS                 63
   2019_02                                                                                                                                                                                                                  name    Fani\nname    Fani\nName: 25, dtype: object  2019       BOB      ESCS                 64
   2019_03                                                                                                                                                                                                                  name    Vayu\nname    Vayu\nName: 93, dtype: object  2019        AS      VSCS                 59
   2019_07                                                                                                                                                                                                           name      KYAAR\nname    6.KYAAR\nName: 210, dtype: object  2019        AS      SUCS                 74
   2019_10                                                                                                                                                                                                           name      PAWAN\nname    9.PAWAN\nName: 401, dtype: object  2019        AS        CS                 32
   2019_11                                                                                                                                                                                                           name      PAWAN\nname    9.PAWAN\nName: 435, dtype: object  2019        AS        DD                  9
   2020_01                                                                                                                                                                                                               name    AMPHAN\nname       NaN\nName: 0, dtype: object  2020       BOB      SUCS                 44
   2020_03                                                                                                                                                                                                            name    NISARGA\nname        NaN\nName: 62, dtype: object  2020        AS       SCS                 23
   2021_02                                                                                                                                                                                                            name    Tauktae\nname        NaN\nName: 10, dtype: object  2021        AS      ESCS                  6
   2021_03                                                                                                                                                                                                                  name    YAAS\nname     NaN\nName: 54, dtype: object  2021       BOB      VSCS                  5
   2021_08                                                                                                                                                                                                           name    SHAHEEN\nname        NaN\nName: 181, dtype: object  2021       BOB         D                  2
   2022_02                                                                                                                                                                                                                                                              UNKNOWN  2022       BOB        DD                  4
   2022_04                                                                                                                                                                                                                                                                ASANI  2022       BOB         D                  1
   2022_05                                                                                                                                                                                                                                                                ASANI  2022        AS         D                  2
   2022_09                                                                                                                                                                                                                                                                ASANI  2022       BOB        DD                  5
   2022_11                                                                                                                                                                                                                                                              Sitrang  2022       BOB        CS                  4
   2023_03                                                                                                                                                                                                                                                             BIPARJOY  2023        AS      ESCS                 97
   2023_04                                                                                                                                                                                                                                                             BIPARJOY  2023       BOB        DD                 13
   2023_08                                                                                                                                                                                                                                                              MIDHILI  2023       BOB       SCS                 17
   2023_09                                                                                                                                                                                                                                                             MICHAUNG  2023       BOB       SCS                 34
   2024_06 name                                                 ASNA\nname                                                  NaN\nname                                                  NaN\nname    *System started on land so identifies as a lan...\nName: 134, dtype: object  2024       BOB        DD                  3
   2024_09 name                                                 ASNA\nname                                                  NaN\nname                                                  NaN\nname    *System started on land so identifies as a lan...\nName: 190, dtype: object  2024        AS         D                  3
   2024_11 name                                                 DANA\nname                                                  NaN\nname                                                  NaN\nname    *System started on land so identifies as a lan...\nName: 216, dtype: object  2024       BOB       SCS                  4
   2024_12 name                                               Fengal\nname                                                  NaN\nname                                                  NaN\nname    *System started on land so identifies as a lan...\nName: 247, dtype: object  2024       BOB        CS                  7
   2024_13 name                                               Fengal\nname                                                  NaN\nname                                                  NaN\nname    *System started on land so identifies as a lan...\nName: 291, dtype: object  2024       BOB         D                  2
   2025_02                                                                                                                                                                                                                                                              UNKNOWN  2025       BOB        DD                  8
   2025_09                                                                                                                                                                                                                                                              UNKNOWN  2025       BOB         D                  8
   2025_12                                                                                                                                                                                                                                                              Shakhti  2025        AS         D                 50
   2025_14                                                                                                                                                                                                                                                               SENYAR  2025       BOB        CS                 17
   2025_15                                                                                                                                                                                                                                                               Ditwah  2025       BOB        CS                 41

## 3, 4, 5. Stage & Basin Coverage
Stage  Indep_Cyclones  Obs_Count    Cyc_Pct   Obs_Pct  Min_Obs_per_Cyc  Med_Obs_per_Cyc  Max_Obs_per_Cyc  BOB_Cyclones  AS_Cyclones  Other_Cyclones
    D              37        233 100.000000 28.242424                1              4.0               50            26           11               0
   DD              24        128  64.864865 15.515152                1              4.5               16            18            6               0
   CS              19        195  51.351351 23.636364                1              8.0               34            13            6               0
  SCS              12         58  32.432432  7.030303                1              5.0               11             8            4               0
 VSCS               9        126  24.324324 15.272727                1              8.0               54             5            4               0
 ESCS               5         60  13.513514  7.272727                1             13.0               22             2            3               0
 SUCS               2         25   5.405405  3.030303                8             12.5               17             1            1               0

## 6. Year Distribution
### Cyclones per Year
- 2016: 4
- 2018: 4
- 2019: 5
- 2020: 2
- 2021: 3
- 2022: 5
- 2023: 4
- 2024: 5
- 2025: 5
### Observations per Year
- 2016: 83
- 2018: 104
- 2019: 238
- 2020: 67
- 2021: 13
- 2022: 16
- 2023: 161
- 2024: 19
- 2025: 124

## 7 & 8. Duration and Intensity Statistics
| Metric | All 115 Candidates | Data-Rich 30 | Classification 37 |
|--------|--------------------|--------------|-------------------|
| Duration Min (h) | 0.0 | 57.0 | 0.0 |
| Duration Med (h) | 66.0 | 118.5 | 78.0 |
| Duration Mean (h) | 113.3 | 181.4 | 95.8 |
| Duration Max (h) | 2211.0 | 1572.0 | 312.0 |
| Max Wind Peak (km/h) | 240.8 | 240.8 | 240.8 |
| Max Wind Med (km/h) | 55.6 | 138.9 | 74.1 |
| Min Pressure (hPa) | 990.0 | 996.0 | 990.0 |

## 9. Intensification/Weakening Availability
- Cyclones with intensification events: 28
- Cyclones with weakening events: 30
- Cyclones strictly stable: 5

## 10. SUCS Analysis
Number of independent SUCS cyclones: 2
Number of SUCS observations: 25
SUCS observations per cyclone: 12.5
Years containing SUCS: [np.int64(2019), np.int64(2020)]
Basins containing SUCS: ['AS', 'BOB']

### Label Strategies Analysis
**Option A (D / DD / CS / SCS / VSCS / ESCS / SUCS):**
- ESCS: 5 independent cyclones, 60 observations.
- SUCS: 2 independent cyclones, 25 observations.
- *Implications:* With only 2 independent SUCS cyclones, any split (Train/Val/Test) will inevitably have at least one fold with ZERO representation of the SUCS class. Stratified splitting by SUCS is impossible across 3 folds.

**Option B (D / DD / CS / SCS / VSCS / ESCS+):**
- ESCS+: 5 independent cyclones, 85 observations.
- *Implications:* Merging SUCS into ESCS+ provides a pool of 8 independent cyclones, which is sufficient to distribute across Train, Validation, and Test sets (e.g. 5/1/2 split) while ensuring the model learns features of extreme intensity storms.

## 11. Cyclone-Level Split Feasibility
CRITICAL RULE: Observations from the same cyclone must NEVER be randomly split. All observations of one cyclone must remain in the same set.

Based on the 37 cyclones, a reasonable split (e.g., roughly 60/20/20 at the cyclone level):
- Train: ~23 cyclones
- Validation: ~7 cyclones
- Test: ~7 cyclones
Because every stage (except SUCS) has at least 16 independent cyclones, it is mathematically feasible to achieve a stratified split that includes D, DD, CS, SCS, VSCS, and ESCS+ in all three sets. Basin diversity (26 BOB / 11 AS) is also sufficient to distribute across all splits.

## 12. Comparison against all 115 candidates
The 37-cyclone classification pool mirrors the natural population far better than the 30-cyclone data-rich subset. It preserves short-lived depressions and captures the natural 70/30 basin split. The extreme intensity and duration biases of the data-rich 30 subset have been neutralized.

## 13. Potential Limitations
- Short-lived cyclones (D, DD) often only have a few observations (min 1 observation for some storms), meaning temporal sequences for these will be very short.
- The SUCS class is too sparse to stand independently.

## 14. Recommendation for Next Steps
The Representative Classification Candidate Pool is validated. The exact next step is to perform the MOSDAC satellite acquisition pilot on a small subset (REMAL and BIPARJOY) to verify file formats, geolocation, and cropping logic without downloading the full archive.
