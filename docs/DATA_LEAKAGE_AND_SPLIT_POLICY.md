# CycloneAI — Data Leakage Prevention & Group Split Policy (Phase 3B.2)

## 1. Core Non-Leakage Invariant
- **Mandatory Grouping Key:** `cyclone_id` (NEVER observation row, satellite filename, or `-15m`/`+15m` pair).
- All timestamps and competing satellite granules (`earlier_minus15` and `later_plus15`) belonging to one `cyclone_id` reside strictly inside the **same** partition (`train`, `val`, or `test`).
- Fit all scalers, PCA/normalization transforms, and feature selectors strictly inside `train` only.
- Exclude `wind_speed`, `central_pressure`, and `imd_grade_original` from stage classification input features.

---

## 2. Empirical 37-Cyclone Pool Structure (`825` Observations)
Audited from `data/interim/selected_cyclones_classification_identity_checked.csv` and `data/interim/mosdac_manifest.csv`:
- **Total Independent Cyclones:** `37` (`26 BOB`, `10 AS`, `1 ARB`; `2016–2025`, `0` 2017 systems in selection).
- **Cyclones Reaching Each Max Stage (`max_class_merged`):** `D: 11`, `DD: 7`, `CS: 6`, `SCS: 4`, `VSCS: 4`, `ESCS+: 5`.
- **Total Cyclones Containing Observations of Each Class:** `D: 37`, `DD: 24`, `CS: 19`, `SCS: 12`, `VSCS: 9`, `ESCS+: 5` (rarity bottleneck is **`ESCS+` with only `5` systems**).

---

## 3. Comparison of Splitting Strategies

| Strategy | Assessment | Limitations / Verdict |
|---|---|---|
| 1. Unstratified Group-Random Split (by `cyclone_id`) | Prevents image/track leakage, easy to implement | High risk of putting `0` `ESCS+` (`5` cyclones) or `0` `VSCS`/`SCS` (`4` cyclones each) into `val` or `test` |
| **2. Stratified Group Split (Recommended)** (`cyclone_id` grouped, stratified by `max_class_merged`) | Preserves strict cyclone isolation while guaranteeing **`>=1` cyclone of every `max_class_merged` (`D..ESCS+`) in `train`, `val`, and `test`** | Cannot stratify simultaneously by year *and* sensor (`INSAT-3D` vs `3DR`) *and* basin with only `37` cyclones; requires small-pool reporting + GroupKFold cross-check |
| 3. Chronological / Year-Based Holdout (e.g., `2024–2025` Test) | Realistic temporal deployment check | **Infeasible as primary 6-class split:** `2024–2025` contains `0` `ESCS+` and `0` `VSCS` cyclones (`10` cyclones maxing at `SCS`) and puts `100%` `INSAT-3DR` in test vs `INSAT-3D`-dominated train |

---

## 4. Recommended Proposed Split Plan (`data/interim/cycloneai_proposed_group_splits.csv`)

| Partition | Cyclones (`n/37`) | Total Obs (`n/825`) | `D` | `DD` | `CS` | `SCS` | `VSCS` | `ESCS+` | Phase 3B.1 Pilot Cyclones Included |
|---|---|---|---|---|---|---|---|---|---|
| **`train`** | **`22`** (`59.5%`) | `357` (`43.3%`) | `96` | `63` | `106` | `28` | `20` | `44` | `3` (`2016_01`, `2021_02`, `2024_11`) |
| **`val`** | **`7`** (`18.9%`) | `203` (`24.6%`) | `37` | `32` | `47` | `11` | `62` | `14` | `3` (`2023_08`, `2024_09`, `2025_15`) |
| **`test`** | **`8`** (`21.6%`) | `265` (`32.1%`) | `100` | `33` | `42` | `19` | `44` | `27` | `2` (`2019_07`, `2025_12`) |
| **Total** | **`37`** | **`825`** | **`233`** | **`128`** | **`195`** | **`58`** | **`126`** | **`85`** | **`8`** |

**Explicit Limitations:**
- No generalization claim can be drawn from the `12`-crop / `8`-cyclone Phase 3B.1 pilot (`DD=0, VSCS=0`; each cyclone has only `1` target timestamp).
- `2023_09 MICHAUNG` (`train`) retains `has_unresolved_imd_ambiguity=True` (`2` conflicting duplicate rows on `2023-12-01 00:00 UTC` still excluded from active training until resolved).
- Platform (`INSAT-3D` 2016–2023 vs `INSAT-3DR` 2024–2025) distribution across partitions (`test` contains `2025_12`, `val` contains `2024_09` & `2025_15`, `train` contains `2024_11`, etc.) still warrants stratified **5-fold GroupKFold** alongside this fixed holdout once full data is acquired.
