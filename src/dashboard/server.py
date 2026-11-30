"""Phase 4B CycloneAI Research Dashboard HTTP Server & Meteorological API.

Serves the static dark-navy meteorological dashboard (dashboard/) and exposes read-only
research analytics plus Phase 4A RandomForest / LogisticRegression inference endpoints.
Zero external web frameworks required (Python stdlib ThreadingHTTPServer).
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import logging
import math
import mimetypes
import tempfile
from functools import lru_cache
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.data.build_phase3b4_splits import (
    MODEL_REPORTS_DIR,
    OUT_FOLDS_42_CSV,
    OUT_PRIMARY_42_CSV,
    OUT_SENSITIVITY_43_CSV,
    REPO_ROOT,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.features.extract_kelvin_features import OUT_FEATURE_MATRIX_42_CSV
from src.models.analyze_phase3d_interpretation import (
    OUT_PHASE3D_BASIN_PLAT_JSON,
    OUT_PHASE3D_CYCLONE_ERR_CSV,
    OUT_PHASE3D_FEAT_STAB_CSV,
    STAGE_RANK,
)
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, OUT_OOF_CNN_CSV
from src.models.inference_pipeline import (
    InputValidationError,
    load_phase4a_bundle,
    predict_from_npz,
    predict_from_npz_bytes,
)
from src.models.train_classical_baselines import OUT_METRICS_42_JSON, OUT_OOF_PREDS_42_CSV

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("cycloneai_dashboard")

DASHBOARD_DIR = REPO_ROOT / "dashboard"

DASHBOARD_RESEARCH_WARNING = (
    "RESEARCH PROTOTYPE ONLY — NOT FOR OPERATIONAL FORECASTING OR CYCLONE WARNING. "
    "Persisted models were fit on all 42 approved Protocol A observations (30 cyclones) strictly for "
    "academic demonstration and do NOT constitute independent external validation. "
    "Reference 3-fold cyclone-grouped CV Macro-F1 is 0.2108 (Random Forest) and 0.1967 "
    "(Logistic Regression). Random Forest outputs raw averaged tree-vote proportions. "
    "Logistic Regression outputs uncalibrated model probability estimates. Neither has undergone "
    "probability calibration, and neither should be interpreted as calibrated confidence. "
    "Storm-centre coordinates with documented provenance are required."
)


def _render_npz_imagery_png(
    npz_path: Path,
    title_prefix: str,
    centre_lat: float | None = None,
    centre_lon: float | None = None,
) -> bytes:
    """Render genuine 3-channel calibrated Kelvin satellite imagery (TIR1, TIR2, WV) to PNG."""
    with np.load(npz_path, allow_pickle=False) as z:
        tir1 = z["TIR1_BT"].astype(np.float64)
        tir2 = z["TIR2_BT"].astype(np.float64)
        wv = z["WV_BT"].astype(np.float64)
        lat_1d = z["lat_1d"].astype(np.float64)
        lon_1d = z["lon_1d"].astype(np.float64)

    lat_c = float(centre_lat) if centre_lat is not None else 0.5 * (float(lat_1d.min()) + float(lat_1d.max()))
    lon_c = float(centre_lon) if centre_lon is not None else 0.5 * (float(lon_1d.min()) + float(lon_1d.max()))

    # Subsample by 2 for crisp fast web rendering without distorting cloud structure
    step = 2 if tir1.shape[0] >= 400 else 1
    t1_s = tir1[::step, ::step]
    t2_s = tir2[::step, ::step]
    wv_s = wv[::step, ::step]
    extent = [float(lon_1d.min()), float(lon_1d.max()), float(lat_1d.min()), float(lat_1d.max())]
    origin = "lower" if lat_1d[-1] > lat_1d[0] else "upper"

    fig, axes = plt.subplots(1, 3, figsize=(14.4, 4.7), dpi=140, facecolor="#0b1220")
    specs = [
        ("TIR1_BT (10.8 um IR Window)", t1_s, "inferno_r", 185.0, 305.0, "#22d3ee"),
        ("TIR2_BT (12.0 um Split Window)", t2_s, "inferno_r", 185.0, 305.0, "#22d3ee"),
        ("WV_BT (6.5 um Water Vapor)", wv_s, "viridis_r", 185.0, 265.0, "#fb923c"),
    ]

    theta = np.linspace(0.0, 2.0 * np.pi, 180)
    cos_lat = max(0.2, float(np.cos(np.deg2rad(lat_c))))

    for ax, (ch_title, arr, cmap, vmin, vmax, ring_color) in zip(axes, specs):
        ax.set_facecolor("#111a2e")
        im = ax.imshow(arr, cmap=cmap, vmin=vmin, vmax=vmax, extent=extent, origin=origin, aspect="auto")
        # Storm centre crosshair & physical radial rings (2 deg core, 5 deg collar)
        ax.plot(lon_c, lat_c, marker="+", color=ring_color, markersize=10, markeredgewidth=1.6)
        for rad_deg, ls in ((2.0, "-"), (5.0, "--")):
            ax.plot(
                lon_c + (rad_deg / cos_lat) * np.cos(theta),
                lat_c + rad_deg * np.sin(theta),
                color=ring_color,
                linestyle=ls,
                linewidth=0.95,
                alpha=0.85,
            )
        ax.set_title(ch_title, color="#e2e8f0", fontsize=10.0, pad=7)
        ax.set_xlabel("Longitude (deg E)", color="#94a3b8", fontsize=8.5)
        ax.set_ylabel("Latitude (deg N)" if ax is axes[0] else "", color="#94a3b8", fontsize=8.5)
        ax.tick_params(colors="#94a3b8", labelsize=8)
        for spine in ax.spines.values():
            spine.set_edgecolor("#26344d")
        cbar = fig.colorbar(im, ax=ax, fraction=0.046, pad=0.03)
        cbar.set_label("Brightness Temp (K)", color="#cbd5e1", fontsize=8)
        cbar.ax.tick_params(colors="#94a3b8", labelsize=7.5)

    fig.suptitle(
        f"{title_prefix} | Known Centre=({lat_c:.2f}N, {lon_c:.2f}E) | Rings: r=2 deg (solid), r=5 deg (dashed)",
        color="#f8fafc",
        fontsize=11.0,
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.94])
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return buf.getvalue()


class CycloneAIAppContext:
    """In-memory read-only cache of approved Phase 3B–4A artifacts for the dashboard server."""

    def __init__(self) -> None:
        self.bundle = load_phase4a_bundle()
        self.primary_df = pd.read_csv(OUT_PRIMARY_42_CSV)
        self.sensitivity_df = pd.read_csv(OUT_SENSITIVITY_43_CSV)
        self.features_df = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
        self.folds_df = pd.read_csv(OUT_FOLDS_42_CSV)
        self.metrics_42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
        self.metrics_cnn = json.loads(OUT_METRICS_CNN_JSON.read_text(encoding="utf-8"))
        self.feat_stab_df = pd.read_csv(OUT_PHASE3D_FEAT_STAB_CSV)
        self.basin_plat = json.loads(OUT_PHASE3D_BASIN_PLAT_JSON.read_text(encoding="utf-8"))
        self.cyclone_err_df = pd.read_csv(OUT_PHASE3D_CYCLONE_ERR_CSV)
        self.oof_classical = pd.read_csv(OUT_OOF_PREDS_42_CSV)
        self.oof_cnn = pd.read_csv(OUT_OOF_CNN_CSV)

        self.primary_by_id = self.primary_df.set_index("academic_sample_id", drop=False)
        self.features_by_id = self.features_df.set_index("academic_sample_id", drop=False)

    @lru_cache(maxsize=64)
    def get_sample_imagery_png(self, sample_id: str) -> bytes:
        row = self.primary_by_id.loc[sample_id]
        npz_path = REPO_ROOT / str(row["crop_npz_path"])
        title = (
            f"{sample_id} ({row['cyclone_id']} {row['cyclone_name']}) — "
            f"{row['classification_label']} | {row['satellite_platform']}"
        )
        return _render_npz_imagery_png(
            npz_path,
            title_prefix=title,
            centre_lat=float(row["centre_latitude"]),
            centre_lon=float(row["centre_longitude"]),
        )

    def build_overview_payload(self) -> dict[str, Any]:
        rf_m = self.metrics_42["primary_6class"]["models"]["RandomForestClassifier"]["pooled_oof_metrics"]
        lr_m = self.metrics_42["primary_6class"]["models"]["LogisticRegression"]["pooled_oof_metrics"]
        return {
            "project_name": "CycloneSense",
            "subtitle": "INSAT-3D/3DR Tropical Cyclone Intensity Classification Research Prototype",
            "model_version": self.bundle["model_version"],
            "is_operational_system": False,
            "data_sources": [
                "MOSDAC INSAT-3D L1C (3DIMG_L1C_SGP) & INSAT-3DR L1C (3RIMG_L1C_SGP)",
                "Calibrated 3-channel Brightness Temperature crops (TIR1_BT, TIR2_BT, WV_BT in Kelvin)",
                "IMD Best-Track Archive (North Indian Ocean, 2016–2025)",
            ],
            "dataset_summary": {
                "n_observations": 42,
                "n_cyclones": 30,
                "n_classes": 6,
                "class_order": list(CLASS_ORDER),
                "cv_scheme": "3-fold StratifiedGroupKFold grouped by cyclone_id",
            },
            "approved_benchmarks": {
                "evaluation_scope_label": "GROUPED CROSS-VALIDATION",
                "random_forest_macro_f1": rf_m["macro_f1"],
                "random_forest_accuracy": rf_m["overall_accuracy"],
                "random_forest_accuracy_pct": round(100.0 * float(rf_m["overall_accuracy"]), 2),
                "random_forest_balanced_accuracy": rf_m["balanced_accuracy"],
                "logistic_regression_macro_f1": lr_m["macro_f1"],
                "logistic_regression_accuracy": lr_m["overall_accuracy"],
                "logistic_regression_accuracy_pct": round(100.0 * float(lr_m["overall_accuracy"]), 2),
                "svc_macro_f1": self.metrics_42["primary_6class"]["models"]["SVC"]["pooled_oof_metrics"]["macro_f1"],
                "cnn_macro_f1": self.metrics_cnn["pooled_oof_metrics"]["macro_f1"],
                "dummy_macro_f1": self.metrics_42["primary_6class"]["models"]["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"],
            },
            "scope_labels": {
                "in_sample": "IN-SAMPLE DEMONSTRATION",
                "grouped_cv": "GROUPED CROSS-VALIDATION",
                "external_input": "EXTERNAL INPUT",
            },
            "warning": DASHBOARD_RESEARCH_WARNING,
        }

    def build_samples_list(self) -> list[dict[str, Any]]:
        rows = []
        for _, r in self.primary_df.iterrows():
            sid = str(r["academic_sample_id"])
            f = self.features_by_id.loc[sid]
            rows.append(
                {
                    "academic_sample_id": sid,
                    "cyclone_id": str(r["cyclone_id"]),
                    "cyclone_name": str(r["cyclone_name"]),
                    "year": int(r["year"]),
                    "basin": str(r["basin"]),
                    "classification_label": str(r["classification_label"]),
                    "diagnostic_5class_label": str(r["diagnostic_5class_label"]),
                    "satellite_platform": str(r["satellite_platform"]),
                    "product_identifier": str(r["product_identifier"]),
                    "crop_height_px": int(r["crop_height_px"]),
                    "crop_width_px": int(r["crop_width_px"]),
                    "overall_valid_pct": float(r["overall_valid_pct"]),
                    "centre_latitude": float(r["centre_latitude"]),
                    "centre_longitude": float(r["centre_longitude"]),
                    "geo_bounds": {
                        "lat_min": float(r["geo_lat_min"]),
                        "lat_max": float(r["geo_lat_max"]),
                        "lon_min": float(r["geo_lon_min"]),
                        "lon_max": float(r["geo_lon_max"]),
                    },
                    "imd_source_timestamp_utc": str(r["imd_source_timestamp_utc"]),
                    "hdf5_nominal_timestamp_utc": str(r["hdf5_nominal_timestamp_utc"]),
                    "offset_minutes_recomputed": float(r["offset_minutes_recomputed"]),
                    "physical_temporal_role_recomputed": str(r["physical_temporal_role_recomputed"]),
                    "assigned_test_fold": int(r["assigned_test_fold"]),
                    "channel_kelvin_summary": {
                        "TIR1_BT": {"min": round(float(f["tir1_min_k"]), 2), "mean": round(float(f["tir1_mean_k"]), 2), "max": round(float(f["tir1_max_k"]), 2)},
                        "TIR2_BT": {"min": round(float(f["tir2_min_k"]), 2), "mean": round(float(f["tir2_mean_k"]), 2), "max": round(float(f["tir2_max_k"]), 2)},
                        "WV_BT": {"min": round(float(f["wv_min_k"]), 2), "mean": round(float(f["wv_mean_k"]), 2), "max": round(float(f["wv_max_k"]), 2)},
                    },
                }
            )
        return rows

    def build_model_comparison_payload(self) -> dict[str, Any]:
        p6 = self.metrics_42["primary_6class"]["models"]
        s5 = self.metrics_42["secondary_5class_diagnostic"]["models"]

        primary_models = {}
        for mname in ("RandomForestClassifier", "LogisticRegression", "SVC", "DummyClassifier"):
            primary_models[mname] = {
                "pooled": p6[mname]["pooled_oof_metrics"],
                "fold_metrics": p6[mname]["fold_metrics"],
            }
        primary_models["SmallCycloneCNN"] = {
            "pooled": self.metrics_cnn["pooled_oof_metrics"],
            "fold_metrics": self.metrics_cnn["fold_metrics"],
        }

        secondary_5class_models = {
            mname: {
                "pooled": s5[mname]["pooled_oof_metrics"],
                "fold_metrics": s5[mname]["fold_metrics"],
            }
            for mname in ("LogisticRegression", "SVC", "RandomForestClassifier", "DummyClassifier")
        }

        return {
            "primary_6class": {
                "protocol": "PROTOCOL_A_PRIMARY",
                "n_observations": 42,
                "n_cyclones": 30,
                "labels_order": list(CLASS_ORDER),
                "models": primary_models,
            },
            "secondary_5class_diagnostic": {
                "protocol": "PROTOCOL_A_PRIMARY",
                "n_observations": 42,
                "n_cyclones": 30,
                "labels_order": ["D", "DD", "CS", "SCS", "VSCS+"],
                "separation_note": (
                    "Separate diagnostic experiment merging VSCS (n=7) and ESCS+ (n=5) into VSCS+ (n=12). "
                    "Never combine or conflate with the primary 6-class benchmark."
                ),
                "models": secondary_5class_models,
            },
        }

    def build_explainability_payload(self) -> dict[str, Any]:
        rf_stab = (
            self.feat_stab_df[self.feat_stab_df["model_name"] == "RandomForestClassifier"]
            .sort_values("mean_rank")
            .head(15)
            .to_dict("records")
        )
        lr_stab = (
            self.feat_stab_df[self.feat_stab_df["model_name"] == "LogisticRegression"]
            .sort_values("mean_rank")
            .head(15)
            .to_dict("records")
        )

        # Kelvin & radial statistics grouped by true class (Protocol A, n=42)
        radial_cols = [
            "tir1_mean_k",
            "wv_mean_k",
            "tir1_core_r2_mean_k",
            "tir1_core_r2_min_k",
            "tir1_collar_r2_5_mean_k",
            "tir1_outer_r5_10_mean_k",
            "tir1_radial_contrast_outer_minus_core_k",
            "tir1_inner5_cold_fraction_220k",
            "tir1_inner5_deep_cold_fraction_200k",
        ]
        by_class_stats = []
        for cls in CLASS_ORDER:
            sub = self.features_df[self.features_df["classification_label"] == cls]
            rec = {"class_label": cls, "n_observations": int(len(sub)), "n_cyclones": int(sub["cyclone_id"].nunique())}
            for col in radial_cols:
                rec[col] = round(float(sub[col].median()), 3)
            by_class_stats.append(rec)

        # Error severity & confused class pairs for RandomForest and LogisticRegression (Primary 6-class OOF)
        oof6 = self.oof_classical[self.oof_classical["experiment_arm"] == "primary_6class"]
        error_patterns = {}
        for mname in ("RandomForestClassifier", "LogisticRegression", "SVC"):
            sub = oof6[oof6["model_name"] == mname]
            deltas = np.abs(sub["y_pred"].map(STAGE_RANK).to_numpy() - sub["y_true"].map(STAGE_RANK).to_numpy())
            err_sub = sub[sub["y_true"] != sub["y_pred"]]
            pairs = (
                err_sub.groupby(["y_true", "y_pred"])
                .size()
                .reset_index(name="count")
                .sort_values("count", ascending=False)
                .head(8)
                .to_dict("records")
            )
            error_patterns[mname] = {
                "stage_error_counts": {
                    "exact_0": int(np.sum(deltas == 0)),
                    "adjacent_1": int(np.sum(deltas == 1)),
                    "moderate_2": int(np.sum(deltas == 2)),
                    "severe_ge3": int(np.sum(deltas >= 3)),
                    "mean_abs_stage_error": round(float(np.mean(deltas)), 4),
                },
                "top_confused_pairs": pairs,
            }

        return {
            "causality_disclaimer": (
                "Feature importance and Logistic Regression coefficients summarize predictive weight "
                "across the three 27–29 observation training folds only. They do NOT establish "
                "physical causality or hurricane thermodynamic mechanisms."
            ),
            "feature_stability": {
                "RandomForestClassifier": rf_stab,
                "LogisticRegression": lr_stab,
                "cross_fold_spearman": {
                    "RandomForestClassifier_mean": 0.6434,
                    "LogisticRegression_mean": 0.5689,
                },
            },
            "class_radial_and_kelvin_medians": by_class_stats,
            "error_patterns": error_patterns,
        }

    def build_dataset_explorer_payload(self) -> dict[str, Any]:
        acad05 = self.sensitivity_df[self.sensitivity_df["academic_sample_id"] == "ACAD_05"].iloc[0]
        class_counts = [
            {
                "class_label": cls,
                "n_observations": int((self.primary_df["classification_label"] == cls).sum()),
                "n_cyclones": int(self.primary_df.loc[self.primary_df["classification_label"] == cls, "cyclone_id"].nunique()),
            }
            for cls in CLASS_ORDER
        ]
        temporal_offsets = (
            self.primary_df["offset_minutes_recomputed"]
            .value_counts()
            .sort_index()
            .to_dict()
        )
        cyclones = (
            self.primary_df.groupby("cyclone_id")
            .agg(
                cyclone_name=("cyclone_name", "first"),
                year=("year", "first"),
                basin=("basin", "first"),
                satellite_platform=("satellite_platform", "first"),
                n_observations=("academic_sample_id", "count"),
                classes=("classification_label", lambda s: ", ".join(s.tolist())),
                assigned_test_fold=("assigned_test_fold", "first"),
            )
            .reset_index()
            .sort_values(["year", "cyclone_id"])
            .to_dict("records")
        )

        return {
            "total_observations": 42,
            "total_cyclones": 30,
            "class_distribution": class_counts,
            "basins": {
                k: {
                    "n_observations": v["n_observations"],
                    "n_independent_cyclones": v["n_independent_cyclones"],
                    "class_support_observations": v["class_support_observations"],
                }
                for k, v in self.basin_plat["basins"].items()
            },
            "platforms": {
                k: {
                    "n_observations": v["n_observations"],
                    "n_independent_cyclones": v["n_independent_cyclones"],
                    "missing_classes": v["missing_classes"],
                    "class_support_observations": v["class_support_observations"],
                }
                for k, v in self.basin_plat["platforms"].items()
            },
            "temporal_offsets_minutes": {str(float(k)): int(v) for k, v in temporal_offsets.items()},
            "acad_05_exclusion": {
                "academic_sample_id": "ACAD_05",
                "cyclone_id": str(acad05["cyclone_id"]),
                "cyclone_name": str(acad05["cyclone_name"]),
                "classification_label": str(acad05["classification_label"]),
                "imd_source_timestamp_utc": str(acad05["imd_source_timestamp_utc"]),
                "hdf5_nominal_timestamp_utc": str(acad05["hdf5_nominal_timestamp_utc"]),
                "hdf5_scan_start_utc": str(acad05["hdf5_scan_start_utc"]),
                "hdf5_scan_end_utc": str(acad05["hdf5_scan_end_utc"]),
                "offset_minutes_recomputed": float(acad05["offset_minutes_recomputed"]),
                "physical_temporal_role_recomputed": str(acad05["physical_temporal_role_recomputed"]),
                "reason": (
                    "Excluded from Protocol A (42 observations) because its actual INSAT-3D scan "
                    "window (21:30:03–21:56:53 UTC) lies entirely +30 minutes AFTER the 21:00:00 UTC "
                    "IMD best-track target timestamp (POST_TARGET). Preserved solely in the separate "
                    "Protocol B (n=43) temporal sensitivity arm."
                ),
            },
            "cyclones": cyclones,
        }


def _sanitize_for_json(obj: Any) -> Any:
    """Recursively convert non-finite floats (NaN, +Inf, -Inf) to None for strict RFC 8259 JSON."""
    if obj is None:
        return None
    if isinstance(obj, (bool, np.bool_)):
        return bool(obj)
    if isinstance(obj, (int, np.integer)):
        return int(obj)
    if isinstance(obj, (float, np.floating)):
        val = float(obj)
        return val if math.isfinite(val) else None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        return {str(k): _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return [_sanitize_for_json(v) for v in obj.tolist()]
    if pd.isna(obj):
        return None
    return obj


def make_request_handler(ctx: CycloneAIAppContext) -> type[BaseHTTPRequestHandler]:
    """Bind CycloneAIAppContext cleanly into an HTTP request handler class."""

    class CycloneHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            logger.info("HTTP %s - %s", self.address_string(), format % args)

        def _send_json(self, status: int, payload: Any) -> None:
            sanitized = _sanitize_for_json(payload)
            raw = json.dumps(sanitized, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _send_bytes(self, status: int, content_type: str, data: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _read_body_bytes(self) -> bytes:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length < 0 or length > 64 * 1024 * 1024:
                raise InputValidationError("Request payload exceeds maximum supported size (64 MB).")
            return self.rfile.read(length) if length > 0 else b""

        def do_GET(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/" or path == "/index.html":
                html_path = DASHBOARD_DIR / "index.html"
                return self._send_bytes(HTTPStatus.OK, "text/html; charset=utf-8", html_path.read_bytes())

            if path in ("/styles.css", "/app.js"):
                f_path = DASHBOARD_DIR / path.lstrip("/")
                if f_path.exists():
                    ctype, _ = mimetypes.guess_type(str(f_path))
                    return self._send_bytes(HTTPStatus.OK, f"{ctype or 'text/plain'}; charset=utf-8", f_path.read_bytes())

            if path == "/api/health":
                return self._send_json(HTTPStatus.OK, {"status": "ok", "model_version": ctx.bundle["model_version"]})
            if path == "/api/overview":
                return self._send_json(HTTPStatus.OK, ctx.build_overview_payload())
            if path == "/api/samples":
                return self._send_json(HTTPStatus.OK, {"samples": ctx.build_samples_list()})
            if path == "/api/model-comparison":
                return self._send_json(HTTPStatus.OK, ctx.build_model_comparison_payload())
            if path == "/api/explainability":
                return self._send_json(HTTPStatus.OK, ctx.build_explainability_payload())
            if path == "/api/dataset-explorer":
                return self._send_json(HTTPStatus.OK, ctx.build_dataset_explorer_payload())

            if path.startswith("/api/sample/") and path.endswith("/imagery.png"):
                parts = path.strip("/").split("/")
                if len(parts) == 4:
                    sid = parts[2]
                    if sid not in ctx.primary_by_id.index:
                        return self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Unknown academic sample ID: {sid}"})
                    png = ctx.get_sample_imagery_png(sid)
                    return self._send_bytes(HTTPStatus.OK, "image/png", png)

            return self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint not found: {path}"})

        def do_POST(self) -> None:  # noqa: N802
            parsed = urlparse(self.path)
            path = parsed.path

            if path == "/api/predict/sample":
                try:
                    body = json.loads(self._read_body_bytes().decode("utf-8"))
                    sid = str(body.get("academic_sample_id", "")).strip()
                    if sid not in ctx.primary_by_id.index:
                        raise InputValidationError(f"Unknown academic_sample_id: {sid!r}")
                    row = ctx.primary_by_id.loc[sid]
                    res = predict_from_npz(
                        REPO_ROOT / str(row["crop_npz_path"]),
                        centre_lat=float(row["centre_latitude"]),
                        centre_lon=float(row["centre_longitude"]),
                        centre_source_category="IMD_BEST_TRACK",
                        centre_source_reference=f"{row['imd_source_record_id']} | {row['imd_source_timestamp_utc']}",
                        bundle=ctx.bundle,
                        evaluation_scope="IN-SAMPLE DEMONSTRATION",
                        centre_provenance=f"Verified IMD Best-Track metadata ({row['imd_source_record_id']}, {row['imd_source_timestamp_utc']})",
                    )
                    res["sample_metadata"] = {
                        "academic_sample_id": sid,
                        "cyclone_id": str(row["cyclone_id"]),
                        "cyclone_name": str(row["cyclone_name"]),
                        "true_imd_class_reference": str(row["classification_label"]),
                        "satellite_platform": str(row["satellite_platform"]),
                        "basin": str(row["basin"]),
                        "assigned_cv_fold": int(row["assigned_test_fold"]),
                    }
                    res["imagery_url"] = f"/api/sample/{sid}/imagery.png"
                    res["research_prototype_warning"] = DASHBOARD_RESEARCH_WARNING
                    return self._send_json(HTTPStatus.OK, res)
                except InputValidationError as exc:
                    return self._send_json(HTTPStatus.BAD_REQUEST, {"input_validation_status": "REJECTED", "error": str(exc)})
                except Exception as exc:
                    return self._send_json(HTTPStatus.BAD_REQUEST, {"input_validation_status": "REJECTED", "error": f"Invalid request: {exc}"})

            if path == "/api/predict/upload":
                try:
                    raw_bytes = self._read_body_bytes()
                    filename = str(self.headers.get("X-Filename", "upload.npz"))
                    clat_hdr = self.headers.get("X-Centre-Lat", "").strip()
                    clon_hdr = self.headers.get("X-Centre-Lon", "").strip()
                    src_cat = self.headers.get("X-Centre-Source-Category", "").strip()
                    src_ref = self.headers.get("X-Centre-Source-Ref", "").strip()
                    if not clat_hdr or not clon_hdr:
                        raise InputValidationError(
                            "Explicit storm centre latitude and longitude (X-Centre-Lat, X-Centre-Lon) with "
                            "documented provenance are required for uploaded crop classification; midpoint fallback is not permitted."
                        )
                    if not src_cat or not src_ref:
                        raise InputValidationError(
                            "Documented storm centre source category (X-Centre-Source-Category) and source "
                            "reference/description (X-Centre-Source-Ref) are required for uploaded crop classification."
                        )
                    try:
                        clat = float(clat_hdr)
                        clon = float(clon_hdr)
                    except ValueError as exc:
                        raise InputValidationError("Storm centre coordinates must be valid finite decimal numbers.") from exc

                    res = predict_from_npz_bytes(
                        raw_bytes,
                        filename=filename,
                        centre_lat=clat,
                        centre_lon=clon,
                        centre_source_category=src_cat,
                        centre_source_reference=src_ref,
                        bundle=ctx.bundle,
                        evaluation_scope="EXTERNAL INPUT",
                    )
                    # Render genuine visualization of the validated uploaded NPZ
                    with tempfile.NamedTemporaryFile(suffix=".npz", delete=False) as tmp:
                        tmp.write(raw_bytes)
                        tmp_path = Path(tmp.name)
                    try:
                        png_bytes = _render_npz_imagery_png(
                            tmp_path,
                            title_prefix=f"Uploaded Crop ({filename})",
                            centre_lat=clat,
                            centre_lon=clon,
                        )
                    finally:
                        tmp_path.unlink(missing_ok=True)
                    res["imagery_data_uri"] = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
                    res["research_prototype_warning"] = DASHBOARD_RESEARCH_WARNING
                    return self._send_json(HTTPStatus.OK, res)
                except InputValidationError as exc:
                    return self._send_json(HTTPStatus.BAD_REQUEST, {"input_validation_status": "REJECTED", "error": str(exc)})
                except Exception as exc:
                    return self._send_json(HTTPStatus.BAD_REQUEST, {"input_validation_status": "REJECTED", "error": f"Upload parsing failed: {exc}"})

            return self._send_json(HTTPStatus.NOT_FOUND, {"error": f"Endpoint not found: {path}"})

    return CycloneHandler


def create_server(host: str = "127.0.0.1", port: int = 8501) -> tuple[ThreadingHTTPServer, CycloneAIAppContext]:
    ctx = CycloneAIAppContext()
    server = ThreadingHTTPServer((host, port), make_request_handler(ctx))
    return server, ctx


def main() -> None:
    parser = argparse.ArgumentParser(description="Run CycloneAI Phase 4B Research Dashboard Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8501)
    args = parser.parse_args()
    server, _ = create_server(host=args.host, port=args.port)
    logger.info("CycloneSense Research Dashboard serving on http://%s:%d", args.host, args.port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Shutting down dashboard server...")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
