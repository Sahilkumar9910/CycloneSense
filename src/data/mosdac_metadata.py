"""Metadata extraction and inventory helpers for MOSDAC INSAT-3D/3DR HDF5 files."""

from __future__ import annotations

import datetime as dt
import logging
import os
import re
from pathlib import Path
from typing import Any

import h5py
import numpy as np

logger = logging.getLogger(__name__)

FILENAME_PATTERN = re.compile(
    r"^(?P<sat_prefix>3DIMG|3RIMG)_(?P<date>\d{2}[A-Z]{3}\d{4})_(?P<time>\d{4})_"
    r"(?P<level>L\d[A-Z])_(?P<product_type>[A-Z]+)(?:_(?P<version>V\d+R\d+))?(?:_(?P<bands>B\w+))?\.h5$"
)


def decode_hdf5_value(value: Any) -> Any:
    """Convert HDF5 attribute values (bytes, numpy scalars/arrays) into JSON-safe Python types."""
    if isinstance(value, (bytes, np.bytes_)):
        return value.decode("utf-8", errors="replace").strip()
    if isinstance(value, np.ndarray):
        if value.dtype.kind in {"S", "a"}:
            decoded = [v.decode("utf-8", errors="replace").strip() for v in value.flat]
            return decoded[0] if value.size == 1 else decoded
        if value.dtype == object:
            items = [decode_hdf5_value(v) for v in value.flat]
            return items[0] if value.size == 1 else items
        if value.size == 1:
            return value.item()
        if value.size <= 32:
            return value.tolist()
        return f"<ndarray shape={value.shape} dtype={value.dtype}>"
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, h5py.Reference):
        return f"<HDF5 reference>"
    if isinstance(value, (list, tuple)):
        return [decode_hdf5_value(v) for v in value]
    return value


def extract_attrs(obj: h5py.AttributeManager) -> dict[str, Any]:
    """Extract all HDF5 attributes from a file, group, or dataset."""
    attrs: dict[str, Any] = {}
    for key, val in obj.items():
        if key in {"REFERENCE_LIST", "DIMENSION_LIST"}:
            attrs[key] = f"<HDF5 dimension/reference metadata len={len(val)}>"
        else:
            attrs[key] = decode_hdf5_value(val)
    return attrs


def parse_filename_metadata(filepath: Path) -> dict[str, Any]:
    """Parse structured tokens from a MOSDAC HDF5 filename without assuming channel meanings."""
    match = FILENAME_PATTERN.match(filepath.name)
    if not match:
        return {"filename_pattern_matched": False, "filename": filepath.name}
    info = match.groupdict()
    info["filename_pattern_matched"] = True
    info["filename"] = filepath.name
    return info


def parse_cf_time(h5_file: h5py.File) -> dict[str, Any]:
    """Parse the CF-style 'time' dataset into an ISO-8601 UTC timestamp if present."""
    if "time" not in h5_file:
        return {"present": False}
    time_ds = h5_file["time"]
    units_str = str(decode_hdf5_value(time_ds.attrs.get("units", "")))
    raw_values = [float(v) for v in time_ds[:]]
    result: dict[str, Any] = {
        "present": True,
        "raw_values": raw_values,
        "units": units_str,
        "parsed_utc": [],
    }
    match = re.match(
        r"^(minutes|seconds|hours|days)\s+since\s+(\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2})$",
        units_str.strip(),
        flags=re.IGNORECASE,
    )
    if match:
        unit, origin_str = match.groups()
        origin = dt.datetime.fromisoformat(origin_str.replace(" ", "T")).replace(
            tzinfo=dt.timezone.utc
        )
        delta_kw = unit.lower()
        for val in raw_values:
            ts = origin + dt.timedelta(**{delta_kw: val})
            result["parsed_utc"].append(ts.strftime("%Y-%m-%d %H:%M:%S UTC"))
    return result


def collect_structure(h5_file: h5py.File) -> dict[str, Any]:
    """Walk all groups and datasets in an open HDF5 file and record structural metadata."""
    groups: list[str] = ["/"]
    datasets: list[dict[str, Any]] = []

    def _visitor(name: str, obj: Any) -> None:
        if isinstance(obj, h5py.Group):
            groups.append(f"/{name}")
        elif isinstance(obj, h5py.Dataset):
            datasets.append(
                {
                    "path": f"/{name}",
                    "name": name,
                    "shape": list(obj.shape),
                    "ndim": int(obj.ndim),
                    "size": int(obj.size),
                    "dtype": str(obj.dtype),
                    "chunks": list(obj.chunks) if obj.chunks is not None else None,
                    "compression": obj.compression,
                    "compression_opts": obj.compression_opts,
                    "h5_fillvalue": decode_hdf5_value(obj.fillvalue),
                    "attr_fillvalue": decode_hdf5_value(obj.attrs["_FillValue"])
                    if "_FillValue" in obj.attrs
                    else None,
                    "attributes": extract_attrs(obj.attrs),
                }
            )

    h5_file.visititems(_visitor)
    return {"groups": groups, "datasets": datasets}


