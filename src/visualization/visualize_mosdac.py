"""Calibrated scientific PNG visualizations on native WGS84 Mercator projected coordinates."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np

from src.data.mosdac_metadata import (
    collect_structure,
    extract_verified_metadata,
    identify_spectral_channels,
)
from src.data.mosdac_reader import open_mosdac_hdf5, read_2d_channel_slice
from src.data.validate_mosdac import DEFAULT_PILOT_MANIFEST, identify_cyclone_from_manifest
from src.preprocessing.geolocation import MercatorGrid, inspect_and_build_geolocation
from src.preprocessing.storm_cropping import find_nearest_imd_observation

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("visualize_mosdac")

DEFAULT_HDF5 = Path("data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5")
DEFAULT_BEST_TRACK = Path("data/processed/best_track.csv")
DEFAULT_OUT_DIR = Path("reports/mosdac/visualizations")
DEFAULT_PILOT_VIZ_DIR = Path("reports/mosdac/pilot_visualizations")
KM_SCALE = 1e-3  # Display projected X/Y in km for readability


def _mask_channel_array(arr: np.ndarray, fill_val: float | int | None) -> np.ma.MaskedArray:
    """Mask fill values and NaNs without altering valid observations."""
    mask = np.isnan(arr) if np.issubdtype(arr.dtype, np.floating) else np.zeros_like(arr, dtype=bool)
    if fill_val is not None:
        mask = mask | (arr == fill_val)
    return np.ma.masked_array(arr, mask=mask)


def _channel_cmap_and_clim(ch_name: str, masked: np.ma.MaskedArray) -> tuple[str, float, float]:
    """Use meteorologically standard inverted IR colormap (colder cloud tops brighter) and robust bounds."""
    valid = masked.compressed()
    if valid.size == 0:
        return ("cividis_r", 200.0, 265.0) if "WV" in ch_name.upper() else ("inferno_r", 195.0, 305.0)
    p1, p99 = float(np.percentile(valid, 1)), float(np.percentile(valid, 99.5))
    if "WV" in ch_name.upper():
        return "cividis_r", min(p1, 200.0), max(p99, 265.0)
    return "inferno_r", min(p1, 195.0), max(p99, 305.0)


def _apply_projected_axes(
    ax: plt.Axes,
    grid: MercatorGrid,
    lon_ticks_deg: list[float],
    lat_ticks_deg: list[float],
    show_secondary_deg: bool = True,
) -> None:
    """Configure equal-aspect WGS84 Mercator km axes with exact non-linear geographic reference ticks."""
    ax.set_aspect("equal", adjustable="box")
    ax.set_xlabel(f"WGS84 Mercator X (km, λ₀={grid.lon_origin_deg:.0f}°E)")
    ax.set_ylabel("WGS84 Mercator Y (km)")

    # Geographic gridlines & secondary axes placed at exact projected positions
    x_tick_m, _ = grid.latlon_to_xy(np.zeros(len(lon_ticks_deg)), np.asarray(lon_ticks_deg))
    _, y_tick_m = grid.latlon_to_xy(np.asarray(lat_ticks_deg), np.full(len(lat_ticks_deg), grid.lon_origin_deg))
    x_tick_km = x_tick_m * KM_SCALE
    y_tick_km = y_tick_m * KM_SCALE

    for xk in x_tick_km:
        ax.axvline(float(xk), color="white", alpha=0.22, linestyle=":", linewidth=0.6)
    for yk in y_tick_km:
        ax.axhline(float(yk), color="white", alpha=0.22, linestyle=":", linewidth=0.6)

    if show_secondary_deg:
        sec_x = ax.secondary_xaxis("top")
        sec_x.xaxis.set_major_locator(mticker.FixedLocator(x_tick_km))
        sec_x.xaxis.set_major_formatter(mticker.FixedFormatter([f"{v:.0f}°E" for v in lon_ticks_deg]))
        sec_x.set_xlabel("Longitude (°E)", fontsize=8.5)
        sec_x.tick_params(labelsize=8)

        sec_y = ax.secondary_yaxis("right")
        sec_y.yaxis.set_major_locator(mticker.FixedLocator(y_tick_km))
        sec_y.yaxis.set_major_formatter(
            mticker.FixedFormatter(
                [f"{abs(v):.0f}°{'N' if v > 0 else ('S' if v < 0 else '')}" for v in lat_ticks_deg]
            )
        )
        sec_y.set_ylabel("Latitude (Mercator-projected)", fontsize=8.5)
        sec_y.tick_params(labelsize=8)


def _crop_box_xy_km(
    grid: MercatorGrid, lat_min: float, lat_max: float, lon_min: float, lon_max: float
) -> tuple[float, float, float, float]:
    """Project geographic bounding box corners into Mercator km (x0, y0, width, height)."""
    x_min_m, y_min_m = grid.latlon_to_xy(lat_min, lon_min)
    x_max_m, y_max_m = grid.latlon_to_xy(lat_max, lon_max)
    x0 = float(x_min_m) * KM_SCALE
    y0 = float(y_min_m) * KM_SCALE
    w = (float(x_max_m) - float(x_min_m)) * KM_SCALE
    h = (float(y_max_m) - float(y_min_m)) * KM_SCALE
    return x0, y0, w, h


def generate_visualizations(
    filepath: Path,
    best_track_csv: Path,
    out_dir: Path,
    cyclone_id: str | None = None,
    manifest_csv: Path = DEFAULT_PILOT_MANIFEST,
    include_distribution: bool = True,
    thermal_wv_only: bool = False,
    explicit_qc_meta: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Create Mercator-projected full-sector channel PNGs and combined 3-channel 20x20 crop PNG."""
    out_dir.mkdir(parents=True, exist_ok=True)
    generated: list[dict[str, Any]] = []

    with open_mosdac_hdf5(filepath) as h5_file:
        meta = extract_verified_metadata(h5_file, filepath)
        vm = meta["verified_metadata"]
        structure = collect_structure(h5_file)
        channels = identify_spectral_channels(structure["datasets"])
        if thermal_wv_only:
            raw_to_canonical = {"IMG_TIR1": "TIR1_BT", "IMG_TIR2": "TIR2_BT", "IMG_WV": "WV_BT"}
            filtered: list[dict[str, Any]] = []
            for c in channels:
                ds_name = c["dataset_name"]
                if ds_name in {"TIR1_BT", "TIR2_BT", "WV_BT"}:
                    filtered.append(c)
                elif ds_name in raw_to_canonical:
                    c_copy = dict(c)
                    c_copy["dataset_name"] = raw_to_canonical[ds_name]
                    c_copy["units"] = "K"
                    c_copy["long_name"] = f"{raw_to_canonical[ds_name]} Brightness Temperature"
                    filtered.append(c_copy)
            order = {"TIR1_BT": 0, "TIR2_BT": 1, "WV_BT": 2}
            channels = sorted(filtered, key=lambda x: order.get(x["dataset_name"], 99))
        geo = inspect_and_build_geolocation(h5_file)
        grid: MercatorGrid | None = geo.get("grid")
        if grid is None:
            raise ValueError(f"Cannot visualize {filepath.name}: missing verified Mercator grid.")

        obs_ts = f"{vm['observation_date_utc']} {vm['observation_time_utc']}"
        if cyclone_id is None:
            m_match = identify_cyclone_from_manifest(obs_ts, manifest_csv)
            if m_match["match_status"] != "MATCHED" or not m_match.get("matched_target"):
                raise ValueError(f"Could not match {filepath.name} to manifest: {m_match['detail']}")
            resolved_cid = m_match["matched_target"]["cyclone_id"]
        else:
            resolved_cid = cyclone_id

        imd_match = find_nearest_imd_observation(
            best_track_csv=best_track_csv,
            cyclone_id=resolved_cid,
            target_timestamp_utc=obs_ts,
            tolerance_minutes=30,
        )
        if imd_match.get("match_status") != "MATCHED":
            raise ValueError(f"IMD match failed for {filepath.name}: {imd_match.get('detail')}")

        c_lat = float(imd_match["latitude"])
        c_lon = float(imd_match["longitude"])
        c_x_m, c_y_m = grid.latlon_to_xy(c_lat, c_lon)
        c_x_km = float(c_x_m) * KM_SCALE
        c_y_km = float(c_y_m) * KM_SCALE

        sat_name = vm["satellite_name"]
        sat_prefix = "3DIMG" if sat_name == "INSAT-3D" else "3RIMG"
        ts_tag = obs_ts.replace("-", "").replace(":", "").replace(" ", "_")
        file_prefix = (
            f"{explicit_qc_meta['sample_id']}_{resolved_cid}_{sat_prefix}_{ts_tag}"
            if explicit_qc_meta and explicit_qc_meta.get("sample_id")
            else f"{resolved_cid}_{sat_prefix}_{ts_tag}"
        )

        # Clean explicit metadata formatting (offset_minutes = satellite_observation_time - IMD_target_time)
        if explicit_qc_meta:
            q_sid = str(explicit_qc_meta["sample_id"])
            q_cname = str(explicit_qc_meta["cyclone_name"])
            q_cls = str(explicit_qc_meta["classification_label"])
            q_imd_ts = str(explicit_qc_meta["imd_target_timestamp"])
            q_off = float(explicit_qc_meta["offset_minutes"])
            off_label = f"{q_off:+.0f} min" if abs(q_off - round(q_off)) < 1e-6 else f"{q_off:+.1f} min"
            if abs(q_off) < 1e-6:
                off_label = "0 min"
            single_title_tpl = (
                lambda ch_n, c_meta: (
                    f"{q_sid} | {sat_name} — {ch_n} ({c_meta['central_wavelength']:.2f} {c_meta['wavelength_unit']}) [WGS84 Mercator]\n"
                    f"Cyclone: {q_cname} ({resolved_cid}, Class {q_cls})\n"
                    f"Sat Obs: {obs_ts} UTC | IMD: {q_imd_ts} | Offset (sat - IMD): {off_label}"
                )
            )
            combined_suptitle = (
                f"{q_sid}: {q_cname} ({resolved_cid}, Class {q_cls}) — 20°×20° Native Kelvin Crop\n"
                f"Sat: {sat_name} ({obs_ts} UTC) | IMD: {q_imd_ts} | Offset (sat - IMD): {off_label} | Centre: ({c_lat}°N, {c_lon}°E)"
            )
        else:
            single_title_tpl = (
                lambda ch_n, c_meta: (
                    f"{sat_name} IMAGER L1C SGP — {ch_n} ({c_meta['central_wavelength']:.2f} {c_meta['wavelength_unit']}) [WGS84 Mercator]\n"
                    f"Actual Sat: {obs_ts} UTC | IMD {resolved_cid} ({imd_match['name']}, {imd_match['imd_grade']})"
                )
            )
            combined_suptitle = (
                f"Combined 3-Channel 20° × 20° Native Mercator Crop — {imd_match['name']} ({resolved_cid}, Stage {imd_match['imd_grade']})\n"
                f"IMD Center: ({c_lat}°N, {c_lon}°E) -> ({c_x_km:.1f}, {c_y_km:.1f}) km | {sat_name}: {obs_ts} UTC (Δt = {imd_match['time_difference_minutes']} min)"
            )

        # True projected Mercator extent in km (zero distortion!)
        full_extent_km = grid.xy_extent_for_slices(unit_scale=KM_SCALE)
        step = 2  # Display decimation only (8 km display step on 4 km native sector)

        y_sl, x_sl = grid.bbox_to_slices(c_lat - 10.0, c_lat + 10.0, c_lon - 10.0, c_lon + 10.0)
        crop_extent_km = grid.xy_extent_for_slices(y_slice=y_sl, x_slice=x_sl, unit_scale=KM_SCALE)
        crop_lats = grid.lat_1d_deg[y_sl]
        crop_lons = grid.lon_1d_deg[x_sl]

        # Exact projected bounding box for 20x20 deg crop
        box_x0, box_y0, box_w, box_h = _crop_box_xy_km(
            grid, float(crop_lats.min()), float(crop_lats.max()), float(crop_lons.min()), float(crop_lons.max())
        )

        sector_lon_ticks = [30.0, 50.0, 75.0, 100.0, 120.0]
        sector_lat_ticks = [-40.0, -20.0, 0.0, 20.0, 40.0]

        crop_lon_ticks = [
            float(v)
            for v in np.arange(np.ceil(crop_lons.min() / 5.0) * 5.0, crop_lons.max() + 0.1, 5.0)
        ]
        crop_lat_ticks = [
            float(v)
            for v in np.arange(np.ceil(crop_lats.min() / 5.0) * 5.0, crop_lats.max() + 0.1, 5.0)
        ]

        channel_arrays_crop: dict[str, tuple[np.ma.MaskedArray, dict[str, Any]]] = {}
        hist_samples: dict[str, np.ndarray] = {}

        # 1-3. Individual channel PNGs in true projected Mercator coordinates
        for ch in channels:
            ch_name = ch["dataset_name"]
            raw_full, fill_val = read_2d_channel_slice(h5_file, ch_name)
            masked_full = _mask_channel_array(raw_full, fill_val)
            if include_distribution:
                hist_samples[ch_name] = masked_full.compressed()[::10]

            disp = masked_full[::step, ::step]
            cmap_name, vmin, vmax = _channel_cmap_and_clim(ch_name, masked_full)
            cmap = plt.get_cmap(cmap_name).copy()
            cmap.set_bad(color="#202020")

            fig, ax = plt.subplots(figsize=(9.5, 8.2), dpi=130)
            im = ax.imshow(
                disp,
                origin="upper",
                extent=full_extent_km,
                cmap=cmap,
                vmin=vmin,
                vmax=vmax,
            )

            ax.plot(
                c_x_km,
                c_y_km,
                marker="x",
                color="cyan",
                markersize=10,
                markeredgewidth=2,
                label=f"IMD {resolved_cid} {imd_match['name']} ({c_lat}°N, {c_lon}°E)",
            )
            rect = mpatches.Rectangle(
                (box_x0, box_y0),
                box_w,
                box_h,
                linewidth=1.5,
                edgecolor="cyan",
                facecolor="none",
                linestyle="--",
                label="20° × 20° Storm Crop Box",
            )
            ax.add_patch(rect)

            _apply_projected_axes(ax, grid, sector_lon_ticks, sector_lat_ticks, show_secondary_deg=True)

            cbar = fig.colorbar(im, ax=ax, shrink=0.78, pad=0.11)
            cbar.set_label(f"{ch['long_name']} ({ch['units']})", fontsize=9.5)

            ax.set_title(single_title_tpl(ch_name, ch), fontsize=8.5, pad=34)
            ax.legend(loc="upper right", fontsize=8, framealpha=0.85)

            png_path = out_dir / f"{file_prefix}_{ch_name}.png"
            fig.tight_layout(rect=[0.02, 0.0, 1.0, 0.96])
            fig.savefig(png_path, dpi=130)
            plt.close(fig)

            generated.append(
                {
                    "file": str(png_path.as_posix()),
                    "cyclone_id": resolved_cid,
                    "satellite": sat_name,
                    "timestamp_utc": f"{obs_ts} UTC",
                    "channel": ch_name,
                    "type": "channel_full_sector_mercator",
                    "projection": "WGS84 Mercator (lon_0=75E)",
                    "display_decimation": step,
                    "center_projected_km": [round(c_x_km, 3), round(c_y_km, 3)],
                    "units": ch["units"],
                }
            )

            raw_crop, _ = read_2d_channel_slice(h5_file, ch_name, y_slice=y_sl, x_slice=x_sl)
            channel_arrays_crop[ch_name] = (_mask_channel_array(raw_crop, fill_val), ch)

        # 4. Combined three-channel native-resolution 20° x 20° storm-centred visualization (Mercator XY)
        fig, axes = plt.subplots(1, len(channels), figsize=(17.0, 5.8), dpi=130)
        if len(channels) == 1:
            axes = [axes]
        for ax, ch in zip(axes, channels):
            ch_name = ch["dataset_name"]
            crop_masked, ch_meta = channel_arrays_crop[ch_name]
            cmap_name, vmin, vmax = _channel_cmap_and_clim(ch_name, crop_masked)
            cmap = plt.get_cmap(cmap_name).copy()
            cmap.set_bad(color="#202020")

            im = ax.imshow(
                crop_masked,
                origin="upper",
                extent=crop_extent_km,
                cmap=cmap,
                vmin=vmin,
                vmax=vmax,
            )
            ax.plot(c_x_km, c_y_km, marker="+", color="cyan", markersize=12, markeredgewidth=2)
            crop_rect = mpatches.Rectangle(
                (crop_extent_km[0], crop_extent_km[2]),
                crop_extent_km[1] - crop_extent_km[0],
                crop_extent_km[3] - crop_extent_km[2],
                linewidth=1.5,
                edgecolor="cyan",
                facecolor="none",
                linestyle="--",
            )
            ax.add_patch(crop_rect)
            _apply_projected_axes(ax, grid, crop_lon_ticks, crop_lat_ticks, show_secondary_deg=True)
            ax.set_title(
                f"{ch_name} ({ch_meta['central_wavelength']:.2f} {ch_meta['wavelength_unit']})",
                fontsize=9.8,
                pad=28,
            )
            cbar = fig.colorbar(im, ax=ax, shrink=0.72, pad=0.14)
            cbar.set_label(f"BT ({ch_meta['units']})", fontsize=8)

        fig.suptitle(combined_suptitle, fontsize=10.2, y=0.98)
        crop_png = out_dir / f"{file_prefix}_combined_3ch_crop.png"
        fig.tight_layout(rect=[0.0, 0.0, 1.0, 0.90])
        fig.savefig(crop_png, dpi=130)
        plt.close(fig)
        generated.append(
            {
                "file": str(crop_png.as_posix()),
                "cyclone_id": resolved_cid,
                "satellite": sat_name,
                "timestamp_utc": f"{obs_ts} UTC",
                "channel": "TIR1_BT,TIR2_BT,WV_BT",
                "type": "combined_3ch_20x20_crop_mercator",
                "projection": "WGS84 Mercator (lon_0=75E)",
                "display_decimation": 1,
                "center_projected_km": [round(c_x_km, 3), round(c_y_km, 3)],
                "units": "K",
            }
        )

        if include_distribution and hist_samples:
            fig, ax = plt.subplots(figsize=(9, 5), dpi=130)
            for ch_name, vals in hist_samples.items():
                ax.hist(vals, bins=80, alpha=0.45, density=True, label=ch_name)
            ax.set_title(f"Brightness Temperature Distributions — {sat_name} ({obs_ts} UTC)")
            ax.set_xlabel("Brightness Temperature (K)")
            ax.set_ylabel("Probability Density")
            ax.grid(alpha=0.3)
            ax.legend()
            hist_png = out_dir / f"{file_prefix}_bt_distributions.png"
            fig.tight_layout()
            fig.savefig(hist_png, dpi=130)
            plt.close(fig)
            generated.append(
                {
                    "file": str(hist_png.as_posix()),
                    "cyclone_id": resolved_cid,
                    "satellite": sat_name,
                    "timestamp_utc": f"{obs_ts} UTC",
                    "channel": "TIR1_BT,TIR2_BT,WV_BT",
                    "type": "distribution",
                    "units": "K",
                }
            )

    return generated


