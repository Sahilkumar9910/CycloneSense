# CycloneAI — Temporal Alignment Policy (Phase 3B.2)

## 1. Preserving Nominal vs. Actual Scan Timing
Every MOSDAC L1C SGP file records:
- **Nominal slot start (`satellite_nominal_time_utc`):** `HH:00`/`HH:30` for `INSAT-3D`; `HH:15`/`HH:45` for `INSAT-3DR`.
- **Physical sector scan (`satellite_scan_start_utc` $\rightarrow$ `satellite_scan_end_utc`):** Verified `~26.83–26.90` minutes duration (`+0–11s` start offset on `INSAT-3D`; `+33–38s` start offset on `INSAT-3DR`).
- **`satellite_scan_midpoint_utc`:** Calculated deterministically as `(scan_start + scan_end) / 2`.
- **Verified L1C Limitation:** MOSDAC L1C SGP HDF5 headers do **not** provide per-pixel or per-latitude scan-line timestamps; therefore, exact storm capture minute inside the ~26.9-minute scan cannot be verified beyond `[scan_start, scan_end]`.

---

## 2. Canonical `temporal_role` Definitions & Pilot Counts

| `temporal_role` | Physical Timing Rule Relative to IMD $T_0$ | Pilot Samples (`n=12`) | Scientific Usage Constraint |
|---|---|---|---|
| `EXACT_OR_NEAR_TARGET` | `|offset| <= 5 min` and `scan_start >= T0 - 5 min` (e.g., `INSAT-3D` `0.0m`: `T0` to `T0+26.9m`) | `4` (`P3B1_01..04`) | Acceptable for contemporaneous stage classification (`±30m` policy); scan still runs `+26.9m` past `T0`, so **not** strictly pre-$T_0$ causal |
| `BRACKETS_TARGET_TIME` | `scan_start <= T0 <= scan_end` (`INSAT-3DR` `-15m`: physically `T0-14.4m..T0+12.5m`) | `4` (`earlier_minus15`) | Brackets `T0` cleanly; best single-granule alignment for contemporaneous classification; still finishes `+12.5m` past `T0`, so label explicitly as bracketing `T0`, **never** "strictly pre-T0" |
| `POST_TARGET` | `scan_start > T0` (`INSAT-3DR` `+15m`: physically `T0+15.6m..T0+42.5m`) | `4` (`later_plus15`) | Occurs **entirely after** $T_0$; permitted only in contemporaneous sensitivity comparison — **strictly forbidden** as input to any future-prediction experiment at $T_0$ |
| `UNKNOWN_TEMPORAL_ROLE` | Missing/unparseable scan bounds or outside known rules | `0` | Must be excluded or manually audited before use |

---

## 3. Policy C Candidate Separation & Downstream Rules
1. **Separate Observations:** Both `earlier_minus15` (`BRACKETS_TARGET_TIME`) and `later_plus15` (`POST_TARGET`) for all `4` `INSAT-3DR` pilot targets (`2024_09`, `2024_11`, `2025_12`, `2025_15`) remain separate indexed rows with distinct `sample_id` and `crop_file_path` — never averaged, deduplicated, or collapsed.
2. **Contemporaneous Classification:** Must enforce **one observation per target timestamp (`imd_source_row_id`)** per experiment arm (either Policy A `-15m` arm or Policy B `+15m` sensitivity arm) so paired `INSAT-3DR` targets do not double-weight the loss or correlate errors.
3. **Future Intensity-Change Prediction ($T_0 \rightarrow T_0 + \Delta t$):**
   - Inputs must satisfy causal timing (zero `POST_TARGET` inputs; any scan overlapping `T0` must explicitly verify horizon $\Delta t \gg 27\text{ min}$ and declare non-strict-pre-$T_0$ boundary).
   - Because post-2020 IMD records (`Tauktae`: `+24h`, `+48h`; `DANA`: `+24h`; `2024_09`: `+12h`, `+36h`; `2025_12`: `+6h`, `+12h`...) lack a common horizon across the 8 pilot targets, `intensity_change_target` and `target_horizon_hours` are left `NaN` in the Phase 3B.2 pilot index.