def extract_verified_metadata(h5_file: h5py.File, filepath: Path) -> dict[str, Any]:
    """Extract verified HDF5 metadata and clearly separate inferred/derived fields."""
    root_attrs = extract_attrs(h5_file.attrs)
    time_info = parse_cf_time(h5_file)
    fn_info = parse_filename_metadata(filepath)

    acq_date = root_attrs.get("Acquisition_Date")
    acq_time_gmt = root_attrs.get("Acquisition_Time_in_GMT")
    acq_start = root_attrs.get("Acquisition_Start_Time")
    acq_end = root_attrs.get("Acquisition_End_Time")

    obs_date_iso = None
    obs_time_utc = None
    if acq_date and acq_time_gmt:
        try:
            parsed_dt = dt.datetime.strptime(f"{acq_date} {acq_time_gmt}", "%d%b%Y %H%M")
            obs_date_iso = parsed_dt.strftime("%Y-%m-%d")
            obs_time_utc = parsed_dt.strftime("%H:%M:%S")
        except ValueError:
            logger.warning("Could not parse Acquisition_Date/Time: %s %s", acq_date, acq_time_gmt)

    sat_name = root_attrs.get("Satellite_Name")
    proc_level = root_attrs.get("Processing_Level")
    prod_type = root_attrs.get("Product_Type")
    sensor_id = root_attrs.get("Sensor_Id")
    inferred_product_id = None
    if sat_name == "INSAT-3D" and sensor_id and proc_level and prod_type:
        inferred_product_id = f"3D{sensor_id}_{proc_level}_{prod_type}"
    elif sat_name == "INSAT-3DR" and sensor_id and proc_level and prod_type:
        inferred_product_id = f"3R{sensor_id}_{proc_level}_{prod_type}"

    return {
        "file_info": {
            "filename": filepath.name,
            "path": str(filepath.as_posix()),
            "size_bytes": os.path.getsize(filepath),
            "size_mb": round(os.path.getsize(filepath) / (1024 * 1024), 3),
            "hdf5_driver": h5_file.driver,
            "hdf5_libver": str(h5_file.libver),
        },
        "verified_metadata": {
            "satellite_name": sat_name,
            "sensor_name": root_attrs.get("Sensor_Name"),
            "sensor_id": sensor_id,
            "processing_level": proc_level,
            "product_type": prod_type,
            "imaging_mode": root_attrs.get("Imaging_Mode"),
            "acquisition_date_raw": acq_date,
            "acquisition_time_gmt_raw": acq_time_gmt,
            "acquisition_start_time": acq_start,
            "acquisition_end_time": acq_end,
            "observation_date_utc": obs_date_iso,
            "observation_time_utc": obs_time_utc,
            "cf_time_dataset": time_info,
            "unique_id": root_attrs.get("Unique_Id"),
            "title": root_attrs.get("title"),
            "hdf_product_file_name_attr": root_attrs.get("HDF_Product_File_Name"),
            "product_creation_time": root_attrs.get("Product_Creation_Time"),
            "software_version": root_attrs.get("Software_Version"),
            "radiometric_calibration_type": root_attrs.get("Radiometric_Calibration_Type"),
            "datum": root_attrs.get("Datum"),
            "ellipsoid": root_attrs.get("Ellipsoid"),
            "conventions": root_attrs.get("conventions"),
            "institute": root_attrs.get("institute"),
            "ground_station": root_attrs.get("Ground_Station"),
            "coverage_bounds_root_attrs": {
                "lower_latitude": root_attrs.get("lower_latitude"),
                "upper_latitude": root_attrs.get("upper_latitude"),
                "left_longitude": root_attrs.get("left_longitude"),
                "right_longitude": root_attrs.get("right_longitude"),
            },
        },
        "inferred_metadata": {
            "filename_tokens": fn_info,
            "mosdac_product_identifier": inferred_product_id,
            "product_version_from_filename": fn_info.get("version"),
            "band_subset_tag_from_filename": fn_info.get("bands"),
            "note": (
                "Product version (V01R00) and band subset tag (B346) come from the "
                "downloaded filename; spectral channel identities are verified from HDF5 datasets."
            ),
        },
        "root_attributes": root_attrs,
    }


def identify_spectral_channels(datasets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Identify spectral image datasets from dataset names and physical attributes."""
    channels: list[dict[str, Any]] = []
    for ds in datasets:
        attrs = ds["attributes"]
        name = ds["name"]
        is_spectral = (
            ds["ndim"] >= 2
            and (
                "central_wavelength" in attrs
                or name.endswith("_BT")
                or any(tok in name.upper() for tok in ("TIR", "WV", "VIS", "SWIR", "MIR"))
            )
        )
        if not is_spectral:
            continue

        # Determine calibration state from verified attributes only
        units = attrs.get("units")
        long_name = str(attrs.get("long_name", ""))
        if units == "K" or "brightness temperature" in long_name.lower():
            quantity_type = "Calibrated Brightness Temperature (K)"
        elif "radiance" in long_name.lower():
            quantity_type = "Calibrated Radiance"
        else:
            quantity_type = "Unverified / Raw or Other"

        channels.append(
            {
                "dataset_path": ds["path"],
                "dataset_name": name,
                "shape": ds["shape"],
                "dtype": ds["dtype"],
                "units": units,
                "long_name": attrs.get("long_name"),
                "central_wavelength": attrs.get("central_wavelength"),
                "wavelength_unit": attrs.get("wavelength_unit"),
                "bandwidth": attrs.get("bandwidth"),
                "resolution": attrs.get("resolution"),
                "resolution_unit": attrs.get("resolution_unit"),
                "bits_per_pixel": attrs.get("bits_per_pixel"),
                "fill_value": ds["attr_fillvalue"]
                if ds["attr_fillvalue"] is not None
                else ds["h5_fillvalue"],
                "quantity_type": quantity_type,
                "calibration_attributes": {
                    k: v
                    for k, v in attrs.items()
                    if any(
                        sub in k.lower()
                        for sub in ("scale", "offset", "quad", "radiance", "invert", "bits")
                    )
                },
            }
        )
    return channels