def generate_pilot_batch_visualizations(
    raw_dir: Path = Path("data/raw/mosdac"),
    best_track_csv: Path = DEFAULT_BEST_TRACK,
    manifest_csv: Path = DEFAULT_PILOT_MANIFEST,
    out_dir: Path = DEFAULT_PILOT_VIZ_DIR,
    thermal_wv_only: bool = False,
) -> list[dict[str, Any]]:
    """Generate all required channel + combined visualizations for every HDF5 file in raw_dir."""
    h5_files = sorted(raw_dir.glob("*.h5"))
    all_outputs: list[dict[str, Any]] = []
    for h5_path in h5_files:
        logger.info("Generating projected Mercator visualizations for %s", h5_path.name)
        outs = generate_visualizations(
            filepath=h5_path,
            best_track_csv=best_track_csv,
            out_dir=out_dir,
            cyclone_id=None,
            manifest_csv=manifest_csv,
            include_distribution=False,
            thermal_wv_only=thermal_wv_only,
        )
        all_outputs.extend(outs)

    manifest_json = out_dir / "pilot_visualizations_index.json"
    with open(manifest_json, "w", encoding="utf-8") as f:
        json.dump(all_outputs, f, indent=2)
    logger.info("Generated %d pilot visualizations under %s", len(all_outputs), out_dir)
    return all_outputs


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate MOSDAC channel visualizations.")
    parser.add_argument("--file", type=Path, default=DEFAULT_HDF5)
    parser.add_argument("--batch-raw-dir", type=Path, default=None, help="Run for all .h5 files in dir")
    parser.add_argument("--best-track", type=Path, default=DEFAULT_BEST_TRACK)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_PILOT_MANIFEST)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--cyclone-id", type=str, default=None)
    args = parser.parse_args()

    if args.batch_raw_dir is not None:
        outputs = generate_pilot_batch_visualizations(
            raw_dir=args.batch_raw_dir,
            best_track_csv=args.best_track,
            manifest_csv=args.manifest,
            out_dir=args.out_dir if args.out_dir != DEFAULT_OUT_DIR else DEFAULT_PILOT_VIZ_DIR,
        )
    else:
        outputs = generate_visualizations(
            filepath=args.file,
            best_track_csv=args.best_track,
            out_dir=args.out_dir,
            cyclone_id=args.cyclone_id,
            manifest_csv=args.manifest,
        )
    print(f"Generated {len(outputs)} visualization PNG(s).")


if __name__ == "__main__":
    main()
