"""Geolocation validation and coordinate conversion for MOSDAC L1C SGP HDF5 grids."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import h5py
import numpy as np

from src.data.mosdac_metadata import extract_attrs

logger = logging.getLogger(__name__)


def _forward_ellipsoidal_mercator(
    lat_deg: np.ndarray | float,
    lon_deg: np.ndarray | float,
    a: float,
    b: float,
    lon0_deg: float,
    lat_ts_deg: float = 0.0,
    false_easting: float = 0.0,
    false_northing: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute Mercator (x, y) in meters from geodetic (lat_deg, lon_deg) on an oblate ellipsoid."""
    e2 = 1.0 - (b / a) ** 2
    e = np.sqrt(e2)
    phi_ts = np.deg2rad(lat_ts_deg)
    k0 = np.cos(phi_ts) / np.sqrt(1.0 - e2 * np.sin(phi_ts) ** 2)

    lat_arr = np.asarray(lat_deg, dtype=np.float64)
    lon_arr = np.asarray(lon_deg, dtype=np.float64)

    # Wrap delta-longitude around lon0 into [-180, 180]
    dlon_deg = ((lon_arr - lon0_deg + 180.0) % 360.0) - 180.0
    x = false_easting + a * k0 * np.deg2rad(dlon_deg)

    phi = np.deg2rad(np.clip(lat_arr, -89.999, 89.999))
    e_sin = e * np.sin(phi)
    y = false_northing + a * k0 * np.log(
        np.tan(np.pi / 4.0 + phi / 2.0) * ((1.0 - e_sin) / (1.0 + e_sin)) ** (e / 2.0)
    )
    return x, y


