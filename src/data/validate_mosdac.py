"""Phase 6-7 CLI: Validate MOSDAC HDF5 data quality, manifest cyclone match, scan timing, and crop readiness."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import pandas as pd

from src.data.inspect_mosdac import inspect_mosdac_file
from src.data.mosdac_reader import open_mosdac_hdf5
from src.preprocessing.geolocation import inspect_and_build_geolocation
from src.preprocessing.storm_cropping import (
    evaluate_storm_crop_readiness,
    find_nearest_imd_observation,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("validate_mosdac")

DEFAULT_HDF5 = Path("data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5")
DEFAULT_BEST_TRACK = Path("data/processed/best_track.csv")
DEFAULT_PILOT_MANIFEST = Path("data/interim/mosdac_pilot_manifest.csv")
DEFAULT_VAL_JSON = Path("reports/mosdac/validation_summary.json")
DEFAULT_INVENTORY_CSV = Path("reports/mosdac/mosdac_file_inventory.csv")

INVENTORY_COLUMNS = [
    "Filename",
    "Satellite",
    "Observation_date",
    "Observation_time_UTC",
    "Scan_start_UTC",
    "Scan_end_UTC",
    "Scan_duration_minutes",
    "Product_identifier",
    "File_size_bytes",
    "Available_channels",
    "Geolocation_availability",
    "Matched_cyclone_id",
    "Matched_imd_timestamp_UTC",
    "Time_offset_minutes",
    "Validation_status",
    "Notes",
]


def _make_check(
    name: str, status: str, detail: str, metrics: dict[str, Any] | None = None
) -> dict[str, Any]:
    return {"check": name, "status": status, "detail": detail, "metrics": metrics or {}}


def _parse_scan_datetime(raw_value: str | None) -> dt.datetime | None:
    """Parse MOSDAC scan start/end timestamps (e.g., '06-JUN-2023T00:00:07') into UTC datetime."""
    if not raw_value:
        return None
    text = str(raw_value).strip()
    for fmt in ("%d-%b-%YT%H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(text, fmt).replace(tzinfo=dt.timezone.utc)
        except ValueError:
            continue
    return None


def extract_scan_timing(verified_metadata: dict[str, Any]) -> dict[str, Any]:
    """Document nominal observation timestamp separately from physical scan start/end and duration."""
    obs_date = verified_metadata.get("observation_date_utc")
    obs_time = verified_metadata.get("observation_time_utc")
    nominal_utc = f"{obs_date} {obs_time} UTC" if obs_date and obs_time else None

    raw_start = verified_metadata.get("acquisition_start_time")
    raw_end = verified_metadata.get("acquisition_end_time")
    start_dt = _parse_scan_datetime(raw_start)
    end_dt = _parse_scan_datetime(raw_end)

    duration_sec: float | None = None
    duration_min: float | None = None
    if start_dt is not None and end_dt is not None:
        duration_sec = round((end_dt - start_dt).total_seconds(), 2)
        duration_min = round(duration_sec / 60.0, 2)

    return {
        "nominal_observation_utc": nominal_utc,
        "scan_start_raw": raw_start,
        "scan_end_raw": raw_end,
        "scan_start_utc": start_dt.strftime("%Y-%m-%d %H:%M:%S UTC") if start_dt else None,
        "scan_end_utc": end_dt.strftime("%Y-%m-%d %H:%M:%S UTC") if end_dt else None,
        "scan_duration_seconds": duration_sec,
        "scan_duration_minutes": duration_min,
        "nominal_matching_rule": "±30 minutes against nominal observation timestamp",
        "spatial_temporal_note": (
            f"Physical sector scan spans {duration_min} minutes "
            f"({start_dt.strftime('%H:%M:%S')} to {end_dt.strftime('%H:%M:%S')} UTC). "
            "Nominal timestamp matching (±30 min) is preserved; pixel-level scan time offset "
            "by latitude should be accounted for in future spatial-temporal analysis."
            if duration_min is not None and start_dt is not None and end_dt is not None
            else "Scan start/end times unavailable or unparseable; cannot compute physical scan duration."
        ),
    }


def load_unique_manifest_targets(manifest_csv: Path) -> pd.DataFrame:
    """Load unique target (cyclone_id, imd_timestamp) observations from the MOSDAC pilot manifest."""
    if not manifest_csv.exists():
        raise FileNotFoundError(f"MOSDAC pilot manifest not found: {manifest_csv}")
    df = pd.read_csv(manifest_csv)
    required_cols = {"cyclone_id", "imd_timestamp", "latitude", "longitude"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"Pilot manifest missing required columns: {sorted(missing)}")

    dedup_cols = ["cyclone_id", "imd_timestamp"]
    targets = df.drop_duplicates(subset=dedup_cols).copy()
    targets["imd_timestamp_dt"] = pd.to_datetime(targets["imd_timestamp"], utc=True)
    if "time_offset_minutes" not in targets.columns:
        targets["time_offset_minutes"] = 30.0
    targets["time_offset_minutes"] = pd.to_numeric(
        targets["time_offset_minutes"], errors="coerce"
    ).fillna(30.0)
    return targets.reset_index(drop=True)


def identify_cyclone_from_manifest(
    satellite_timestamp_utc: str,
    manifest_csv: Path = DEFAULT_PILOT_MANIFEST,
    tolerance_minutes_override: int | None = None,
) -> dict[str, Any]:
    """Identify the matching cyclone from the pilot manifest using nominal UTC time and ±tolerance."""
    targets = load_unique_manifest_targets(manifest_csv)
    sat_dt = pd.to_datetime(satellite_timestamp_utc, utc=True)

    targets["time_diff_minutes"] = (
        (targets["imd_timestamp_dt"] - sat_dt).abs().dt.total_seconds() / 60.0
    )
    if tolerance_minutes_override is not None:
        targets["effective_tolerance_minutes"] = float(tolerance_minutes_override)
    else:
        targets["effective_tolerance_minutes"] = targets["time_offset_minutes"]

    within = targets[targets["time_diff_minutes"] <= targets["effective_tolerance_minutes"]].copy()
    within = within.sort_values("time_diff_minutes").reset_index(drop=True)

    def _row_to_dict(row: pd.Series) -> dict[str, Any]:
        return {
            "cyclone_id": str(row["cyclone_id"]),
            "name": str(row["name"]) if "name" in row and pd.notna(row["name"]) else "UNKNOWN",
            "imd_timestamp_utc": row["imd_timestamp_dt"].strftime("%Y-%m-%d %H:%M:%S UTC"),
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
            "stage": str(row["stage"]) if "stage" in row and pd.notna(row["stage"]) else None,
            "time_difference_minutes": round(float(row["time_diff_minutes"]), 3),
            "tolerance_minutes": float(row["effective_tolerance_minutes"]),
            "expected_filename_pattern": (
                str(row["expected_filename_pattern"])
                if "expected_filename_pattern" in row and pd.notna(row["expected_filename_pattern"])
                else None
            ),
        }

    if len(within) == 0:
        nearest_row = targets.sort_values("time_diff_minutes").iloc[0] if not targets.empty else None
        return {
            "match_status": "UNMATCHED",
            "matched_target": None,
            "candidate_matches": [],
            "nearest_manifest_target": _row_to_dict(nearest_row) if nearest_row is not None else None,
            "detail": (
                f"No pilot manifest observation within tolerance of {sat_dt.strftime('%Y-%m-%d %H:%M:%S UTC')}."
            ),
        }

    if len(within) > 1:
        candidates = [_row_to_dict(r) for _, r in within.iterrows()]
        return {
            "match_status": "AMBIGUOUS",
            "matched_target": None,
            "candidate_matches": candidates,
            "nearest_manifest_target": candidates[0],
            "detail": (
                f"Ambiguous match: {len(candidates)} manifest observations fall within tolerance "
                f"for satellite time {sat_dt.strftime('%Y-%m-%d %H:%M:%S UTC')}."
            ),
        }

    matched = _row_to_dict(within.iloc[0])
    return {
        "match_status": "MATCHED",
        "matched_target": matched,
        "candidate_matches": [matched],
        "nearest_manifest_target": matched,
        "detail": (
            f"Matched to {matched['cyclone_id']} ({matched['name']}) at {matched['imd_timestamp_utc']} "
            f"(offset {matched['time_difference_minutes']} min <= ±{matched['tolerance_minutes']} min)."
        ),
    }


def validate_mosdac_file(
    filepath: Path,
    best_track_csv: Path = DEFAULT_BEST_TRACK,
    manifest_csv: Path = DEFAULT_PILOT_MANIFEST,
    cyclone_id: str | None = None,
    tolerance_minutes: int | None = None,
) -> dict[str, Any]:
    """Run comprehensive quality checks, manifest cyclone matching, scan timing, and crop readiness."""
    checks: list[dict[str, Any]] = []
    effective_tol = tolerance_minutes if tolerance_minutes is not None else 30

    # 1. File integrity & readability
    if not filepath.exists():
        checks.append(_make_check("file_exists", "FAIL", f"Missing file: {filepath}"))
        return {
            "overall_status": "FAIL",
            "file_info": {"filename": filepath.name, "path": str(filepath.as_posix()), "size_bytes": 0},
            "verified_metadata": {},
            "inferred_metadata": {},
            "scan_timing": {},
            "manifest_match": {"match_status": "UNMATCHED", "matched_target": None, "candidate_matches": []},
            "imd_match": None,
            "crop_readiness": {"crop_feasible": False, "reason": "Missing file"},
            "checks": checks,
        }

    try:
        inspection = inspect_mosdac_file(filepath)
    except Exception as exc:
        checks.append(_make_check("hdf5_readability", "FAIL", f"Failed to open/read HDF5: {exc}"))
        return {
            "overall_status": "FAIL",
            "file_info": {
                "filename": filepath.name,
                "path": str(filepath.as_posix()),
                "size_bytes": filepath.stat().st_size,
            },
            "verified_metadata": {},
            "inferred_metadata": {},
            "scan_timing": {},
            "manifest_match": {"match_status": "UNMATCHED", "matched_target": None, "candidate_matches": []},
            "imd_match": None,
            "crop_readiness": {"crop_feasible": False, "reason": f"Unreadable HDF5: {exc}"},
            "checks": checks,
        }

    checks.append(
        _make_check(
            "hdf5_readability",
            "PASS",
            "File opened cleanly in read-only mode via h5py.",
            {"size_bytes": inspection["file_info"]["size_bytes"]},
        )
    )

    # 2. Dataset completeness & channel availability
    channels = inspection["spectral_channels"]["channels"]
    ch_names = [c["dataset_name"] for c in channels]
    band_presence = inspection["spectral_channels"]["standard_band_presence"]

    required_pilot_ok = band_presence.get("TIR1") and band_presence.get("TIR2") and band_presence.get("WV")
    missing_full_imager = [b for b in ("VIS", "MIR", "SWIR") if not band_presence.get(b)]

    if not required_pilot_ok:
        checks.append(
            _make_check(
                "pilot_channel_availability",
                "FAIL",
                f"Missing required TIR1/TIR2/WV channels. Found: {ch_names}",
            )
        )
    elif missing_full_imager:
        checks.append(
            _make_check(
                "channel_availability",
                "WARNING",
                (
                    f"Required pilot thermal/water-vapour channels present ({ch_names}), "
                    f"but optical/mid-IR Imager channels {missing_full_imager} are absent in this "
                    "band-subset file."
                ),
                {"present_channels": ch_names, "absent_channels": missing_full_imager},
            )
        )
    else:
        checks.append(
            _make_check("channel_availability", "PASS", f"All standard channels present: {ch_names}")
        )

    # 3. Array dimensions consistency
    shapes = {tuple(c["shape"]) for c in channels}
    if len(shapes) == 1 and len(channels) > 0:
        checks.append(
            _make_check(
                "array_dimensions",
                "PASS",
                f"All spectral channels share uniform 3D grid shape {list(next(iter(shapes)))}.",
            )
        )
    else:
        checks.append(
            _make_check("array_dimensions", "FAIL", f"Inconsistent or empty channel shapes: {shapes}")
        )

    # 4. Missing / invalid / NaN values across channels
    ds_by_name = {d["name"]: d for d in inspection["structure"]["datasets"]}
    max_missing_pct = 0.0
    total_nan = 0
    total_inf = 0
    ch_quality_metrics: dict[str, Any] = {}
    for ch in ch_names:
        st = ds_by_name[ch]["numerical_stats"]
        max_missing_pct = max(max_missing_pct, float(st["missing_pct"]))
        total_nan += int(st["nan_count"])
        total_inf += int(st["inf_count"])
        ch_quality_metrics[ch] = {
            "missing_pct": st["missing_pct"],
            "fill_count": st["fill_count"],
            "nan_count": st["nan_count"],
            "min": st["min"],
            "max": st["max"],
        }

    if total_nan > 0 or total_inf > 0:
        checks.append(
            _make_check(
                "missing_and_invalid_values",
                "WARNING",
                f"Detected NaN={total_nan}, Inf={total_inf}, max missing={max_missing_pct:.3f}%.",
                ch_quality_metrics,
            )
        )
    elif max_missing_pct > 5.0:
        checks.append(
            _make_check(
                "missing_and_invalid_values",
                "WARNING",
                f"Fill values exceed 5% ({max_missing_pct:.3f}%).",
                ch_quality_metrics,
            )
        )
    elif max_missing_pct > 0.0:
        checks.append(
            _make_check(
                "missing_and_invalid_values",
                "WARNING",
                (
                    f"Minor fill-value masking detected (max {max_missing_pct:.4f}% "
                    "across channels, 0 NaNs, 0 Infs)."
                ),
                ch_quality_metrics,
            )
        )
    else:
        checks.append(
            _make_check(
                "missing_and_invalid_values",
                "PASS",
                "Zero fill values, zero NaNs, zero Infs across all channels.",
                ch_quality_metrics,
            )
        )

    # 5. Geolocation availability & accuracy
    geo_info = inspection["geolocation"]
    if not geo_info.get("has_explicit_latlon") and geo_info.get("derivable_from_projection"):
        max_err = geo_info.get("max_corner_discrepancy_deg", 999.0)
        if max_err < 0.01:
            checks.append(
                _make_check(
                    "geolocation_availability",
                    "WARNING",
                    (
                        "Explicit 2D latitude/longitude arrays are absent, but CF-1.6 Mercator "
                        "projection metadata (X, Y, Projection_Information) is complete and "
                        f"matches declared sector corners within {max_err} deg."
                    ),
                    {
                        "has_explicit_latlon": False,
                        "derivable_from_projection": True,
                        "max_corner_discrepancy_deg": max_err,
                    },
                )
            )
        else:
            checks.append(
                _make_check(
                    "geolocation_availability",
                    "FAIL",
                    f"Mercator projection corner discrepancy too large: {max_err} deg.",
                )
            )
    elif geo_info.get("has_explicit_latlon"):
        checks.append(
            _make_check("geolocation_availability", "PASS", "Explicit lat/lon arrays present.")
        )
    else:
        checks.append(
            _make_check("geolocation_availability", "FAIL", "No geolocation or valid projection.")
        )

    # 6. Timestamp consistency & scan duration accounting
    vm = inspection["verified_metadata"]
    fn_tok = inspection["inferred_metadata"]["filename_tokens"]
    obs_date = vm.get("observation_date_utc")
    obs_time = vm.get("observation_time_utc")
    root_utc = f"{obs_date} {obs_time} UTC" if obs_date and obs_time else None
    cf_times = vm.get("cf_time_dataset", {}).get("parsed_utc", [])
    fn_date_match = fn_tok.get("date") == vm.get("acquisition_date_raw")
    fn_time_match = fn_tok.get("time") == vm.get("acquisition_time_gmt_raw")
    cf_match = root_utc is not None and len(cf_times) == 1 and cf_times[0] == root_utc

    if fn_date_match and fn_time_match and cf_match:
        checks.append(
            _make_check(
                "timestamp_consistency",
                "PASS",
                f"Filename, root attributes, and CF time dataset all agree on nominal {root_utc}.",
                {
                    "nominal_utc": root_utc,
                    "cf_time_utc": cf_times[0],
                    "scan_start": vm.get("acquisition_start_time"),
                    "scan_end": vm.get("acquisition_end_time"),
                },
            )
        )
    else:
        checks.append(
            _make_check(
                "timestamp_consistency",
                "FAIL",
                f"Timestamp mismatch: root={root_utc}, cf={cf_times}, filename={fn_tok}",
            )
        )

    scan_timing = extract_scan_timing(vm)
    if scan_timing["scan_duration_minutes"] is None:
        checks.append(
            _make_check(
                "scan_duration_documentation",
                "WARNING",
                scan_timing["spatial_temporal_note"],
                scan_timing,
            )
        )
    else:
        checks.append(
            _make_check(
                "scan_duration_documentation",
                "PASS",
                scan_timing["spatial_temporal_note"],
                {
                    "nominal_observation_utc": scan_timing["nominal_observation_utc"],
                    "scan_start_utc": scan_timing["scan_start_utc"],
                    "scan_end_utc": scan_timing["scan_end_utc"],
                    "scan_duration_minutes": scan_timing["scan_duration_minutes"],
                },
            )
        )

    # 7. Metadata completeness
    required_meta_keys = [
        "satellite_name",
        "sensor_name",
        "processing_level",
        "product_type",
        "observation_date_utc",
        "observation_time_utc",
        "radiometric_calibration_type",
        "ellipsoid",
    ]
    missing_meta = [k for k in required_meta_keys if not vm.get(k)]
    if missing_meta:
        checks.append(
            _make_check(
                "metadata_completeness",
                "WARNING",
                f"Missing verified metadata keys: {missing_meta}",
            )
        )
    else:
        checks.append(
            _make_check(
                "metadata_completeness",
                "PASS",
                "All core satellite, sensor, product, timing, calibration, and ellipsoid metadata present.",
            )
        )

    # 8. Manifest-driven cyclone identification (unless explicit --cyclone-id override supplied)
    target_iso = f"{obs_date} {obs_time}" if obs_date and obs_time else None
    manifest_match: dict[str, Any]
    resolved_cyclone_id: str | None = cyclone_id

    if target_iso is None:
        manifest_match = {
            "match_status": "UNMATCHED",
            "matched_target": None,
            "candidate_matches": [],
            "detail": "Missing observation date/time in HDF5 metadata; cannot match manifest.",
        }
        checks.append(_make_check("manifest_cyclone_match", "FAIL", manifest_match["detail"]))
    elif resolved_cyclone_id is None:
        manifest_match = identify_cyclone_from_manifest(
            satellite_timestamp_utc=target_iso,
            manifest_csv=manifest_csv,
            tolerance_minutes_override=tolerance_minutes,
        )
        m_status = manifest_match["match_status"]
        if m_status == "MATCHED":
            resolved_cyclone_id = manifest_match["matched_target"]["cyclone_id"]
            effective_tol = int(manifest_match["matched_target"]["tolerance_minutes"])
            checks.append(
                _make_check(
                    "manifest_cyclone_match",
                    "PASS",
                    manifest_match["detail"],
                    manifest_match["matched_target"],
                )
            )
        elif m_status == "AMBIGUOUS":
            checks.append(
                _make_check(
                    "manifest_cyclone_match",
                    "FAIL",
                    manifest_match["detail"],
                    {"candidate_matches": manifest_match["candidate_matches"]},
                )
            )
        else:
            checks.append(
                _make_check(
                    "manifest_cyclone_match",
                    "WARNING",
                    manifest_match["detail"],
                    {"nearest_manifest_target": manifest_match.get("nearest_manifest_target")},
                )
            )
    else:
        manifest_match = {
            "match_status": "EXPLICIT_OVERRIDE",
            "matched_target": {"cyclone_id": resolved_cyclone_id},
            "candidate_matches": [],
            "detail": f"Explicit cyclone_id override supplied: {resolved_cyclone_id}.",
        }
        checks.append(
            _make_check("manifest_cyclone_match", "PASS", manifest_match["detail"])
        )

    # 9. Phase 7: Storm-centred crop readiness against IMD Best Track (only when unambiguously identified)
    imd_match: dict[str, Any] | None = None
    crop_readiness: dict[str, Any]
    if resolved_cyclone_id is not None and target_iso is not None:
        imd_match = find_nearest_imd_observation(
            best_track_csv=best_track_csv,
            cyclone_id=resolved_cyclone_id,
            target_timestamp_utc=target_iso,
            tolerance_minutes=effective_tol,
        )
        with open_mosdac_hdf5(filepath) as h5_file:
            geo_built = inspect_and_build_geolocation(h5_file)
            crop_readiness = evaluate_storm_crop_readiness(
                h5_file=h5_file,
                grid=geo_built.get("grid"),
                imd_match=imd_match,
                channel_names=ch_names,
                window_deg=20.0,
            )

        if crop_readiness.get("crop_feasible"):
            checks.append(
                _make_check(
                    "storm_crop_readiness",
                    "PASS",
                    (
                        f"20°x20° crop feasible around {imd_match['name']} ({resolved_cyclone_id}) at "
                        f"({imd_match['latitude']}°N, {imd_match['longitude']}°E), "
                        f"time diff={imd_match['time_difference_minutes']} min."
                    ),
                    crop_readiness["pixel_slices"],
                )
            )
        else:
            checks.append(
                _make_check(
                    "storm_crop_readiness",
                    "FAIL",
                    f"Crop not feasible: {crop_readiness.get('reason')}",
                )
            )
    else:
        reason = (
            "Skipped storm-centred crop check because satellite observation could not be "
            f"unambiguously matched to a cyclone ({manifest_match['match_status']})."
        )
        crop_readiness = {"crop_feasible": False, "reason": reason}
        checks.append(
            _make_check(
                "storm_crop_readiness",
                "FAIL" if manifest_match["match_status"] == "AMBIGUOUS" else "WARNING",
                reason,
            )
        )

    statuses = {c["status"] for c in checks}
    if "FAIL" in statuses:
        overall = "FAIL"
    elif "WARNING" in statuses:
        overall = "WARNING"
    else:
        overall = "PASS"

    return {
        "overall_status": overall,
        "file_info": inspection["file_info"],
        "verified_metadata": vm,
        "inferred_metadata": inspection["inferred_metadata"],
        "scan_timing": scan_timing,
        "manifest_match": manifest_match,
        "checks": checks,
        "imd_match": imd_match,
        "crop_readiness": crop_readiness,
    }


def validation_result_to_inventory_row(val_result: dict[str, Any]) -> dict[str, Any]:
    """Convert a validation result dict into a normalized inventory CSV record."""
    vm = val_result.get("verified_metadata", {})
    fi = val_result.get("file_info", {})
    inferred = val_result.get("inferred_metadata", {})
    scan_timing = val_result.get("scan_timing", {})
    imd_match = val_result.get("imd_match") or {}
    manifest_match = val_result.get("manifest_match", {})

    channels = list(val_result.get("crop_readiness", {}).get("channel_crop_checks", {}).keys())
    if not channels:
        for chk in val_result.get("checks", []):
            if "present_channels" in chk.get("metrics", {}):
                channels = chk["metrics"]["present_channels"]
                break

    flagged = [
        f"{c['check']}({c['status']})"
        for c in val_result.get("checks", [])
        if c["status"] in {"WARNING", "FAIL"}
    ]

    matched_target = manifest_match.get("matched_target") or {}
    matched_cid = imd_match.get("cyclone_id") or matched_target.get("cyclone_id") or manifest_match.get("match_status", "UNMATCHED")
    matched_imd_ts = imd_match.get("imd_timestamp_utc") or matched_target.get("imd_timestamp_utc") or ""
    time_offset = imd_match.get("time_difference_minutes")
    if time_offset is None:
        time_offset = matched_target.get("time_difference_minutes", "")

    geo_check = next(
        (c for c in val_result.get("checks", []) if c["check"] == "geolocation_availability"), None
    )
    if geo_check and geo_check["status"] == "PASS":
        geo_str = "Explicit lat/lon arrays present"
    elif geo_check and geo_check.get("metrics", {}).get("derivable_from_projection"):
        geo_str = "Derivable via CF-1.6 Mercator (X, Y, Projection_Information); no explicit 2D lat/lon"
    else:
        geo_str = "Unavailable / Failed"

    band_tag = inferred.get("band_subset_tag_from_filename") or "full/unknown"
    note_parts = [f"Overall {val_result['overall_status']}"]
    if flagged:
        note_parts.append(f"flags: {', '.join(flagged)}")
    note_parts.append(f"band_tag={band_tag}")
    if scan_timing.get("scan_duration_minutes") is not None:
        note_parts.append(f"scan={scan_timing['scan_duration_minutes']} min")
    if imd_match:
        note_parts.append(
            f"crop_ready={val_result.get('crop_readiness', {}).get('crop_feasible')} "
            f"for {imd_match.get('cyclone_id')} {imd_match.get('name')} "
            f"({imd_match.get('latitude')}N, {imd_match.get('longitude')}E)"
        )
    else:
        note_parts.append(f"manifest_match={manifest_match.get('match_status', 'UNMATCHED')}")

    return {
        "Filename": fi.get("filename", ""),
        "Satellite": vm.get("satellite_name", ""),
        "Observation_date": vm.get("observation_date_utc", ""),
        "Observation_time_UTC": vm.get("observation_time_utc", ""),
        "Scan_start_UTC": scan_timing.get("scan_start_utc") or "",
        "Scan_end_UTC": scan_timing.get("scan_end_utc") or "",
        "Scan_duration_minutes": (
            scan_timing.get("scan_duration_minutes")
            if scan_timing.get("scan_duration_minutes") is not None
            else ""
        ),
        "Product_identifier": inferred.get("mosdac_product_identifier", ""),
        "File_size_bytes": fi.get("size_bytes", 0),
        "Available_channels": ",".join(channels),
        "Geolocation_availability": geo_str,
        "Matched_cyclone_id": matched_cid,
        "Matched_imd_timestamp_UTC": matched_imd_ts,
        "Time_offset_minutes": time_offset,
        "Validation_status": val_result["overall_status"],
        "Notes": "; ".join(note_parts),
    }


def upsert_inventory_rows(rows: list[dict[str, Any]], out_csv: Path) -> pd.DataFrame:
    """Safely upsert inventory rows keyed by 'Filename', preserving all existing entries and columns."""
    out_csv.parent.mkdir(parents=True, exist_ok=True)

    if out_csv.exists() and out_csv.stat().st_size > 0:
        existing_df = pd.read_csv(out_csv, dtype=object)
    else:
        existing_df = pd.DataFrame(columns=INVENTORY_COLUMNS)

    # Preserve canonical column order plus any unexpected extra columns from existing CSV
    ordered_cols = list(INVENTORY_COLUMNS)
    for col in existing_df.columns:
        if col not in ordered_cols:
            ordered_cols.append(col)

    for col in ordered_cols:
        if col not in existing_df.columns:
            existing_df[col] = ""

    existing_df = existing_df[ordered_cols].fillna("")

    # Build ordered index keyed by Filename so updates stay in place and new entries append cleanly
    records_by_key: dict[str, dict[str, Any]] = {}
    for _, ex_row in existing_df.iterrows():
        fname = str(ex_row.get("Filename", "")).strip()
        if fname:
            records_by_key[fname] = {col: ex_row[col] for col in ordered_cols}

    for new_row in rows:
        fname = str(new_row.get("Filename", "")).strip()
        if not fname:
            raise ValueError("Inventory row missing non-empty 'Filename' key.")
        merged = {col: "" for col in ordered_cols}
        if fname in records_by_key:
            merged.update(records_by_key[fname])
        for k, v in new_row.items():
            if k not in ordered_cols:
                ordered_cols.append(k)
            merged[k] = "" if v is None else v
        records_by_key[fname] = merged

    final_rows = []
    for rec in records_by_key.values():
        final_rows.append({col: rec.get(col, "") for col in ordered_cols})

    result_df = pd.DataFrame(final_rows, columns=ordered_cols)
    result_df.to_csv(out_csv, index=False)
    return result_df


def write_inventory_csv(val_result: dict[str, Any], out_csv: Path) -> pd.DataFrame:
    """Upsert a single validation result into the persistent MOSDAC file inventory CSV."""
    row = validation_result_to_inventory_row(val_result)
    return upsert_inventory_rows([row], out_csv)


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate MOSDAC HDF5 file quality and crop readiness.")
    parser.add_argument("--file", type=Path, default=DEFAULT_HDF5)
    parser.add_argument("--best-track", type=Path, default=DEFAULT_BEST_TRACK)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_PILOT_MANIFEST)
    parser.add_argument(
        "--cyclone-id",
        type=str,
        default=None,
        help="Optional explicit cyclone_id override; omitted by default to use manifest matching.",
    )
    parser.add_argument("--tolerance-minutes", type=int, default=None)
    parser.add_argument("--out-json", type=Path, default=DEFAULT_VAL_JSON)
    parser.add_argument("--inventory-csv", type=Path, default=DEFAULT_INVENTORY_CSV)
    args = parser.parse_args()

    result = validate_mosdac_file(
        filepath=args.file,
        best_track_csv=args.best_track,
        manifest_csv=args.manifest,
        cyclone_id=args.cyclone_id,
        tolerance_minutes=args.tolerance_minutes,
    )
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    write_inventory_csv(result, args.inventory_csv)
    logger.info("Validation result (%s) saved to %s", result["overall_status"], args.out_json)
    logger.info("Inventory CSV updated (upsert) at %s", args.inventory_csv)

    for c in result["checks"]:
        print(f"[{c['status']}] {c['check']}: {c['detail']}")


if __name__ == "__main__":
    main()
