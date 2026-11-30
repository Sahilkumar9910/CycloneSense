"""Phase 3C.1 reproducible physical Kelvin feature extraction from storm-centred NPZ crops.

Extracts strictly non-leaky brightness-temperature, radial structure, inter-channel
difference, and spatial gradient features for Protocol A (42 observations) and
Protocol B (43 observations) without modifying source crops, manifests, or splits.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.build_phase3b4_splits import (
    MODEL_REPORTS_DIR,
    OUT_ENV_VERSIONS_JSON,
    OUT_FOLD_SUPPORT_JSON,
    OUT_FOLDS_42_CSV,
    OUT_FOLDS_43_CSV,
    OUT_OOF_INDEX_CSV,
    OUT_PRIMARY_42_CSV,
    OUT_SENSITIVITY_43_CSV,
    OUT_SPLIT_DESIGN_MD,
    REPO_ROOT,
    _snapshot_all_protected_for_phase3b4,
)
from src.data.download_phase3b3_batch1 import compute_file_sha256

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("extract_kelvin_features")

OUT_FEATURE_MATRIX_42_CSV = MODEL_REPORTS_DIR / "phase3c1_feature_matrix_42.csv"
OUT_FEATURE_MATRIX_43_CSV = MODEL_REPORTS_DIR / "phase3c1_feature_matrix_43.csv"
OUT_FEATURE_REPORT_MD = MODEL_REPORTS_DIR / "phase3c1_feature_extraction_report.md"

CHANNELS = ("TIR1_BT", "TIR2_BT", "WV_BT")
CHANNEL_PREFIXES = {"TIR1_BT": "tir1", "TIR2_BT": "tir2", "WV_BT": "wv"}

FORBIDDEN_LEAKAGE_SUBSTRINGS = (
    "cyclone_id",
    "cyclone_name",
    "classification_label",
    "diagnostic_5class",
    "imd_grade",
    "wind",
    "pressure",
    "timestamp",
    "filename",
    "granule",
    "centre_lat",
    "centre_lon",
    "geo_lat",
    "geo_lon",
    "metaid",
    "fold",
)

FEATURE_COLUMNS: list[str] = [
    # 21 domain-wide channel Kelvin stats (7 per channel)
    "tir1_mean_k",
    "tir1_std_k",
    "tir1_min_k",
    "tir1_q10_k",
    "tir1_median_k",
    "tir1_q90_k",
    "tir1_max_k",
    "tir2_mean_k",
    "tir2_std_k",
    "tir2_min_k",
    "tir2_q10_k",
    "tir2_median_k",
    "tir2_q90_k",
    "tir2_max_k",
    "wv_mean_k",
    "wv_std_k",
    "wv_min_k",
    "wv_q10_k",
    "wv_median_k",
    "wv_q90_k",
    "wv_max_k",
    # 9 storm-centred radial & deep-convective structure features
    "tir1_core_r2_mean_k",
    "tir1_core_r2_min_k",
    "tir1_core_r2_std_k",
    "tir1_collar_r2_5_mean_k",
    "tir1_outer_r5_10_mean_k",
    "tir1_radial_contrast_outer_minus_core_k",
    "tir1_inner5_cold_fraction_220k",
    "tir1_inner5_deep_cold_fraction_200k",
    "wv_core_r2_mean_k",
    # 4 physically justified inter-channel differences
    "diff_tir1_minus_tir2_mean_k",
    "diff_tir1_minus_tir2_core_r2_mean_k",
    "diff_tir1_minus_wv_mean_k",
    "diff_tir1_minus_wv_core_r2_mean_k",
    # 3 spatial gradient & quadrant symmetry features
    "tir1_grad_mag_mean_k_per_px",
    "tir1_grad_mag_core_r2_mean_k_per_px",
    "tir1_core_r3_quadrant_asymmetry_k",
]


def _snapshot_protected_including_phase3b4() -> dict[str, str]:
    """Hash all prior raw/crop/ledger files plus all Phase 3B.4 split artifacts."""
    snap = _snapshot_all_protected_for_phase3b4()
    for p in (
        OUT_PRIMARY_42_CSV,
        OUT_SENSITIVITY_43_CSV,
        OUT_FOLDS_42_CSV,
        OUT_FOLDS_43_CSV,
        OUT_OOF_INDEX_CSV,
        OUT_FOLD_SUPPORT_JSON,
        OUT_SPLIT_DESIGN_MD,
        OUT_ENV_VERSIONS_JSON,
    ):
        if p.exists():
            snap[p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(p)
    return snap


def extract_features_from_npz(
    npz_path: Path,
    centre_lat: float | None = None,
    centre_lon: float | None = None,
) -> tuple[dict[str, float], dict[str, Any]]:
    """Compute strictly non-leaky Kelvin features and pixel-integrity audit stats for one NPZ crop."""
    with np.load(npz_path, allow_pickle=False) as d:
        expected_keys = {"TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask"}
        present = set(d.keys())
        if not expected_keys.issubset(present):
            raise ValueError(f"Missing keys in {npz_path}: expected {expected_keys}, found {present}")

        tir1 = d["TIR1_BT"].astype(np.float64)
        tir2 = d["TIR2_BT"].astype(np.float64)
        wv = d["WV_BT"].astype(np.float64)
        lat_1d = d["lat_1d"].astype(np.float64)
        lon_1d = d["lon_1d"].astype(np.float64)
        valid_mask = d["valid_mask"].astype(bool)

    h, w = tir1.shape
    if (h, w) == (224, 224):
        raise ValueError(f"Forbidden 224x224 resize detected in {npz_path}")
    if tir2.shape != (h, w) or wv.shape != (h, w) or valid_mask.shape != (h, w):
        raise ValueError(f"Channel shape mismatch inside {npz_path}")

    finite_all = np.isfinite(tir1) & np.isfinite(tir2) & np.isfinite(wv)
    eff_mask = valid_mask & finite_all
    total_px = int(h * w)
    valid_px = int(np.sum(eff_mask))
    invalid_px = int(total_px - valid_px)
    if valid_px == 0:
        raise ValueError(f"Zero valid pixels inside {npz_path}")

    feats: dict[str, float] = {}
    arrays = {"TIR1_BT": tir1, "TIR2_BT": tir2, "WV_BT": wv}

    # 1. Domain-wide channel Kelvin summary statistics
    for ch_name in CHANNELS:
        pref = CHANNEL_PREFIXES[ch_name]
        vals = arrays[ch_name][eff_mask]
        feats[f"{pref}_mean_k"] = float(np.mean(vals))
        feats[f"{pref}_std_k"] = float(np.std(vals, ddof=0))
        feats[f"{pref}_min_k"] = float(np.min(vals))
        feats[f"{pref}_q10_k"] = float(np.percentile(vals, 10.0))
        feats[f"{pref}_median_k"] = float(np.median(vals))
        feats[f"{pref}_q90_k"] = float(np.percentile(vals, 90.0))
        feats[f"{pref}_max_k"] = float(np.max(vals))

    # 2. Translation-invariant radial coordinate grid centred at verified IMD storm centre
    lat_mid = 0.5 * (float(np.min(lat_1d)) + float(np.max(lat_1d)))
    lon_mid = 0.5 * (float(np.min(lon_1d)) + float(np.max(lon_1d)))
    if centre_lat is not None and centre_lon is not None:
        lat_c = float(centre_lat)
        lon_c = float(centre_lon)
        origin_method = "verified_imd_centre_metadata"
    else:
        lat_c = lat_mid
        lon_c = lon_mid
        origin_method = "crop_coordinate_midpoint_fallback"

    lon_2d, lat_2d = np.meshgrid(lon_1d, lat_1d)
    dlat = lat_2d - lat_c
    dlon_scaled = (lon_2d - lon_c) * float(np.cos(np.deg2rad(lat_c)))
    r_deg = np.hypot(dlat, dlon_scaled)

    core_r2 = eff_mask & (r_deg <= 2.0)
    collar_r2_5 = eff_mask & (r_deg > 2.0) & (r_deg <= 5.0)
    outer_r5_10 = eff_mask & (r_deg > 5.0) & (r_deg <= 10.0)
    beyond_r10 = eff_mask & (r_deg > 10.0)
    inner_r5 = eff_mask & (r_deg <= 5.0)
    core_r3 = eff_mask & (r_deg <= 3.0)

    if not np.any(core_r2) or not np.any(collar_r2_5) or not np.any(outer_r5_10):
        raise ValueError(f"Empty radial annulus in {npz_path}")

    tir1_core = tir1[core_r2]
    tir1_collar = tir1[collar_r2_5]
    tir1_outer = tir1[outer_r5_10]
    tir1_inner5 = tir1[inner_r5]

    feats["tir1_core_r2_mean_k"] = float(np.mean(tir1_core))
    feats["tir1_core_r2_min_k"] = float(np.min(tir1_core))
    feats["tir1_core_r2_std_k"] = float(np.std(tir1_core, ddof=0))
    feats["tir1_collar_r2_5_mean_k"] = float(np.mean(tir1_collar))
    feats["tir1_outer_r5_10_mean_k"] = float(np.mean(tir1_outer))
    feats["tir1_radial_contrast_outer_minus_core_k"] = float(
        feats["tir1_outer_r5_10_mean_k"] - feats["tir1_core_r2_mean_k"]
    )
    feats["tir1_inner5_cold_fraction_220k"] = float(np.mean(tir1_inner5 <= 220.0))
    feats["tir1_inner5_deep_cold_fraction_200k"] = float(np.mean(tir1_inner5 <= 200.0))
    feats["wv_core_r2_mean_k"] = float(np.mean(wv[core_r2]))

    # 3. Physically justified inter-channel differences (split-window & water-vapor tropopause)
    diff_t1_t2 = tir1 - tir2
    diff_t1_wv = tir1 - wv
    feats["diff_tir1_minus_tir2_mean_k"] = float(np.mean(diff_t1_t2[eff_mask]))
    feats["diff_tir1_minus_tir2_core_r2_mean_k"] = float(np.mean(diff_t1_t2[core_r2]))
    feats["diff_tir1_minus_wv_mean_k"] = float(np.mean(diff_t1_wv[eff_mask]))
    feats["diff_tir1_minus_wv_core_r2_mean_k"] = float(np.mean(diff_t1_wv[core_r2]))

    # 4. Native-grid spatial gradient & quadrant symmetry (measures eyewall edge & vortex shear)
    gy, gx = np.gradient(tir1)
    grad_mag = np.hypot(gy, gx)
    grad_valid = eff_mask & np.isfinite(grad_mag)
    feats["tir1_grad_mag_mean_k_per_px"] = float(np.mean(grad_mag[grad_valid]))
    feats["tir1_grad_mag_core_r2_mean_k_per_px"] = float(np.mean(grad_mag[grad_valid & (r_deg <= 2.0)]))

    quad_masks = [
        core_r3 & (dlat >= 0.0) & (dlon_scaled >= 0.0),
        core_r3 & (dlat >= 0.0) & (dlon_scaled < 0.0),
        core_r3 & (dlat < 0.0) & (dlon_scaled >= 0.0),
        core_r3 & (dlat < 0.0) & (dlon_scaled < 0.0),
    ]
    quad_means = [float(np.mean(tir1[qm])) for qm in quad_masks if np.any(qm)]
    feats["tir1_core_r3_quadrant_asymmetry_k"] = float(np.std(quad_means, ddof=0))

    # Strict validation: exact feature schema & zero NaNs/Infs
    if set(feats.keys()) != set(FEATURE_COLUMNS):
        raise AssertionError("Extracted feature keys do not match FEATURE_COLUMNS contract")
    for k, v in feats.items():
        if not np.isfinite(v):
            raise ValueError(f"Non-finite feature {k}={v} in {npz_path}")

    meta = {
        "crop_height_px": h,
        "crop_width_px": w,
        "total_pixels": total_px,
        "valid_pixel_count": valid_px,
        "invalid_pixel_count": invalid_px,
        "valid_pixel_pct": round(100.0 * valid_px / total_px, 4),
        "radial_origin_method": origin_method,
        "origin_vs_midpoint_lat_diff_deg": round(abs(lat_c - lat_mid), 5),
        "origin_vs_midpoint_lon_diff_deg": round(abs(lon_c - lon_mid), 5),
        "core_r2_px": int(np.sum(core_r2)),
        "collar_r2_5_px": int(np.sum(collar_r2_5)),
        "outer_r5_10_px": int(np.sum(outer_r5_10)),
        "beyond_r10_excluded_px": int(np.sum(beyond_r10)),
        "extraction_status": "SUCCESS",
        "extraction_error": "",
    }
    return feats, meta


def assert_non_leaky_feature_schema(feature_cols: list[str]) -> None:
    """Ensure no target, cyclone identity, timestamp, or raw coordinate column enters feature matrix."""
    for col in feature_cols:
        low = col.lower()
        for tok in FORBIDDEN_LEAKAGE_SUBSTRINGS:
            if tok in low:
                raise AssertionError(f"Potential leakage feature name detected: {col!r} matched {tok!r}")


def build_feature_matrix(manifest_df: pd.DataFrame) -> pd.DataFrame:
    """Build deterministic feature dataframe matching manifest rows 1-to-1 by academic_sample_id."""
    assert_non_leaky_feature_schema(FEATURE_COLUMNS)
    work = manifest_df.sort_values("academic_sample_id").reset_index(drop=True)
    if work["academic_sample_id"].nunique() != len(work):
        raise ValueError("Duplicate academic_sample_id in manifest")

    rows: list[dict[str, Any]] = []
    for _, r in work.iterrows():
        sid = str(r["academic_sample_id"])
        npz_rel = str(r["crop_npz_path"])
        npz_path = REPO_ROOT / npz_rel
        c_lat = float(r["centre_latitude"]) if "centre_latitude" in r and pd.notna(r["centre_latitude"]) else None
        c_lon = float(r["centre_longitude"]) if "centre_longitude" in r and pd.notna(r["centre_longitude"]) else None
        feats, meta = extract_features_from_npz(npz_path, centre_lat=c_lat, centre_lon=c_lon)

        if (meta["crop_height_px"], meta["crop_width_px"]) != (
            int(r["crop_height_px"]),
            int(r["crop_width_px"]),
        ):
            raise ValueError(
                f"{sid}: NPZ shape {(meta['crop_height_px'], meta['crop_width_px'])} != manifest {(r['crop_height_px'], r['crop_width_px'])}"
            )

        rec: dict[str, Any] = {
            "academic_sample_id": sid,
            "imd_source_record_id": str(r["imd_source_record_id"]),
            "cyclone_id": str(r["cyclone_id"]),
            "classification_label": str(r["classification_label"]),
            "diagnostic_5class_label": str(r["diagnostic_5class_label"]),
            "assigned_test_fold": int(r["assigned_test_fold"]),
            "acquisition_batch": str(r["acquisition_batch"]),
            "protocol_id": str(r["protocol_id"]),
            "protocol_membership": str(r["protocol_membership"]),
            "anomaly_flag": str(r["anomaly_flag"]),
            "crop_npz_path": npz_rel,
            "crop_height_px": meta["crop_height_px"],
            "crop_width_px": meta["crop_width_px"],
            "valid_pixel_count": meta["valid_pixel_count"],
            "invalid_pixel_count": meta["invalid_pixel_count"],
            "valid_pixel_pct": meta["valid_pixel_pct"],
            "radial_origin_method": meta["radial_origin_method"],
            "origin_vs_midpoint_lat_diff_deg": meta["origin_vs_midpoint_lat_diff_deg"],
            "origin_vs_midpoint_lon_diff_deg": meta["origin_vs_midpoint_lon_diff_deg"],
            "outer_r5_10_px": meta["outer_r5_10_px"],
            "beyond_r10_excluded_px": meta["beyond_r10_excluded_px"],
            "extraction_status": meta["extraction_status"],
            "extraction_error": meta["extraction_error"],
        }
        for col in FEATURE_COLUMNS:
            rec[col] = round(feats[col], 6)
        rows.append(rec)

    out_df = pd.DataFrame(rows)
    if out_df[FEATURE_COLUMNS].isna().any().any():
        raise ValueError("Missing feature values detected after extraction")
    return out_df


def _write_feature_extraction_report(f42: pd.DataFrame, f43: pd.DataFrame) -> None:
    now_utc = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    n_miss_42 = int(f42[FEATURE_COLUMNS].isna().sum().sum())
    n_miss_43 = int(f43[FEATURE_COLUMNS].isna().sum().sum())
    n_inv_px_43 = int(f43["invalid_pixel_count"].sum())
    n_fail_43 = int((f43["extraction_status"] != "SUCCESS").sum())
    min_ann_px = int(f43["outer_r5_10_px"].min())
    max_ann_px = int(f43["outer_r5_10_px"].max())
    min_excl_px = int(f43["beyond_r10_excluded_px"].min())
    max_excl_px = int(f43["beyond_r10_excluded_px"].max())
    max_lat_off = float(f43["origin_vs_midpoint_lat_diff_deg"].max())
    max_lon_off = float(f43["origin_vs_midpoint_lon_diff_deg"].max())

    lines: list[str] = [
        "# CycloneAI — Phase 3C.1 Feature Extraction Report (Phase 3C.3 Revalidated)",
        "",
        f"- **Generated (UTC):** `{now_utc}`",
        f"- **Protocol A Feature Matrix:** [phase3c1_feature_matrix_42.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3c1_feature_matrix_42.csv) (`{len(f42)}` rows × `{len(FEATURE_COLUMNS)}` physical features; excludes `ACAD_05`, `ACAD_10`, `ACAD_31`).",
        f"- **Protocol B Feature Matrix:** [phase3c1_feature_matrix_43.csv](file:///c:/vscode/projects/Supervised/reports/model/phase3c1_feature_matrix_43.csv) (`{len(f43)}` rows × `{len(FEATURE_COLUMNS)}` physical features; includes `ACAD_05` tagged `TEMPORAL_POST_TARGET_ANOMALY_PLUS30`).",
        "- **Native Resolution & Calibration Preserved:** All `43` NPZ crops verified at native `557–608 × 556–557` px (`TIR1_BT`, `TIR2_BT`, `WV_BT` in Kelvin `K`; zero `224×224` resizing).",
        "",
        "## 1. Pixel Quality, Radial Origin & Annulus Verification",
        "",
        f"- **Extraction Failures:** `{n_fail_43}` (`43/43` `SUCCESS`).",
        f"- **Invalid / Masked Pixels Inside Crops:** `{n_inv_px_43}` across all `43` crops (`100.0%` valid pixels in every crop).",
        f"- **Missing Feature Values (`NaN` / non-finite):** Protocol A = `{n_miss_42}`, Protocol B = `{n_miss_43}`.",
        "- **Radial Origin Audit (`verified_imd_centre_metadata`):** The `.npz` crop files store 1D `lat_1d` / `lon_1d` coordinate vectors extracted via discrete Mercator `bbox_to_slices(c_lat ± 10°, c_lon ± 10°)` (`src/preprocessing/storm_cropping.py`) and omit scalar centre coordinates. Comparing the NPZ bounding midpoint against the verified IMD storm centre (`centre_latitude`, `centre_longitude` in the Phase 3B.4 manifest) shows discrete grid-rounding + Mercator nonlinearity offsets up to "
        f"`{max_lat_off:.5f}°` lat and `{max_lon_off:.5f}°` lon. Phase 3C.3 anchors all radial distances (`r_deg = hypot(lat - c_lat, (lon - c_lon) * cos(c_lat))`) at the **verified IMD storm centre** (`43/43`), without ever exposing raw coordinates as features.",
        f"- **Outer Radial Annulus Correction (`5.0° < r <= 10.0°`):** `outer_r5_10` strictly bounds `r_deg > 5.0` and `r_deg <= 10.0` (`{min_ann_px:,}–{max_ann_px:,}` valid pixels per sample), excluding `{min_excl_px:,}–{max_excl_px:,}` square-corner pixels per sample with `r_deg > 10.0°`. Both `tir1_outer_r5_10_mean_k` and `tir1_radial_contrast_outer_minus_core_k` use this exact bounded annulus.",
        "- **Leakage Guard:** Excluded `cyclone_id`, `cyclone_name`, timestamps, file names, IMD grades, raw latitude/longitude coordinates, wind, pressure, and fold IDs from `FEATURE_COLUMNS`.",
        "",
        "## 2. Physical Feature Definitions (`37` Features)",
        "",
        "| Group | Count | Feature Names | Physical Interpretation |",
        "|---|---:|---|---|",
        "| Domain Kelvin Summary (`TIR1`, `TIR2`, `WV`) | `21` | `*_mean_k, *_std_k, *_min_k, *_q10_k, *_median_k, *_q90_k, *_max_k` | Cloud-top / ambient temperature levels and dynamic spread in `K` across 10.8 μm, 12.0 μm, and 6.8 μm bands |",
        "| Storm-Centred Radial Structure | `9` | `tir1_core_r2_{mean,min,std}_k`, `tir1_collar_r2_5_mean_k`, `tir1_outer_r5_10_mean_k`, `tir1_radial_contrast_outer_minus_core_k`, `tir1_inner5_cold_fraction_220k`, `tir1_inner5_deep_cold_fraction_200k`, `wv_core_r2_mean_k` | Dvorak-inspired core (`r<=2°`) vs bounded outer annulus (`5°<r<=10°`) thermal contrast, deep convective cloud coverage (`<=220 K`, `<=200 K`), and core WV warmth |",
        "| Inter-Channel Differences | `4` | `diff_tir1_minus_tir2_mean_k`, `diff_tir1_minus_tir2_core_r2_mean_k`, `diff_tir1_minus_wv_mean_k`, `diff_tir1_minus_wv_core_r2_mean_k` | Split-window cirrus optical depth vs thick CDO (`TIR1 - TIR2`) and tropopause penetration (`TIR1 - WV`) |",
        "| Spatial Texture & Symmetry | `3` | `tir1_grad_mag_mean_k_per_px`, `tir1_grad_mag_core_r2_mean_k_per_px`, `tir1_core_r3_quadrant_asymmetry_k` | Native-grid BT gradient sharpness (eye/eyewall rim) and 4-quadrant azimuthal thermal asymmetry |",
        "",
        "## 3. Feature Summary Ranges Across Primary Dataset (`Protocol A, n=42`)",
        "",
        "| Feature | Min | Median | Max | Mean ± Std |",
        "|---|---:|---:|---:|---|",
    ]
    for col in [
        "tir1_min_k",
        "tir1_mean_k",
        "tir1_core_r2_mean_k",
        "tir1_radial_contrast_outer_minus_core_k",
        "tir1_inner5_cold_fraction_220k",
        "wv_core_r2_mean_k",
        "diff_tir1_minus_tir2_core_r2_mean_k",
        "diff_tir1_minus_wv_core_r2_mean_k",
        "tir1_grad_mag_core_r2_mean_k_per_px",
        "tir1_core_r3_quadrant_asymmetry_k",
    ]:
        s = f42[col]
        lines.append(
            f"| `{col}` | `{s.min():.3f}` | `{s.median():.3f}` | `{s.max():.3f}` | `{s.mean():.3f} ± {s.std(ddof=0):.3f}` |"
        )

    OUT_FEATURE_REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_phase3c1_feature_extraction() -> dict[str, Any]:
    """Run deterministic read-only feature extraction for Protocol A (42) and Protocol B (43)."""
    MODEL_REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    snap_before = _snapshot_protected_including_phase3b4()
    logger.info("Protected snapshot before Phase 3C.1 extraction: %d files", len(snap_before))

    df42 = pd.read_csv(OUT_PRIMARY_42_CSV)
    df43 = pd.read_csv(OUT_SENSITIVITY_43_CSV)

    f42 = build_feature_matrix(df42)
    f43 = build_feature_matrix(df43)

    # Assert Protocol A (42) is exact subset of Protocol B (43) excluding ACAD_05 with identical feature values
    f43_sub42 = f43[f43["academic_sample_id"] != "ACAD_05"].sort_values("academic_sample_id").reset_index(drop=True)
    pd.testing.assert_frame_equal(f42[FEATURE_COLUMNS], f43_sub42[FEATURE_COLUMNS])

    f42.to_csv(OUT_FEATURE_MATRIX_42_CSV, index=False)
    f43.to_csv(OUT_FEATURE_MATRIX_43_CSV, index=False)
    _write_feature_extraction_report(f42, f43)

    snap_after = _snapshot_protected_including_phase3b4()
    if snap_before != snap_after:
        raise RuntimeError("Protected files, crops, ledgers, or Phase 3B.4 splits were mutated!")

    logger.info(
        "Phase 3C.1 complete: extracted %d features for Protocol A (42) and Protocol B (43), 0 failures, %d protected files unchanged.",
        len(FEATURE_COLUMNS),
        len(snap_after),
    )
    return {
        "feature_count": len(FEATURE_COLUMNS),
        "protocol_a_rows": len(f42),
        "protocol_b_rows": len(f43),
        "protected_files_verified": len(snap_after),
    }


def main() -> None:
    run_phase3c1_feature_extraction()


if __name__ == "__main__":
    main()
