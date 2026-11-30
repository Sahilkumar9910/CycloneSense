# CycloneAI — Phase 3B.3 Acquisition Policy Decision (INSAT-3DR & MICHAUNG)

## 1. INSAT-3DR Quantitative Policy Comparison (`135` Remaining Targets)

Reconciliation across the `825`-row baseline (`mosdac_manifest.csv`) leaves **`807` eligible unacquired IMD targets**: **`672` `INSAT-3D` (`3DIMG_L1C_SGP`)** and **`135` `INSAT-3DR` (`3RIMG_L1C_SGP`)**.

| Metric / Dimension | **Policy A (`-15.0 min` Primary Only)** | **Policy C (Retain Both `-15m` & `+15m` Separately)** |
|---|---|---|
| Remaining `INSAT-3D` Granules | `672` | `672` |
| Remaining `INSAT-3DR` Granules | **`135`** (`-15.0 min` nominal `HH-1:45`) | **`270`** (`135 × -15m` + `135 × +15m`) |
| **Total Expected Granules** | **`807`** | **`942`** |
| **Estimated `mdapi.py` Full-Granule Volume** *(measured `86.67 MB` 3D / `90.88 MB` 3DR)* | **`70.51 GB` (`65.67 GiB`)** | **`82.78 GB` (`77.09 GiB`)** |
| Incremental Storage (`C - A`) | Baseline (`0`) | **`+12.27 GB` (`+11.43 GiB`)** for `+135` granules |
| Reference `_B346` Subset Volume *(manual UOPS only)* | `51.10 GB` (`47.59 GiB`) | `59.87 GB` (`55.76 GiB`) |
| Target Coverage (`807` eligible IMD rows) | `807 / 807` (`100%`) | `807 / 807` (`100%`, dual arm on all `135` 3DR targets) |
| Physical Scan Alignment vs. `T0` | All `135` 3DR scans physically span **`T0 - ~14.4m` to `T0 + ~12.5m`** (`BRACKETS_TARGET_TIME` — **never** strictly pre-`T0`) | Primary arm (`-15m`) brackets `T0`; `+15m` arm scans **`T0 + ~15.6m` to `T0 + ~42.5m`** (`POST_TARGET`) |
| Risk of Temporal Leakage | **Lowest single-granule risk** for contemporaneous classification (`-15m` brackets `T0`); still requires causal horizon `Δt >> 27m` & declaration that scan crosses `T0` | Primary `-15m` arm matches Policy A; `+15m` arm carries high post-`T0` leakage risk if accidentally fed to `T0` intensity-change models (must stay strictly filtered by `temporal_role != 'POST_TARGET'`) |
| Scientific Advantage | Clean 1:1 observation-to-target mapping; avoids extra `+12.27 GB` download & `-15m` vs `+15m` arm management | Enables sensitivity check against 2025 original pilot (`+15m` parity) and empirical timing invariance studies across `135` cyclones/times |

**Recommended Acquisition Policy:** **Policy A (`-15.0 min` `BRACKETS_TARGET_TIME`)** is scientifically sufficient and minimizes storage (`70.51 GB`) with 1:1 target parity; **Policy C** is only worth the `+12.27 GB` / `+135`-granule cost if the project lead specifically approves `+15m` temporal sensitivity experiments across 2024–2025. Both options preserve the existing 12 Phase 3B.1 pilot files unchanged and require explicit user ratification before execution.

---

## 2. `2023_09 MICHAUNG` Ambiguity Investigation (`2023-12-01 00:00:00 UTC`)

Inspected directly inside `data/processed/best_track.csv`, `data/interim/mosdac_manifest.csv`, and original IMD workbook `78b4b0_Best_Tracks__Data__1982-2026_.xlsx` (sheet **`2023`**, rows **`292–298`**):

| Attribute | `bt_row_6139` (Excel Sheet `2023`, Row `292`) | `bt_row_6140` (Excel Sheet `2023`, Row `297`) |
|---|---|---|
| Serial / Name / Basin | `9` / `MICHAUNG` / `BOB` | `(blank/ffill 9)` / `MICHAUNG` / `BOB` |
| Date / Time Recorded | `2023-12-01` / `'0000'` (`2023-12-01 00:00:00 UTC`) | `2023-12-01` / `'0000'` (`2023-12-01 00:00:00 UTC`) |
| Preceding / Following Sheet Context | First track row of `2023_09` (followed by Row `293`: `2023-12-01 0300`, `9.3°N, 86.2°E`) | Sits immediately after Row `296` (`2023-12-01 1800`, `10.3°N, 85.1°E`) and immediately before Row `298` (`2023-12-02 0300`, `10.6°N, 83.6°E`); **`2023-12-02 0000` is missing between Row `296` and Row `298`** |
| Latitude / Longitude | `9.1°N` / `86.4°E` | `10.5°N` / `84.1°E` |
| Max Sustained Wind | `20 kt` (`37.04 km/h`) | `30 kt` (`55.56 km/h`) |
| Central Pressure / ΔP | `1002.0 hPa` / `3.0 hPa` | `998.0 hPa` / `5.0 hPa` |
| IMD Grade (`T. No`) | **`D`** (`1.5`) | **`DD`** (`2.0`) |

**Forensic Finding & Decision:**
- Physical continuity strongly suggests Excel Row `297` (`bt_row_6140`) was a date typo in IMD's 2023 sheet for `2023-12-02 00:00 UTC` rather than `2023-12-01 00:00 UTC`.
- **Mandatory Non-Assumption Decision:** No external RSMC New Delhi bulletin or IBTrACS cross-check overrides the project's immutable source policy without explicit sign-off. Therefore, **neither record is selected automatically** — both `bt_row_6139` and `bt_row_6140` remain flagged **`IMD_DUPLICATE_TIMESTAMP_CONFLICT_EXCLUDED` / `BLOCKED_IMD_AMBIGUITY`**, untouched in `mosdac_manifest.csv`, and excluded from Phase 3B.3 automated acquisition batches.
