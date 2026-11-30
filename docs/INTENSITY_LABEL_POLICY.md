# CycloneAI — Intensity Label Policy (Phase 3B.2)

## 1. Source Verification of Raw IMD Grades
Inspected directly across source tables:
- **Full Best Track (`data/processed/best_track.csv`, `6,515` rows):** Raw `imd_grade` values observed are `'D'` (`2,390`), `'CS'` (`1,393`), `'DD'` (`1,359`), `'SCS'` (`508`), `'VSCS'` (`507`), `'ESCS'` (`306`), `'SuCS'` (`25`), `'SUCS'` (`15`), `'UNKNOWN'` (`11`), `'Cs'` (`1`).
- **Audited 37-Cyclone Pool (`825` rows, `mosdac_manifest.csv`):** Raw values are `'D'` (`233`), `'CS'` (`195`), `'DD'` (`128`), `'VSCS'` (`126`), `'ESCS'` (`60`), `'SCS'` (`58`), `'SuCS'` (`25`); zero `'UNKNOWN'` grades occur inside the 37-cyclone pool.

---

## 2. Canonical Mapping (`imd_grade_original` $\rightarrow$ `classification_label` / ID)

| Original Raw Grade(s) | Normalized `classification_label` | `classification_label_id` | Meteorological Definition & Mapping Rationale |
|---|---|---|---|
| `D` (case-insensitive) | `D` | `0` | Depression (`17–27 kt` / `~31–49 km/h`) |
| `DD` | `DD` | `1` | Deep Depression (`28–33 kt` / `~50–61 km/h`) |
| `CS`, `Cs` | `CS` | `2` | Cyclonic Storm (`34–47 kt`); casing normalized cleanly |
| `SCS` | `SCS` | `3` | Severe Cyclonic Storm (`48–63 kt`) |
| `VSCS` | `VSCS` | `4` | Very Severe Cyclonic Storm (`64–89 kt`) |
| `ESCS`, `SuCS`, `SUCS` | `ESCS+` | `5` | Extremely Severe (`90–119 kt`) merged with Super Cyclonic Storm (`>=120 kt`); `SUCS` occurs in only `25` obs across `2` cyclones (`KYAAR`, `AMPHAN`) in the 37-cyclone pool, too rare for reliable standalone cyclone-split generalization |
| `UNKNOWN`, missing/empty, unmapped | `UNKNOWN` | `-1` | Preserved explicitly without discarding or fabricating labels; excluded only at training-target filtering with provenance retained |

**Governance Rules:**
- `imd_grade_original` is always retained unmodified (e.g. `SuCS` preserved on `bt_row_5397` / `2019_07 KYAAR`).
- Labels come exclusively from IMD best-track records — never inferred from satellite brightness temperatures.
- Downstream stage classification models must **never** include `wind_speed`, `central_pressure`, or `imd_grade_original` as input features.

---

## 3. Observed Class Distribution & Imbalance (`data/interim/cycloneai_pilot_label_distribution.csv`)

| Class (`ID`) | Pilot 12 Crops | Pilot 8 Targets | Full 37-Cyclone Pool (`825` obs) | Cyclones Containing Class (`n / 37`) |
|---|---|---|---|---|
| `D` (`0`) | `4` (`33.33%`) | `2` (`25.0%`) | `233` (`28.24%`) | `37 / 37` |
| `DD` (`1`) | `0` (`0.00%`) | `0` (`0.0%`) | `128` (`15.52%`) | `24 / 37` |
| `CS` (`2`) | `3` (`25.00%`) | `2` (`25.0%`) | `195` (`23.64%`) | `19 / 37` |
| `SCS` (`3`) | `3` (`25.00%`) | `2` (`25.0%`) | `58` (`7.03%`) | `12 / 37` |
| `VSCS` (`4`) | `0` (`0.00%`) | `0` (`0.0%`) | `126` (`15.27%`) | `9 / 37` |
| `ESCS+` (`5`) | `2` (`16.67%`) | `2` (`25.0%`) | `85` (`10.30%`) | `5 / 37` |

**Imbalance & Pilot Gaps Identified:**
- In the 825-row pool, `SCS` (`7.03%`) and `ESCS+` (`10.30%`, `5` cyclones only) are clear minority classes relative to `D` (`28.24%`) and `CS` (`23.64%`), requiring macro-F1 + class-weighted/focal training evaluation.
- The 12-row Phase 3B.1 pilot lacks `DD` (`0`) and `VSCS` (`0`) completely (though `DD` & `VSCS` exist in the remaining 815 targets and `VSCS` can also be seen across earlier `BIPARJOY` non-pilot hours), confirming why model training must wait for broader Phase 3B acquisition.
