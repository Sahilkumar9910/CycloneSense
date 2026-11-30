"""Memory-efficient HDF5 reader and statistical utilities for MOSDAC INSAT-3D/3DR files."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

import h5py
import numpy as np

logger = logging.getLogger(__name__)


@contextmanager
def open_mosdac_hdf5(filepath: str | Path) -> Iterator[h5py.File]:
    """Open a MOSDAC HDF5 file strictly in read-only mode."""
    path = Path(filepath)
    if not path.exists():
        raise FileNotFoundError(f"MOSDAC HDF5 file not found: {path}")
    if not path.is_file():
        raise ValueError(f"Expected file path, got non-file: {path}")

    with h5py.File(path, "r") as h5_file:
        yield h5_file


def _iter_dataset_slices(dataset: h5py.Dataset) -> Iterator[np.ndarray]:
    """Yield chunks or row blocks from an HDF5 dataset to bound peak memory usage."""
    if dataset.ndim == 0 or dataset.size == 0:
        yield np.asarray(dataset[()])
        return

    if dataset.chunks is not None and dataset.ndim == 3:
        # Iterate along chunks in the Y dimension for contiguous band slices
        t_len, y_len, _ = dataset.shape
        y_step = max(1, dataset.chunks[1])
        for t_idx in range(t_len):
            for y0 in range(0, y_len, y_step):
                y1 = min(y_len, y0 + y_step)
                yield np.asarray(dataset[t_idx, y0:y1, :])
        return

    if dataset.ndim == 1 or dataset.size <= 1_000_000:
        yield np.asarray(dataset[:])
        return

    axis0 = dataset.shape[0]
    step = max(1, min(axis0, 256))
    for i0 in range(0, axis0, step):
        i1 = min(axis0, i0 + step)
        yield np.asarray(dataset[i0:i1])


def compute_dataset_stats_chunked(
    dataset: h5py.Dataset, fill_value: float | int | None = None
) -> dict[str, Any]:
    """Compute exact min, max, mean, std, fill count, and NaN/Inf count without full RAM load."""
    if not np.issubdtype(dataset.dtype, np.number):
        return {
            "numeric": False,
            "total_elements": int(dataset.size),
            "note": f"Non-numeric dtype {dataset.dtype}",
        }

    total_elements = int(dataset.size)
    valid_count = 0
    fill_count = 0
    nan_count = 0
    inf_count = 0
    global_min: float | None = None
    global_max: float | None = None

    # Parallel Welford / Chan accumulator for numerical stability
    mean_acc = 0.0
    m2_acc = 0.0

    for block in _iter_dataset_slices(dataset):
        arr = np.asarray(block)
        if np.issubdtype(arr.dtype, np.floating):
            nan_mask = np.isnan(arr)
            inf_mask = np.isinf(arr)
            nan_count += int(np.count_nonzero(nan_mask))
            inf_count += int(np.count_nonzero(inf_mask))
        else:
            nan_mask = np.zeros(arr.shape, dtype=bool)
            inf_mask = np.zeros(arr.shape, dtype=bool)

        if fill_value is not None:
            if np.issubdtype(arr.dtype, np.floating) and np.isnan(fill_value):
                fill_mask = nan_mask
            else:
                fill_mask = arr == fill_value
            fill_count += int(np.count_nonzero(fill_mask))
        else:
            fill_mask = np.zeros(arr.shape, dtype=bool)

        valid_mask = ~(nan_mask | inf_mask | fill_mask)
        valid_vals = arr[valid_mask].astype(np.float64, copy=False)
        n_b = int(valid_vals.size)
        if n_b == 0:
            continue

        b_min = float(np.min(valid_vals))
        b_max = float(np.max(valid_vals))
        global_min = b_min if global_min is None else min(global_min, b_min)
        global_max = b_max if global_max is None else max(global_max, b_max)

        b_mean = float(np.mean(valid_vals))
        b_m2 = float(np.sum((valid_vals - b_mean) ** 2))

        if valid_count == 0:
            mean_acc = b_mean
            m2_acc = b_m2
            valid_count = n_b
        else:
            n_total = valid_count + n_b
            delta = b_mean - mean_acc
            mean_acc = mean_acc + delta * (n_b / n_total)
            m2_acc = m2_acc + b_m2 + (delta ** 2) * (valid_count * n_b / n_total)
            valid_count = n_total

    std_val = float(np.sqrt(m2_acc / valid_count)) if valid_count > 0 else None
    missing_total = total_elements - valid_count
    return {
        "numeric": True,
        "total_elements": total_elements,
        "valid_count": valid_count,
        "fill_value_used": fill_value,
        "fill_count": fill_count,
        "nan_count": nan_count,
        "inf_count": inf_count,
        "missing_or_invalid_count": missing_total,
        "missing_pct": round((missing_total / total_elements) * 100.0, 4)
        if total_elements > 0
        else 0.0,
        "min": round(global_min, 6) if global_min is not None else None,
        "max": round(global_max, 6) if global_max is not None else None,
        "mean": round(mean_acc, 6) if valid_count > 0 else None,
        "std": round(std_val, 6) if std_val is not None else None,
    }


def read_2d_channel_slice(
    h5_file: h5py.File,
    dataset_name: str,
    y_slice: slice | None = None,
    x_slice: slice | None = None,
    time_index: int = 0,
) -> tuple[np.ndarray, float | int | None]:
    """Read a 2D slice (or full frame) from a 3D (time, Y, X) channel dataset."""
    canonical_map = {
        "TIR1_BT": ("IMG_TIR1", "IMG_TIR1_TEMP"),
        "TIR2_BT": ("IMG_TIR2", "IMG_TIR2_TEMP"),
        "WV_BT": ("IMG_WV", "IMG_WV_TEMP"),
    }
    if dataset_name not in h5_file and dataset_name in canonical_map:
        return read_kelvin_channel_slice(
            h5_file=h5_file,
            canonical_name=dataset_name,
            y_slice=y_slice,
            x_slice=x_slice,
            time_index=time_index,
        )

    ds = h5_file[dataset_name]
    fill_val = ds.attrs["_FillValue"] if "_FillValue" in ds.attrs else ds.fillvalue
    if hasattr(fill_val, "item"):
        fill_val = fill_val.item()
    ys = y_slice if y_slice is not None else slice(None)
    xs = x_slice if x_slice is not None else slice(None)
    if ds.ndim == 3:
        data = np.asarray(ds[time_index, ys, xs])
    elif ds.ndim == 2:
        data = np.asarray(ds[ys, xs])
    else:
        raise ValueError(f"Unsupported dataset ndim={ds.ndim} for {dataset_name}")
    return data, fill_val


def read_kelvin_channel_slice(
    h5_file: h5py.File,
    canonical_name: str,
    y_slice: slice | None = None,
    x_slice: slice | None = None,
    time_index: int = 0,
) -> tuple[np.ndarray, float]:
    """Read a 2D canonical thermal/WV slice in Kelvin (direct BT dataset or IMG_* + *_TEMP LUT)."""
    if canonical_name in h5_file:
        arr, fv = read_2d_channel_slice(
            h5_file, canonical_name, y_slice=y_slice, x_slice=x_slice, time_index=time_index
        )
        out_fv = float(fv) if fv is not None else -999.0
        return arr.astype(np.float32, copy=False), out_fv

    raw_to_lut = {
        "TIR1_BT": ("IMG_TIR1", "IMG_TIR1_TEMP"),
        "TIR2_BT": ("IMG_TIR2", "IMG_TIR2_TEMP"),
        "WV_BT": ("IMG_WV", "IMG_WV_TEMP"),
        "IMG_TIR1": ("IMG_TIR1", "IMG_TIR1_TEMP"),
        "IMG_TIR2": ("IMG_TIR2", "IMG_TIR2_TEMP"),
        "IMG_WV": ("IMG_WV", "IMG_WV_TEMP"),
    }
    if canonical_name not in raw_to_lut:
        raise KeyError(f"Unsupported canonical Kelvin channel: {canonical_name}")
    raw_name, lut_name = raw_to_lut[canonical_name]
    if raw_name not in h5_file or lut_name not in h5_file:
        raise KeyError(f"Missing {canonical_name} or ({raw_name}, {lut_name}) in HDF5 file.")

    raw_counts, raw_fill = read_2d_channel_slice(
        h5_file, raw_name, y_slice=y_slice, x_slice=x_slice, time_index=time_index
    )
    lut_ds = h5_file[lut_name]
    lut = np.asarray(lut_ds[:], dtype=np.float32)
    lut_fill_attr = lut_ds.attrs["_FillValue"] if "_FillValue" in lut_ds.attrs else None
    if hasattr(lut_fill_attr, "item"):
        lut_fill_attr = lut_fill_attr.item()

    out_fill = np.float32(-999.0)
    valid_count = np.ones(raw_counts.shape, dtype=bool)
    if raw_fill is not None:
        valid_count &= raw_counts != raw_fill
    valid_count &= (raw_counts >= 0) & (raw_counts < lut.shape[0])

    safe_idx = np.where(valid_count, raw_counts, 0).astype(np.int64, copy=False)
    bt = lut[safe_idx].astype(np.float32, copy=True)
    if lut_fill_attr is not None:
        valid_count &= bt != np.float32(lut_fill_attr)
    bt[~valid_count] = out_fill
    return bt, float(out_fill)
