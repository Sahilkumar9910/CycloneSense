# CycloneAI — Phase 3D Detailed Error Analysis Report (Protocol A, `n=42`)

- **Generated (UTC):** `2026-11-27 16:53:05 UTC`
- **Scope:** Genuine OOF predictions from Protocol A (`n=42` obs across `30` independent cyclones, 6-class primary target).

## 1. Per-Class Error & Support Breakdown

| Class | Obs (`n`) | Indep. Cyc (`c`) | Dummy F1 | LogReg P / R / F1 | RF P / R / F1 | SVC P / R / F1 |
|---|---:|---:|---:|---|---|---|
| `D` | `9` | `9` | `0.353` | `0.43 / 0.33 / 0.38` | `0.12 / 0.11 / 0.12` | `0.17 / 0.11 / 0.13` |
| `DD` | `7` | `7` | `0.000` | `0.14 / 0.14 / 0.14` | `0.22 / 0.29 / 0.25` | `0.12 / 0.14 / 0.13` |
| `CS` | `7` | `7` | `0.000` | `0.17 / 0.14 / 0.15` | `0.00 / 0.00 / 0.00` | `0.12 / 0.14 / 0.13` |
| `SCS` | `7` | `6` | `0.000` | `0.33 / 0.43 / 0.38` | `0.50 / 0.57 / 0.53` | `0.44 / 0.57 / 0.50` |
| `VSCS` | `7` | `6` | `0.000` | `0.12 / 0.14 / 0.13` | `0.00 / 0.00 / 0.00` | `0.00 / 0.00 / 0.00` |
| `ESCS+` | `5` | `3` | `0.000` | `0.00 / 0.00 / 0.00` | `0.33 / 0.40 / 0.36` | `0.00 / 0.00 / 0.00` |

## 2. Ordinal Error Severity & Top Confused Class Pairs

| Model | Exact (`0`) | ±1 Stage | ±2 Stages | >=3 Stages | Mean `|Stage Diff|` | Top Confused Pairs (`True -> Pred: Count`) |
|---|---:|---:|---:|---:|---:|---|
| `DummyClassifier` | `9` | `7` | `7` | `19` | `2.26` | `CS->D: 7`, `DD->D: 7`, `SCS->D: 7`, `VSCS->D: 7` |
| `LogisticRegression` | `9` | `23` | `9` | `1` | `1.05` | `ESCS+->VSCS: 4`, `D->DD: 4`, `VSCS->ESCS+: 3`, `DD->D: 3` |
| `RandomForestClassifier` | `9` | `22` | `11` | `0` | `1.05` | `D->DD: 7`, `DD->D: 4`, `CS->VSCS: 4`, `CS->D: 3` |
| `SVC` | `7` | `25` | `10` | `0` | `1.07` | `D->DD: 6`, `ESCS+->VSCS: 4`, `VSCS->ESCS+: 3`, `DD->D: 3` |

## 3. Subgroup Generalization: Ocean Basin & Satellite Platform

| Subgroup | Obs (`n`) | Indep. Cyc (`c`) | Classes Covered | Dummy Acc | LogReg Acc / BalAcc | RF Acc / BalAcc | SVC Acc / BalAcc |
|---|---:|---:|---|---:|---|---|---|
| `basin=BOB` | `30` | `22` | `D,DD,CS,SCS,VSCS,ESCS+` | `0.233` | `0.167 / 0.155` | `0.133 / 0.186` | `0.133 / 0.163` |
| `basin=AS` | `12` | `8` | `D,DD,CS,SCS,VSCS,ESCS+` | `0.167` | `0.333 / 0.250` | `0.417 / 0.417` | `0.250 / 0.167` |
| `satellite_platform=INSAT-3D` | `33` | `23` | `D,DD,CS,SCS,VSCS,ESCS+` | `0.212` | `0.242 / 0.234` | `0.212 / 0.215` | `0.151 / 0.149` |
| `satellite_platform=INSAT-3DR` | `9` | `7` | `D,DD,CS,SCS` | `0.222` | `0.111 / 0.250` | `0.222 / 0.333` | `0.222 / 0.333` |

- **Platform Composition Confound (`INSAT-3D` vs `INSAT-3DR`):** `INSAT-3DR` (`2024–2025`, `9` obs across `7` cyclones) covers **only** `{D, DD, CS, SCS}` with `0` `VSCS` or `ESCS+` samples, whereas `INSAT-3D` (`2016–2023`, `33` obs across `23` cyclones) contains all `VSCS` and `ESCS+` cases. Platform accuracy differences therefore confound sensor calibration differences with post-2023 intensity class coverage.

## 4. Cyclone-Level Error Highlight (`RandomForestClassifier` & `LogisticRegression`)

Full 30-cyclone × 4-model error table saved in [phase3d_cyclone_error_analysis.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3d_cyclone_error_analysis.csv).

| Model | Cyclones with `>=1` Correct (`c/30`) | Cyclones `100%` Correct (`c/30`) | Cyclones `0%` Correct (`c/30`) |
|---|---:|---:|---:|
| `DummyClassifier` | `9/30` | `9/30` | `21/30` |
| `LogisticRegression` | `8/30` | `6/30` | `22/30` |
| `RandomForestClassifier` | `8/30` | `3/30` | `22/30` |
| `SVC` | `7/30` | `2/30` | `23/30` |