def _inverse_ellipsoidal_mercator(
    x: np.ndarray | float,
    y: np.ndarray | float,
    a: float,
    b: float,
    lon0_deg: float,
    lat_ts_deg: float = 0.0,
    false_easting: float = 0.0,
    false_northing: float = 0.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Compute geodetic (lat_deg, lon_deg) from Mercator (x, y) on an oblate ellipsoid (EPSG:9804)."""
    e2 = 1.0 - (b / a) ** 2
    e = np.sqrt(e2)
    phi_ts = np.deg2rad(lat_ts_deg)
    k0 = np.cos(phi_ts) / np.sqrt(1.0 - e2 * np.sin(phi_ts) ** 2)

    dx = np.asarray(x, dtype=np.float64) - false_easting
    dy = np.asarray(y, dtype=np.float64) - false_northing

    lon_rad = np.deg2rad(lon0_deg) + dx / (a * k0)
    t = np.exp(-dy / (a * k0))

    # Iterative solution (Snyder eq. 7-9 / EPSG guidance)
    phi = (np.pi / 2.0) - 2.0 * np.arctan(t)
    for _ in range(10):
        e_sin = e * np.sin(phi)
        phi_next = (np.pi / 2.0) - 2.0 * np.arctan(
            t * ((1.0 - e_sin) / (1.0 + e_sin)) ** (e / 2.0)
        )
        if np.max(np.abs(phi_next - phi)) < 1e-13:
            phi = phi_next
            break
        phi = phi_next

    lat_deg = np.rad2deg(phi)
    lon_deg = ((np.rad2deg(lon_rad) + 180.0) % 360.0) - 180.0
    return lat_deg, lon_deg


@dataclass(frozen=True)
class MercatorGrid:
    """Verified CF-1.6 ellipsoidal Mercator grid derived from Projection_Information, X, and Y."""

    semi_major_axis: float
    semi_minor_axis: float
    lon_origin_deg: float
    standard_parallel_deg: float
    false_easting: float
    false_northing: float
    x_meters: np.ndarray
    y_meters: np.ndarray
    lon_1d_deg: np.ndarray
    lat_1d_deg: np.ndarray

    @property
    def shape(self) -> tuple[int, int]:
        return (len(self.y_meters), len(self.x_meters))

    @property
    def lat_orientation(self) -> str:
        return (
            "North-to-South (descending)"
            if self.lat_1d_deg[0] > self.lat_1d_deg[-1]
            else "South-to-North (ascending)"
        )

    @property
    def lon_orientation(self) -> str:
        return (
            "West-to-East (ascending)"
            if self.lon_1d_deg[0] < self.lon_1d_deg[-1]
            else "East-to-West (descending)"
        )

    @property
    def lat_min(self) -> float:
        return float(np.min(self.lat_1d_deg))

    @property
    def lat_max(self) -> float:
        return float(np.max(self.lat_1d_deg))

    @property
    def lon_min(self) -> float:
        return float(np.min(self.lon_1d_deg))

    @property
    def lon_max(self) -> float:
        return float(np.max(self.lon_1d_deg))

    @property
    def x_step_meters(self) -> float:
        return float(np.mean(np.diff(self.x_meters)))

    @property
    def y_step_meters(self) -> float:
        return float(np.mean(np.diff(self.y_meters)))

    def latlon_to_xy(
        self, lat_deg: np.ndarray | float, lon_deg: np.ndarray | float
    ) -> tuple[np.ndarray, np.ndarray]:
        """Project geodetic (lat_deg, lon_deg) into grid Mercator (x_meters, y_meters)."""
        return _forward_ellipsoidal_mercator(
            lat_deg=lat_deg,
            lon_deg=lon_deg,
            a=self.semi_major_axis,
            b=self.semi_minor_axis,
            lon0_deg=self.lon_origin_deg,
            lat_ts_deg=self.standard_parallel_deg,
            false_easting=self.false_easting,
            false_northing=self.false_northing,
        )

    def xy_to_latlon(
        self, x_meters: np.ndarray | float, y_meters: np.ndarray | float
    ) -> tuple[np.ndarray, np.ndarray]:
        """Inverse-project Mercator (x_meters, y_meters) into geodetic (lat_deg, lon_deg)."""
        return _inverse_ellipsoidal_mercator(
            x=x_meters,
            y=y_meters,
            a=self.semi_major_axis,
            b=self.semi_minor_axis,
            lon0_deg=self.lon_origin_deg,
            lat_ts_deg=self.standard_parallel_deg,
            false_easting=self.false_easting,
            false_northing=self.false_northing,
        )

    def xy_extent_for_slices(
        self,
        y_slice: slice | None = None,
        x_slice: slice | None = None,
        unit_scale: float = 1.0,
    ) -> list[float]:
        """Return outer pixel-edge [x_left, x_right, y_bottom, y_top] extent for matplotlib imshow."""
        xs = self.x_meters[x_slice] if x_slice is not None else self.x_meters
        ys = self.y_meters[y_slice] if y_slice is not None else self.y_meters
        half_dx = abs(self.x_step_meters) / 2.0
        half_dy = abs(self.y_step_meters) / 2.0
        x_left = (float(xs.min()) - half_dx) * unit_scale
        x_right = (float(xs.max()) + half_dx) * unit_scale
        y_bottom = (float(ys.min()) - half_dy) * unit_scale
        y_top = (float(ys.max()) + half_dy) * unit_scale
        return [x_left, x_right, y_bottom, y_top]

    def contains_bbox(
        self, lat_min: float, lat_max: float, lon_min: float, lon_max: float
    ) -> bool:
        """Check whether a geographic bounding box lies completely inside grid bounds."""
        return (
            lat_min >= self.lat_min
            and lat_max <= self.lat_max
            and lon_min >= self.lon_min
            and lon_max <= self.lon_max
        )

    def bbox_to_slices(
        self, lat_min: float, lat_max: float, lon_min: float, lon_max: float
    ) -> tuple[slice, slice]:
        """Convert geographic bounding box to inclusive (y_slice, x_slice) indices."""
        y_indices = np.where((self.lat_1d_deg >= lat_min) & (self.lat_1d_deg <= lat_max))[0]
        x_indices = np.where((self.lon_1d_deg >= lon_min) & (self.lon_1d_deg <= lon_max))[0]
        if len(y_indices) == 0 or len(x_indices) == 0:
            raise ValueError(
                f"Bounding box lat=[{lat_min}, {lat_max}], lon=[{lon_min}, {lon_max}] "
                "does not intersect grid."
            )
        return (
            slice(int(y_indices.min()), int(y_indices.max()) + 1),
            slice(int(x_indices.min()), int(x_indices.max()) + 1),
        )


def inspect_and_build_geolocation(h5_file: h5py.File) -> dict[str, Any]:
    """Inspect geolocation datasets/projection metadata and derive 1D lat/lon if verified."""
    has_explicit_latlon = any(
        k.lower() in {"latitude", "lat", "longitude", "lon"} for k in h5_file.keys()
    )

    if "Projection_Information" not in h5_file or "X" not in h5_file or "Y" not in h5_file:
        return {
            "has_explicit_latlon": has_explicit_latlon,
            "derivable_from_projection": False,
            "reason": "Missing Projection_Information, X, or Y datasets.",
            "grid": None,
        }

    proj_attrs = extract_attrs(h5_file["Projection_Information"].attrs)
    grid_mapping = str(proj_attrs.get("grid_mapping_name", "")).lower()
    if grid_mapping != "mercator":
        return {
            "has_explicit_latlon": has_explicit_latlon,
            "derivable_from_projection": False,
            "reason": f"Unsupported grid_mapping_name: {grid_mapping}",
            "projection_attributes": proj_attrs,
            "grid": None,
        }

    a = float(proj_attrs["semi_major_axis"])
    b = float(proj_attrs["semi_minor_axis"])
    lon0 = float(proj_attrs["longitude_of_projection_origin"])
    lat_ts = float(proj_attrs.get("standard_parallel", 0.0))
    fe = float(proj_attrs.get("false_easting", 0.0))
    fn = float(proj_attrs.get("false_northing", 0.0))

    x_m = np.asarray(h5_file["X"][:], dtype=np.float64)
    y_m = np.asarray(h5_file["Y"][:], dtype=np.float64)

    lat_1d, lon_1d = _inverse_ellipsoidal_mercator(
        x=x_m,
        y=y_m,
        a=a,
        b=b,
        lon0_deg=lon0,
        lat_ts_deg=lat_ts,
        false_easting=fe,
        false_northing=fn,
    )

    grid = MercatorGrid(
        semi_major_axis=a,
        semi_minor_axis=b,
        lon_origin_deg=lon0,
        standard_parallel_deg=lat_ts,
        false_easting=fe,
        false_northing=fn,
        x_meters=x_m,
        y_meters=y_m,
        lon_1d_deg=lon_1d,
        lat_1d_deg=lat_1d,
    )

    # Cross-check computed corner coordinates against documented Projection_Information bounds
    computed_corners = {
        "upper_left": [round(float(lat_1d[0]), 6), round(float(lon_1d[0]), 6)],
        "upper_right": [round(float(lat_1d[0]), 6), round(float(lon_1d[-1]), 6)],
        "lower_left": [round(float(lat_1d[-1]), 6), round(float(lon_1d[0]), 6)],
        "lower_right": [round(float(lat_1d[-1]), 6), round(float(lon_1d[-1]), 6)],
    }

    declared_corners = {
        "upper_left": proj_attrs.get("upper_left_lat_lon(degrees)"),
        "upper_right": proj_attrs.get("upper_right_lat_lon(degrees)"),
        "lower_left": proj_attrs.get("lower_left_lat_lon(degrees)"),
        "lower_right": proj_attrs.get("lower_right_lat_lon(degrees)"),
    }

    corner_errors_deg: dict[str, list[float]] = {}
    max_corner_error_deg = 0.0
    for key, comp in computed_corners.items():
        decl = declared_corners.get(key)
        if isinstance(decl, list) and len(decl) == 2:
            err_lat = abs(comp[0] - float(decl[0]))
            err_lon = abs(comp[1] - float(decl[1]))
            corner_errors_deg[key] = [round(err_lat, 6), round(err_lon, 6)]
            max_corner_error_deg = max(max_corner_error_deg, err_lat, err_lon)

    x_steps = np.diff(x_m)
    y_steps = np.diff(y_m)

    return {
        "has_explicit_latlon": has_explicit_latlon,
        "derivable_from_projection": True,
        "projection_method": "CF-1.6 Ellipsoidal Mercator Inverse (WGS84)",
        "projection_attributes": proj_attrs,
        "x_shape": list(x_m.shape),
        "y_shape": list(y_m.shape),
        "x_range_meters": [float(x_m.min()), float(x_m.max())],
        "y_range_meters": [float(y_m.min()), float(y_m.max())],
        "x_step_meters_mean": round(float(np.mean(x_steps)), 4),
        "y_step_meters_mean": round(float(np.mean(y_steps)), 4),
        "lat_range_deg": [round(grid.lat_min, 6), round(grid.lat_max, 6)],
        "lon_range_deg": [round(grid.lon_min, 6), round(grid.lon_max, 6)],
        "lat_nan_count": int(np.count_nonzero(np.isnan(lat_1d))),
        "lon_nan_count": int(np.count_nonzero(np.isnan(lon_1d))),
        "lat_orientation": grid.lat_orientation,
        "lon_orientation": grid.lon_orientation,
        "longitude_convention": "[-180, 180] degrees East",
        "computed_corners_deg": computed_corners,
        "declared_corners_deg": declared_corners,
        "corner_discrepancy_deg": corner_errors_deg,
        "max_corner_discrepancy_deg": round(max_corner_error_deg, 6),
        "grid": grid,
    }
