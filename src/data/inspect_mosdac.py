"""Phase 2-4 CLI: Inspect a MOSDAC INSAT-3D/3DR HDF5 file using memory-efficient h5py reads."""

from __future__ import annotations

import argparse
import json
import logging
from pathlib import Path
from typing import Any

from src.data.mosdac_metadata import (
    collect_structure,
    extract_verified_metadata,
    identify_spectral_channels,
)
from src.data.mosdac_reader import compute_dataset_stats_chunked, open_mosdac_hdf5
from src.preprocessing.geolocation import inspect_and_build_geolocation
from src.preprocessing.satellite_calibration import inspect_calibration_status

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("inspect_mosdac")

DEFAULT_HDF5 = Path("data/raw/mosdac/3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5")
DEFAULT_OUT_JSON = Path("reports/mosdac/inspection_summary.json")


def inspect_mosdac_file(filepath: Path) -> dict[str, Any]:
    """Run complete structural, numerical, spectral, calibration, and geolocation inspection."""
    logger.info("Inspecting HDF5 file: %s", filepath)
    with open_mosdac_hdf5(filepath) as h5_file:
        meta = extract_verified_metadata(h5_file, filepath)
        structure = collect_structure(h5_file)

        # Memory-efficient numerical summary per dataset
        for ds_info in structure["datasets"]:
            ds_obj = h5_file[ds_info["name"]]
            fill_val = (
                ds_info["attr_fillvalue"]
                if ds_info["attr_fillvalue"] is not None
                else ds_info["h5_fillvalue"]
            )
            ds_info["numerical_stats"] = compute_dataset_stats_chunked(
                ds_obj, fill_value=fill_val
            )

        channels = identify_spectral_channels(structure["datasets"])
        channel_names = [c["dataset_name"] for c in channels]
        calibration = inspect_calibration_status(h5_file, channel_names)

        geo_raw = inspect_and_build_geolocation(h5_file)
        geo_serializable = {k: v for k, v in geo_raw.items() if k != "grid"}

        # Check presence of standard INSAT-3D Imager bands without assuming them
        expected_bands_check = {
            "TIR1": any("TIR1" in c["dataset_name"].upper() for c in channels),
            "TIR2": any("TIR2" in c["dataset_name"].upper() for c in channels),
            "WV": any(
                "WV" in c["dataset_name"].upper() and "SWIR" not in c["dataset_name"].upper()
                for c in channels
            ),
            "VIS": any("VIS" in c["dataset_name"].upper() for c in channels),
            "MIR": any("MIR" in c["dataset_name"].upper() for c in channels),
            "SWIR": any("SWIR" in c["dataset_name"].upper() for c in channels),
        }

    return {
        "file_info": meta["file_info"],
        "verified_metadata": meta["verified_metadata"],
        "inferred_metadata": meta["inferred_metadata"],
        "root_attributes": meta["root_attributes"],
        "structure": {
            "group_count": len(structure["groups"]),
            "groups": structure["groups"],
            "dataset_count": len(structure["datasets"]),
            "datasets": structure["datasets"],
        },
        "spectral_channels": {
            "discovered_count": len(channels),
            "standard_band_presence": expected_bands_check,
            "channels": channels,
        },
        "calibration_status": calibration,
        "geolocation": geo_serializable,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspect MOSDAC INSAT HDF5 file.")
    parser.add_argument("--file", type=Path, default=DEFAULT_HDF5, help="Path to .h5 file")
    parser.add_argument(
        "--out-json", type=Path, default=DEFAULT_OUT_JSON, help="Output JSON summary path"
    )
    args = parser.parse_args()

    if not args.file.exists():
        logger.error("Missing HDF5 file at exact path: %s", args.file)
        raise SystemExit(1)

    report = inspect_mosdac_file(args.file)
    args.out_json.parent.mkdir(parents=True, exist_ok=True)
    with open(args.out_json, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    logger.info("Inspection summary written to %s", args.out_json)
    print(
        f"Inspected {report['file_info']['filename']} "
        f"({report['file_info']['size_mb']} MB) | "
        f"Datasets: {report['structure']['dataset_count']} | "
        f"Channels: {[c['dataset_name'] for c in report['spectral_channels']['channels']]} | "
        f"Max corner discrepancy: {report['geolocation'].get('max_corner_discrepancy_deg')} deg"
    )


if __name__ == "__main__":
    main()
