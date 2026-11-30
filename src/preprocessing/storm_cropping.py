"""Storm-centred cropping readiness, extraction, and safeguarded IMD Best Track matching."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import h5py
import numpy as np
import pandas as pd

from src.data.mosdac_reader import read_2d_channel_slice
from src.preprocessing.geolocation import MercatorGrid

logger = logging.getLogger(__name__)


def _safe_optional_float(val: Any) -> float | None:
    """Convert an optional scalar to a finite float, returning None for missing, non-numeric, NaN, or Inf."""
    if val is None or isinstance(val, bool) or pd.isna(val):
        return None
    try:
        num = float(val)
    except (TypeError, ValueError):
        return None
    return num if np.isfinite(num) else None


def _is_valid_lat_lon(lat: Any, lon: Any) -> bool:
    """Validate finite geographic latitude in [-90, 90] and longitude in [-180, 360]."""
    lat_f = _safe_optional_float(lat)
    lon_f = _safe_optional_float(lon)
    if lat_f is None or lon_f is None:
        return False
    return (-90.0 <= lat_f <= 90.0) and (-180.0 <= lon_f <= 360.0)


def find_nearest_imd_observation(
    best_track_csv: str | Path,
    cyclone_id: str,
    target_timestamp_utc: str | None,
    tolerance_minutes: int = 30,
) -> dict[str, Any]:
    """Find the nearest unambiguous IMD Best Track observation with strict data-quality safeguards."""
    base_result: dict[str, Any] = {
        "cyclone_id": cyclone_id,
        "name": None,
        "imd_timestamp_utc": None,
        "target_timestamp_utc": None,
        "time_difference_minutes": None,
        "tolerance_minutes": tolerance_minutes,
        "within_tolerance": False,
        "latitude": None,
        "longitude": None,
        "imd_grade": None,
        "wind_kmh": None,
        "pressure_hpa": None,
        "candidate_matches": [],
    }

    if target_timestamp_utc is None or str(target_timestamp_utc).strip() == "":
        return {
            **base_result,
            "match_status": "MISSING_TIMESTAMP",
            "detail": "Target satellite timestamp is missing or empty.",
        }

    target_dt = pd.to_datetime(target_timestamp_utc, utc=True, errors="coerce")
    if pd.isna(target_dt):
        return {
            **base_result,
            "match_status": "MISSING_TIMESTAMP",
            "detail": f"Could not parse target timestamp: {target_timestamp_utc!r}",
        }
    base_result["target_timestamp_utc"] = target_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

    bt = pd.read_csv(best_track_csv)
    subset = bt[bt["cyclone_id"] == cyclone_id].copy()
    if subset.empty:
        return {
            **base_result,
            "match_status": "NO_CYCLONE_RECORD",
            "detail": f"Cyclone {cyclone_id} not found in {best_track_csv}.",
        }

    subset["timestamp_utc_dt"] = pd.to_datetime(subset["timestamp_utc"], utc=True, errors="coerce")
    valid_ts_subset = subset.dropna(subset=["timestamp_utc_dt"]).copy()
    if valid_ts_subset.empty:
        return {
            **base_result,
            "match_status": "MISSING_TIMESTAMP",
            "detail": f"All IMD records for cyclone {cyclone_id} have missing or invalid timestamps.",
        }

    valid_ts_subset["abs_diff_mins"] = (
        (valid_ts_subset["timestamp_utc_dt"] - target_dt).abs().dt.total_seconds() / 60.0
    )
    min_diff = float(valid_ts_subset["abs_diff_mins"].min())

    if min_diff > float(tolerance_minutes):
        nearest_out = valid_ts_subset.sort_values("abs_diff_mins").iloc[0]
        return {
            **base_result,
            "match_status": "OUTSIDE_TOLERANCE",
            "name": str(nearest_out["name"]) if pd.notna(nearest_out["name"]) else "UNKNOWN",
            "imd_timestamp_utc": nearest_out["timestamp_utc_dt"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "time_difference_minutes": round(min_diff, 3),
            "detail": (
                f"Nearest IMD observation for {cyclone_id} is {min_diff:.2f} min away, "
                f"exceeding ±{tolerance_minutes} min tolerance."
            ),
        }

    # Check all candidates tied for nearest (within 1e-6 min) or duplicate identical timestamps
    tied = valid_ts_subset[(valid_ts_subset["abs_diff_mins"] - min_diff).abs() <= 1e-6].copy()
    if len(tied) > 1:
        # Collapse duplicates only when all available observation fields agree; normalize
        # missing values to None so two missing values in the same field do not conflict.
        sig_fields = [
            c
            for c in (
                "timestamp_utc_dt",
                "name",
                "latitude",
                "longitude",
                "imd_grade",
                "wind_kmh",
                "pressure_hpa",
            )
            if c in tied.columns
        ]

        def _norm_sig_val(col: str, val: Any) -> Any:
            if pd.isna(val):
                return None
            if col == "timestamp_utc_dt":
                return val.strftime("%Y-%m-%d %H:%M:%S UTC")
            if col in {"latitude", "longitude", "wind_kmh", "pressure_hpa"}:
                num = _safe_optional_float(val)
                if num is not None:
                    return num
                text = str(val).strip()
                return text if text != "" else None
            text = str(val).strip()
            return text if text != "" else None

        signatures = {
            tuple(_norm_sig_val(col, row[col]) for col in sig_fields)
            for _, row in tied.iterrows()
        }
        if len(signatures) > 1:
            candidates = [
                {
                    "imd_timestamp_utc": r["timestamp_utc_dt"].strftime("%Y-%m-%d %H:%M:%S UTC"),
                    "time_difference_minutes": round(float(r["abs_diff_mins"]), 3),
                    "name": str(r["name"]) if "name" in r and pd.notna(r["name"]) else None,
                    "latitude": _safe_optional_float(r.get("latitude")),
                    "longitude": _safe_optional_float(r.get("longitude")),
                    "imd_grade": str(r["imd_grade"]) if pd.notna(r.get("imd_grade")) else None,
                    "wind_kmh": _safe_optional_float(r.get("wind_kmh")),
                    "pressure_hpa": _safe_optional_float(r.get("pressure_hpa")),
                }
                for _, r in tied.iterrows()
            ]
            return {
                **base_result,
                "match_status": "AMBIGUOUS",
                "time_difference_minutes": round(min_diff, 3),
                "candidate_matches": candidates,
                "detail": (
                    f"Ambiguous IMD match for {cyclone_id} near {base_result['target_timestamp_utc']}: "
                    f"{len(signatures)} distinct candidate records tied at {min_diff:.2f} min."
                ),
            }
        logger.warning(
            "Found %d identical duplicate IMD rows for %s at %s; deduplicating.",
            len(tied),
            cyclone_id,
            tied.iloc[0]["timestamp_utc_dt"],
        )

    nearest = tied.iloc[0]
    if not _is_valid_lat_lon(nearest.get("latitude"), nearest.get("longitude")):
        return {
            **base_result,
            "match_status": "INVALID_COORDINATES",
            "name": str(nearest["name"]) if pd.notna(nearest["name"]) else "UNKNOWN",
            "imd_timestamp_utc": nearest["timestamp_utc_dt"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "time_difference_minutes": round(min_diff, 3),
            "detail": (
                f"Invalid IMD coordinates (lat={nearest.get('latitude')}, "
                f"lon={nearest.get('longitude')}) for {cyclone_id}."
            ),
        }

    return {
        "match_status": "MATCHED",
        "cyclone_id": str(nearest["cyclone_id"]),
        "name": str(nearest["name"]) if pd.notna(nearest["name"]) else "UNKNOWN",
        "imd_timestamp_utc": nearest["timestamp_utc_dt"].strftime("%Y-%m-%d %H:%M:%S UTC"),
        "target_timestamp_utc": base_result["target_timestamp_utc"],
        "time_difference_minutes": round(min_diff, 3),
        "tolerance_minutes": tolerance_minutes,
        "within_tolerance": True,
        "latitude": float(nearest["latitude"]),
        "longitude": float(nearest["longitude"]),
        "imd_grade": str(nearest["imd_grade"]),
        "wind_kmh": _safe_optional_float(nearest.get("wind_kmh")),
        "pressure_hpa": _safe_optional_float(nearest.get("pressure_hpa")),
        "candidate_matches": [],
        "detail": (
            f"Matched {cyclone_id} at {nearest['timestamp_utc_dt'].strftime('%Y-%m-%d %H:%M:%S UTC')} "
            f"(diff={min_diff:.2f} min <= ±{tolerance_minutes} min)."
        ),
    }


def evaluate_storm_crop_readiness(
    h5_file: h5py.File,
    grid: MercatorGrid | None,
    imd_match: dict[str, Any],
    channel_names: list[str],
    window_deg: float = 20.0,
) -> dict[str, Any]:
    """Assess whether a storm-centred (window_deg x window_deg) crop is feasible without exporting samples."""
    if grid is None:
        return {
            "crop_feasible": False,
            "reason": "No verified geolocation grid available.",
        }
    if imd_match.get("match_status") != "MATCHED" or not imd_match.get("within_tolerance", False):
        return {
            "crop_feasible": False,
            "reason": imd_match.get("detail")
            or (
                f"IMD match status={imd_match.get('match_status')}, "
                f"time difference={imd_match.get('time_difference_minutes')} min."
            ),
        }

    half_deg = window_deg / 2.0
    c_lat = float(imd_match["latitude"])
    c_lon = float(imd_match["longitude"])
    lat_min, lat_max = c_lat - half_deg, c_lat + half_deg
    lon_min, lon_max = c_lon - half_deg, c_lon + half_deg

    covered = grid.contains_bbox(lat_min, lat_max, lon_min, lon_max)
    if not covered:
        return {
            "crop_feasible": False,
            "storm_center": {"lat": c_lat, "lon": c_lon},
            "requested_bbox_deg": {
                "lat_min": lat_min,
                "lat_max": lat_max,
                "lon_min": lon_min,
                "lon_max": lon_max,
            },
            "grid_bounds_deg": {
                "lat_min": grid.lat_min,
                "lat_max": grid.lat_max,
                "lon_min": grid.lon_min,
                "lon_max": grid.lon_max,
            },
            "reason": "Requested 20°x20° bounding box extends outside satellite grid coverage.",
        }

    y_slice, x_slice = grid.bbox_to_slices(lat_min, lat_max, lon_min, lon_max)
    crop_lats = grid.lat_1d_deg[y_slice]
    crop_lons = grid.lon_1d_deg[x_slice]

    center_y = int(np.argmin(np.abs(grid.lat_1d_deg - c_lat)))
    center_x = int(np.argmin(np.abs(grid.lon_1d_deg - c_lon)))

    channel_checks: dict[str, Any] = {}
    for ch in channel_names:
        sub_arr, fill_val = read_2d_channel_slice(h5_file, ch, y_slice=y_slice, x_slice=x_slice)
        invalid = (
            np.isnan(sub_arr)
            if np.issubdtype(sub_arr.dtype, np.floating)
            else np.zeros_like(sub_arr, dtype=bool)
        )
        if fill_val is not None:
            invalid = invalid | (sub_arr == fill_val)
        valid_vals = sub_arr[~invalid]
        total_px = int(sub_arr.size)
        valid_px = int(valid_vals.size)
        channel_checks[ch] = {
            "crop_shape": list(sub_arr.shape),
            "valid_pixels": valid_px,
            "total_pixels": total_px,
            "valid_pct": round((valid_px / total_px) * 100.0, 4) if total_px > 0 else 0.0,
            "min_valid": round(float(np.min(valid_vals)), 3) if valid_px > 0 else None,
            "max_valid": round(float(np.max(valid_vals)), 3) if valid_px > 0 else None,
        }

    return {
        "crop_feasible": True,
        "window_deg": window_deg,
        "storm_center_imd": {"lat": c_lat, "lon": c_lon},
        "nearest_pixel_center": {
            "row": center_y,
            "col": center_x,
            "pixel_lat": round(float(grid.lat_1d_deg[center_y]), 5),
            "pixel_lon": round(float(grid.lon_1d_deg[center_x]), 5),
        },
        "requested_bbox_deg": {
            "lat_min": lat_min,
            "lat_max": lat_max,
            "lon_min": lon_min,
            "lon_max": lon_max,
        },
        "actual_crop_bbox_deg": {
            "lat_min": round(float(crop_lats.min()), 5),
            "lat_max": round(float(crop_lats.max()), 5),
            "lon_min": round(float(crop_lons.min()), 5),
            "lon_max": round(float(crop_lons.max()), 5),
        },
        "pixel_slices": {
            "y_start": y_slice.start,
            "y_stop": y_slice.stop,
            "x_start": x_slice.start,
            "x_stop": x_slice.stop,
            "height_px": int(y_slice.stop - y_slice.start),
            "width_px": int(x_slice.stop - x_slice.start),
        },
        "channel_crop_checks": channel_checks,
    }


def extract_storm_crop_arrays(
    h5_file: h5py.File,
    grid: MercatorGrid,
    imd_match: dict[str, Any],
    channel_names: list[str],
    window_deg: float = 20.0,
) -> dict[str, Any]:
    """Extract native-resolution storm-centred channel arrays and coordinate vectors."""
    readiness = evaluate_storm_crop_readiness(
        h5_file=h5_file,
        grid=grid,
        imd_match=imd_match,
        channel_names=channel_names,
        window_deg=window_deg,
    )
    if not readiness.get("crop_feasible"):
        raise ValueError(f"Cannot extract crop: {readiness.get('reason')}")

    ps = readiness["pixel_slices"]
    y_slice = slice(ps["y_start"], ps["y_stop"])
    x_slice = slice(ps["x_start"], ps["x_stop"])

    arrays: dict[str, np.ndarray] = {}
    valid_masks: list[np.ndarray] = []

    for ch in channel_names:
        raw_arr, fill_val = read_2d_channel_slice(h5_file, ch, y_slice=y_slice, x_slice=x_slice)
        arr_f32 = raw_arr.astype(np.float32, copy=True)
        invalid = np.isnan(arr_f32)
        if fill_val is not None:
            invalid = invalid | (arr_f32 == np.float32(fill_val))
        if np.any(invalid):
            arr_f32[invalid] = np.nan
        arrays[ch] = arr_f32
        valid_masks.append(~invalid)

    combined_valid_mask = (
        np.logical_and.reduce(valid_masks)
        if valid_masks
        else np.ones((ps["height_px"], ps["width_px"]), dtype=bool)
    )
    arrays["lat_1d"] = grid.lat_1d_deg[y_slice].astype(np.float64)
    arrays["lon_1d"] = grid.lon_1d_deg[x_slice].astype(np.float64)
    arrays["valid_mask"] = combined_valid_mask

    return {
        "readiness": readiness,
        "arrays": arrays,
    }
