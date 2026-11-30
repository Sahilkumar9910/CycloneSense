"""Calibration verification and metadata inspection for MOSDAC L1C Imager datasets."""

from __future__ import annotations

from typing import Any

import h5py

from src.data.mosdac_metadata import extract_attrs


def inspect_calibration_status(h5_file: h5py.File, channel_names: list[str]) -> dict[str, Any]:
    """Inspect whether channels store calibrated physical values or raw counts."""
    root_cal_type = extract_attrs(h5_file.attrs).get("Radiometric_Calibration_Type")
    channel_cal: dict[str, Any] = {}

    for name in channel_names:
        ds = h5_file[name]
        attrs = extract_attrs(ds.attrs)
        units = attrs.get("units")
        long_name = str(attrs.get("long_name", ""))
        already_bt_kelvin = units == "K" and "brightness temperature" in long_name.lower()
        lut_name = f"{name}_TEMP"
        lut_available = False
        lut_units = None
        lut_fill = None
        if lut_name in h5_file:
            lut_attrs = extract_attrs(h5_file[lut_name].attrs)
            lut_units = lut_attrs.get("units")
            lut_fill = lut_attrs.get("_FillValue")
            lut_available = lut_units == "K" and "brightness temperature" in str(lut_attrs.get("long_name", "")).lower()

        channel_cal[name] = {
            "units": units,
            "long_name": long_name,
            "dtype": str(ds.dtype),
            "bits_per_pixel": attrs.get("bits_per_pixel"),
            "invert": attrs.get("invert"),
            "already_calibrated_brightness_temperature_k": already_bt_kelvin,
            "calibratable_via_lut_k": lut_available,
            "lut_dataset": lut_name if lut_available else None,
            "lut_units": lut_units,
            "lut_fill_value": lut_fill,
            "radiance_units": attrs.get("radiance_units"),
            "lab_radiance_coefficients": {
                "scale_factor": attrs.get("lab_radiance_scale_factor"),
                "add_offset": attrs.get("lab_radiance_add_offset"),
                "quad": attrs.get("lab_radiance_quad"),
            },
            "gsics_radiance_coefficients": {
                "scale_factor": attrs.get("lab_radiance_scale_factor_gsics"),
                "add_offset": attrs.get("lab_radiance_add_offset_gsics"),
                "quad": attrs.get("lab_radiance_quad_gsics"),
            },
            "recommended_action": (
                "Use directly as Kelvin Brightness Temperature after masking _FillValue (-999.0); "
                "do NOT re-apply radiance-to-BT calibration unless converting raw GreyCount."
                if already_bt_kelvin
                else (
                    f"Map masked raw counts through Kelvin lookup table '{lut_name}' (after excluding raw _FillValue and LUT fill)."
                    if lut_available
                    else "Verify calibration equation against MOSDAC L1C documentation before scaling."
                )
            ),
        }

    return {
        "radiometric_calibration_type": root_cal_type,
        "channels": channel_cal,
    }
