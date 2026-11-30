# CycloneAI Data Quality Report

Total cyclones processed: 401
Total observations: 6515

## Candidate Selection (2016-2025)
Candidate cyclones in 2016-2025: 115
Selected for ML: 30
- Bay of Bengal (BOB): 17
- Arabian Sea (AS): 13

## Class Distribution (All Data)
- D: 2390
- CS: 1393
- DD: 1359
- SCS: 508
- VSCS: 507
- ESCS: 306
- SuCS: 25
- SUCS: 15
- UNKNOWN: 11
- Cs: 1

## Known Data Issues Discovered
- Many early years have missing 'Name' values, relying on forward fill or serial number.
- Date formats vary across sheets (`DD/MM/YYYY` vs `DD-MM-YYYY` vs `datetime` objects).
- Timestamps occasionally missing or malformed (e.g., just 'nan' or empty string).
- Missing estimated central pressure and pressure drop values in some earlier records.
