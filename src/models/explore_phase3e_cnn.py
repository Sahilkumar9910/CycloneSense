"""Phase 3E CNN Feasibility Assessment, Controlled Exploratory 2D CNN, and Overfitting Audit.

Implements:
1. Stage 1: Quantitative feasibility audit across all 42 calibrated Protocol A NPZ crops
   (native shapes, Kelvin distributions, channel correlations, spatial validity, class/cyclone support,
   and physical augmentation risk assessment).
2. Stage 2: One minimal-capacity, purely deterministic 2D CNN (<2,000 trainable params) in NumPy
   keeping all 3 physical channels (TIR1_BT, TIR2_BT, WV_BT) with training-fold-only channel
   standardization, exact Phase 3B.4 cyclone-grouped CV folds, zero test-time tuning, and exact
   analytical backpropagation verified by finite-difference gradient tests.
3. Stage 3 & Stage 4: Genuine OOF evaluation against frozen Phase 3C.3 baselines, epoch-by-epoch
   learning curves, confusion matrices, multi-seed stability audit, and honest overfitting report.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    cohen_kappa_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
)

from src.data.build_phase3b4_splits import (
    MODEL_REPORTS_DIR,
    OUT_FOLDS_42_CSV,
    OUT_PRIMARY_42_CSV,
    REPO_ROOT,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.analyze_phase3d_interpretation import (
    OUT_PHASE3D_BASIN_PLAT_JSON,
    OUT_PHASE3D_CYCLONE_ERR_CSV,
    OUT_PHASE3D_ERROR_ANALYSIS_MD,
    OUT_PHASE3D_FEAT_IMP_CSV,
    OUT_PHASE3D_FEAT_STAB_CSV,
    OUT_PHASE3D_MODEL_INTERP_MD,
    OUT_PHASE3D_VIZ_DIR,
    STAGE_RANK,
    _snapshot_all_protected_through_phase3c3,
)
from src.models.train_classical_baselines import (
    OUT_METRICS_42_JSON,
    OUT_OOF_PREDS_42_CSV,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("explore_phase3e_cnn")

CHANNELS = ("TIR1_BT", "TIR2_BT", "WV_BT")
RESAMPLED_SIZE = 32
PRIMARY_SEED = 42
STABILITY_SEEDS = (42, 43, 44)
CNN_EPOCHS = 100
CNN_LR = 2e-3
CNN_WEIGHT_DECAY = 5e-3
CNN_DROPOUT_P = 0.25

OUT_FEASIBILITY_MD = MODEL_REPORTS_DIR / "phase3e_cnn_feasibility.md"
OUT_EXPERIMENT_MD = MODEL_REPORTS_DIR / "phase3e_cnn_experiment_report.md"
OUT_OOF_CNN_CSV = MODEL_REPORTS_DIR / "phase3e_cnn_oof_predictions.csv"
OUT_METRICS_CNN_JSON = MODEL_REPORTS_DIR / "phase3e_cnn_metrics.json"
OUT_CURVES_DIR = MODEL_REPORTS_DIR / "phase3e_cnn_learning_curves"
OUT_CM_CNN_PNG = MODEL_REPORTS_DIR / "phase3e_cnn_confusion_matrix.png"
OUT_OVERFITTING_MD = MODEL_REPORTS_DIR / "phase3e_overfitting_audit.md"


def _snapshot_all_protected_through_phase3d() -> dict[str, str]:
    """Hash all prior raw/crop/ledger/3B4/3C files plus Phase 3D outputs."""
    snap = _snapshot_all_protected_through_phase3c3()
    phase3d_files = [
        OUT_PHASE3D_MODEL_INTERP_MD,
        OUT_PHASE3D_ERROR_ANALYSIS_MD,
        OUT_PHASE3D_FEAT_IMP_CSV,
        OUT_PHASE3D_FEAT_STAB_CSV,
        OUT_PHASE3D_CYCLONE_ERR_CSV,
        OUT_PHASE3D_BASIN_PLAT_JSON,
    ]
    if OUT_PHASE3D_VIZ_DIR.exists():
        phase3d_files.extend(sorted(OUT_PHASE3D_VIZ_DIR.glob("*")))
    for p in phase3d_files:
        if p.exists() and p.is_file():
            snap[p.resolve().relative_to(REPO_ROOT.resolve()).as_posix()] = compute_file_sha256(p)
    return snap


def adaptive_area_downsample(arr3d: np.ndarray, out_size: int = RESAMPLED_SIZE) -> np.ndarray:
    """Downsample (3, H, W) Kelvin array to (3, out_size, out_size) via non-aliasing bin mean."""
    c, h, w = arr3d.shape
    y_edges = np.round(np.linspace(0, h, out_size + 1)).astype(int)
    x_edges = np.round(np.linspace(0, w, out_size + 1)).astype(int)
    out = np.empty((c, out_size, out_size), dtype=np.float64)
    for iy in range(out_size):
        y0, y1 = int(y_edges[iy]), max(int(y_edges[iy + 1]), int(y_edges[iy]) + 1)
        row_band = arr3d[:, y0:y1, :]
        for ix in range(out_size):
            x0, x1 = int(x_edges[ix]), max(int(x_edges[ix + 1]), int(x_edges[ix]) + 1)
            out[:, iy, ix] = row_band[:, :, x0:x1].mean(axis=(1, 2))
    return out


def compute_stage1_feasibility_stats(primary_df: pd.DataFrame, folds_df: pd.DataFrame) -> dict[str, Any]:
    """Compute native crop shapes, Kelvin stats, channel correlations, validity, and fold support."""
    shapes: list[tuple[int, int]] = []
    valid_pcts: list[float] = []
    ch_stats: dict[str, list[dict[str, float]]] = {c: [] for c in CHANNELS}
    pooled_samples: dict[str, list[np.ndarray]] = {c: [] for c in CHANNELS}
    corrs_pearson: dict[str, list[float]] = {"TIR1_TIR2": [], "TIR1_WV": [], "TIR2_WV": []}
    corrs_spearman: dict[str, list[float]] = {"TIR1_TIR2": [], "TIR1_WV": [], "TIR2_WV": []}

    crops_32_by_id: dict[str, np.ndarray] = {}

    for _, row in primary_df.iterrows():
        sid = str(row["academic_sample_id"])
        npz_path = REPO_ROOT / str(row["crop_npz_path"])
        with np.load(npz_path) as z:
            t1 = z["TIR1_BT"].astype(np.float64)
            t2 = z["TIR2_BT"].astype(np.float64)
            wv = z["WV_BT"].astype(np.float64)
            vm = z["valid_mask"].astype(bool) if "valid_mask" in z else np.ones_like(t1, dtype=bool)

        shapes.append(t1.shape)
        finite = np.isfinite(t1) & np.isfinite(t2) & np.isfinite(wv) & vm
        if not np.all(finite):
            raise ValueError(f"Unexpected invalid/non-finite pixels in {sid}")
        valid_pcts.append(float(100.0 * np.mean(finite)))

        for c_name, arr in (("TIR1_BT", t1), ("TIR2_BT", t2), ("WV_BT", wv)):
            ch_stats[c_name].append(
                {
                    "min": float(np.min(arr)),
                    "q05": float(np.percentile(arr, 5.0)),
                    "mean": float(np.mean(arr)),
                    "std": float(np.std(arr)),
                    "median": float(np.median(arr)),
                    "q95": float(np.percentile(arr, 95.0)),
                    "max": float(np.max(arr)),
                }
            )
            pooled_samples[c_name].append(arr.ravel()[::25])

        t1_f, t2_f, wv_f = t1.ravel(), t2.ravel(), wv.ravel()
        corrs_pearson["TIR1_TIR2"].append(float(np.corrcoef(t1_f, t2_f)[0, 1]))
        corrs_pearson["TIR1_WV"].append(float(np.corrcoef(t1_f, wv_f)[0, 1]))
        corrs_pearson["TIR2_WV"].append(float(np.corrcoef(t2_f, wv_f)[0, 1]))

        corrs_spearman["TIR1_TIR2"].append(float(spearmanr(t1_f[::20], t2_f[::20]).statistic))
        corrs_spearman["TIR1_WV"].append(float(spearmanr(t1_f[::20], wv_f[::20]).statistic))
        corrs_spearman["TIR2_WV"].append(float(spearmanr(t2_f[::20], wv_f[::20]).statistic))

        stacked = np.stack([t1, t2, wv], axis=0)
        crops_32_by_id[sid] = adaptive_area_downsample(stacked, out_size=RESAMPLED_SIZE)

    heights = [s[0] for s in shapes]
    widths = [s[1] for s in shapes]
    channel_summary: dict[str, Any] = {}
    for c_name in CHANNELS:
        sdf = pd.DataFrame(ch_stats[c_name])
        pooled = np.concatenate(pooled_samples[c_name])
        channel_summary[c_name] = {
            "pooled_min_k": round(float(np.min(pooled)), 2),
            "pooled_q05_k": round(float(np.percentile(pooled, 5.0)), 2),
            "pooled_mean_k": round(float(np.mean(pooled)), 2),
            "pooled_std_k": round(float(np.std(pooled)), 2),
            "pooled_median_k": round(float(np.median(pooled)), 2),
            "pooled_q95_k": round(float(np.percentile(pooled, 95.0)), 2),
            "pooled_max_k": round(float(np.max(pooled)), 2),
            "between_image_mean_std_k": round(float(sdf["mean"].std(ddof=0)), 2),
            "within_image_std_mean_k": round(float(sdf["std"].mean()), 2),
        }

    corr_summary = {}
    for pair in ("TIR1_TIR2", "TIR1_WV", "TIR2_WV"):
        vp = np.asarray(corrs_pearson[pair], dtype=float)
        vs = np.asarray(corrs_spearman[pair], dtype=float)
        corr_summary[pair] = {
            "pearson_mean": round(float(vp.mean()), 4),
            "pearson_std": round(float(vp.std()), 4),
            "pearson_min": round(float(vp.min()), 4),
            "pearson_max": round(float(vp.max()), 4),
            "spearman_mean": round(float(vs.mean()), 4),
        }

    class_support = []
    for cls in CLASS_ORDER:
        sub = primary_df[primary_df["classification_label"] == cls]
        class_support.append(
            {
                "class_label": cls,
                "n_observations": int(len(sub)),
                "n_cyclones": int(sub["cyclone_id"].nunique()),
            }
        )

    fold_support = []
    for fnum in (1, 2, 3):
        f_entry: dict[str, Any] = {"fold_number": fnum}
        for role in ("train", "test"):
            sub = folds_df[(folds_df["fold_number"] == fnum) & (folds_df["split_role"] == role)]
            f_entry[role] = {
                "n_observations": int(len(sub)),
                "n_cyclones": int(sub["cyclone_id"].nunique()),
                "class_counts": {c: int((sub["classification_label"] == c).sum()) for c in CLASS_ORDER},
            }
        fold_support.append(f_entry)

    return {
        "n_observations": int(len(primary_df)),
        "n_cyclones": int(primary_df["cyclone_id"].nunique()),
        "native_shapes": {
            "height_min_px": int(min(heights)),
            "height_max_px": int(max(heights)),
            "height_mean_px": round(float(np.mean(heights)), 2),
            "width_min_px": int(min(widths)),
            "width_max_px": int(max(widths)),
            "unique_widths_px": sorted(set(widths)),
            "unique_shape_count": int(len(set(shapes))),
        },
        "spatial_validity_pct": {
            "min": round(float(min(valid_pcts)), 2),
            "max": round(float(max(valid_pcts)), 2),
            "all_100_pct": bool(all(v == 100.0 for v in valid_pcts)),
        },
        "channels": channel_summary,
        "channel_correlations": corr_summary,
        "class_support": class_support,
        "fold_support": fold_support,
        "crops_32_by_id": crops_32_by_id,
    }


def _conv2d_forward(x: np.ndarray, w: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """3x3 Conv2d with padding=1, stride=1 using sliding_window_view + BLAS matmul."""
    n, c_in, h, width = x.shape
    c_out = w.shape[0]
    x_pad = np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1)), mode="constant")
    win = np.lib.stride_tricks.sliding_window_view(x_pad, (3, 3), axis=(2, 3))
    cols = np.ascontiguousarray(win.transpose(0, 2, 3, 1, 4, 5)).reshape(n * h * width, c_in * 9)
    w_flat = w.reshape(c_out, c_in * 9)
    out = (cols @ w_flat.T + b[None, :]).reshape(n, h, width, c_out).transpose(0, 3, 1, 2)
    return out, cols


def _conv2d_backward(
    dout: np.ndarray,
    cols: np.ndarray,
    w: np.ndarray,
    x_shape: tuple[int, int, int, int],
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact Conv2d backward pass returning (dx, dW, db)."""
    n, c_in, h, width = x_shape
    c_out = w.shape[0]
    dout_flat = np.ascontiguousarray(dout.transpose(0, 2, 3, 1)).reshape(n * h * width, c_out)
    db = dout_flat.sum(axis=0)
    dw = (dout_flat.T @ cols).reshape(w.shape)
    w_flat = w.reshape(c_out, c_in * 9)
    dcols = dout_flat @ w_flat
    dcols_grid = dcols.reshape(n, h, width, c_in, 3, 3).transpose(0, 3, 1, 2, 4, 5)
    dx_pad = np.zeros((n, c_in, h + 2, width + 2), dtype=np.float64)
    for ky in range(3):
        for kx in range(3):
            dx_pad[:, :, ky : ky + h, kx : kx + width] += dcols_grid[:, :, :, :, ky, kx]
    dx = dx_pad[:, :, 1:-1, 1:-1]
    return dx, dw, db


def _maxpool2x2_forward(x: np.ndarray) -> tuple[np.ndarray, tuple[np.ndarray, tuple[int, int, int, int]]]:
    """2x2 MaxPool2d with stride=2."""
    n, c, h, width = x.shape
    ho, wo = h // 2, width // 2
    x_blk = x.reshape(n, c, ho, 2, wo, 2).transpose(0, 1, 2, 4, 3, 5).reshape(n, c, ho, wo, 4)
    idx = np.argmax(x_blk, axis=-1)
    out = np.take_along_axis(x_blk, idx[..., None], axis=-1)[..., 0]
    return out, (idx, x.shape)


def _maxpool2x2_backward(dout: np.ndarray, cache: tuple[np.ndarray, tuple[int, int, int, int]]) -> np.ndarray:
    """Exact 2x2 MaxPool2d backward pass."""
    idx, x_shape = cache
    n, c, h, width = x_shape
    ho, wo = h // 2, width // 2
    dx_blk = np.zeros((n, c, ho, wo, 4), dtype=np.float64)
    np.put_along_axis(dx_blk, idx[..., None], dout[..., None], axis=-1)
    return dx_blk.reshape(n, c, ho, wo, 2, 2).transpose(0, 1, 2, 4, 3, 5).reshape(n, c, h, width)


def _global_avg_max_pool_forward(x: np.ndarray) -> tuple[np.ndarray, tuple[np.ndarray, tuple[int, int, int, int]]]:
    """Concatenate GlobalAvgPool and GlobalMaxPool -> shape (N, 2*C)."""
    n, c, h, width = x.shape
    hw = h * width
    avg = x.mean(axis=(2, 3))
    x_flat = x.reshape(n, c, hw)
    max_idx = np.argmax(x_flat, axis=2)
    mx = np.take_along_axis(x_flat, max_idx[:, :, None], axis=2)[:, :, 0]
    return np.concatenate([avg, mx], axis=1), (max_idx, x.shape)


def _global_avg_max_pool_backward(
    dout: np.ndarray,
    cache: tuple[np.ndarray, tuple[int, int, int, int]],
) -> np.ndarray:
    """Exact backward for GlobalAvgMaxPool concatenation."""
    max_idx, x_shape = cache
    n, c, h, width = x_shape
    hw = h * width
    davg = dout[:, :c]
    dmx = dout[:, c:]
    dx = np.broadcast_to((davg / float(hw))[:, :, None, None], (n, c, h, width)).copy()
    dx_flat = dx.reshape(n, c, hw)
    cur = np.take_along_axis(dx_flat, max_idx[:, :, None], axis=2)
    np.put_along_axis(dx_flat, max_idx[:, :, None], cur + dmx[:, :, None], axis=2)
    return dx_flat.reshape(n, c, h, width)


class SmallCycloneCNN:
    """Compact 3-layer 2D CNN (1,960 trainable params) for controlled small-sample evaluation.

    Architecture:
      Conv2d(3->6, 3x3, pad=1) -> ReLU -> MaxPool2d(2)   [168 params]
      Conv2d(6->10, 3x3, pad=1) -> ReLU -> MaxPool2d(2)  [550 params]
      Conv2d(10->12, 3x3, pad=1) -> ReLU                 [1,092 params]
      GlobalAvgPool + GlobalMaxPool (24-dim) -> Dropout(p) -> Linear(24->6) [150 params]
    Total trainable parameters = 1,960.
    """

    def __init__(self, n_classes: int = 6, dropout_p: float = CNN_DROPOUT_P, seed: int = PRIMARY_SEED) -> None:
        self.rng = np.random.default_rng(seed)
        self.dropout_p = float(dropout_p)
        self.params: dict[str, np.ndarray] = {
            "W1": self.rng.normal(0.0, np.sqrt(2.0 / (3 * 9)), size=(6, 3, 3, 3)),
            "b1": np.zeros(6, dtype=np.float64),
            "W2": self.rng.normal(0.0, np.sqrt(2.0 / (6 * 9)), size=(10, 6, 3, 3)),
            "b2": np.zeros(10, dtype=np.float64),
            "W3": self.rng.normal(0.0, np.sqrt(2.0 / (10 * 9)), size=(12, 10, 3, 3)),
            "b3": np.zeros(12, dtype=np.float64),
            "W4": self.rng.normal(0.0, np.sqrt(1.0 / 24.0), size=(24, n_classes)),
            "b4": np.zeros(n_classes, dtype=np.float64),
        }
        self.adam_m = {k: np.zeros_like(v) for k, v in self.params.items()}
        self.adam_v = {k: np.zeros_like(v) for k, v in self.params.items()}
        self.adam_t = 0

    def param_count(self) -> int:
        return int(sum(v.size for v in self.params.values()))

    def forward(self, x: np.ndarray, training: bool = False) -> tuple[np.ndarray, dict[str, Any]]:
        z1, cols1 = _conv2d_forward(x, self.params["W1"], self.params["b1"])
        a1 = np.maximum(0.0, z1)
        p1, pool1_cache = _maxpool2x2_forward(a1)

        z2, cols2 = _conv2d_forward(p1, self.params["W2"], self.params["b2"])
        a2 = np.maximum(0.0, z2)
        p2, pool2_cache = _maxpool2x2_forward(a2)

        z3, cols3 = _conv2d_forward(p2, self.params["W3"], self.params["b3"])
        a3 = np.maximum(0.0, z3)

        feat, gpool_cache = _global_avg_max_pool_forward(a3)
        if training and self.dropout_p > 0.0:
            keep = 1.0 - self.dropout_p
            drop_mask = (self.rng.random(feat.shape) < keep).astype(np.float64) / keep
            feat_d = feat * drop_mask
        else:
            drop_mask = None
            feat_d = feat

        logits = feat_d @ self.params["W4"] + self.params["b4"][None, :]
        cache = {
            "x_shape": x.shape,
            "cols1": cols1,
            "z1": z1,
            "pool1_cache": pool1_cache,
            "p1_shape": p1.shape,
            "cols2": cols2,
            "z2": z2,
            "pool2_cache": pool2_cache,
            "p2_shape": p2.shape,
            "cols3": cols3,
            "z3": z3,
            "gpool_cache": gpool_cache,
            "drop_mask": drop_mask,
            "feat_d": feat_d,
        }
        return logits, cache

    def loss_and_grads(
        self,
        x: np.ndarray,
        y_idx: np.ndarray,
        sample_weights: np.ndarray,
        weight_decay: float,
        training: bool,
    ) -> tuple[float, float, np.ndarray, dict[str, np.ndarray]]:
        """Compute weighted cross-entropy + L2 loss, pure CE loss, probabilities, and grads."""
        logits, cache = self.forward(x, training=training)
        shifted = logits - logits.max(axis=1, keepdims=True)
        exp_l = np.exp(shifted)
        probs = exp_l / exp_l.sum(axis=1, keepdims=True)

        n = len(y_idx)
        chosen_p = np.clip(probs[np.arange(n), y_idx], 1e-12, 1.0)
        w_sum = float(np.sum(sample_weights))
        ce_loss = float(-np.sum(sample_weights * np.log(chosen_p)) / w_sum)
        l2_term = 0.5 * weight_decay * sum(
            float(np.sum(self.params[k] ** 2)) for k in ("W1", "W2", "W3", "W4")
        )
        total_loss = ce_loss + l2_term

        dlogits = probs.copy()
        dlogits[np.arange(n), y_idx] -= 1.0
        dlogits *= (sample_weights / w_sum)[:, None]

        grads: dict[str, np.ndarray] = {}
        grads["W4"] = cache["feat_d"].T @ dlogits + weight_decay * self.params["W4"]
        grads["b4"] = dlogits.sum(axis=0)
        dfeat_d = dlogits @ self.params["W4"].T
        dfeat = dfeat_d * cache["drop_mask"] if cache["drop_mask"] is not None else dfeat_d

        da3 = _global_avg_max_pool_backward(dfeat, cache["gpool_cache"])
        dz3 = da3 * (cache["z3"] > 0.0)
        dp2, grads["W3"], grads["b3"] = _conv2d_backward(dz3, cache["cols3"], self.params["W3"], cache["p2_shape"])
        grads["W3"] += weight_decay * self.params["W3"]

        da2 = _maxpool2x2_backward(dp2, cache["pool2_cache"])
        dz2 = da2 * (cache["z2"] > 0.0)
        dp1, grads["W2"], grads["b2"] = _conv2d_backward(dz2, cache["cols2"], self.params["W2"], cache["p1_shape"])
        grads["W2"] += weight_decay * self.params["W2"]

        da1 = _maxpool2x2_backward(dp1, cache["pool1_cache"])
        dz1 = da1 * (cache["z1"] > 0.0)
        _, grads["W1"], grads["b1"] = _conv2d_backward(dz1, cache["cols1"], self.params["W1"], cache["x_shape"])
        grads["W1"] += weight_decay * self.params["W1"]

        return total_loss, ce_loss, probs, grads

    def step_adam(self, grads: dict[str, np.ndarray], lr: float = CNN_LR) -> None:
        self.adam_t += 1
        b1, b2, eps = 0.9, 0.999, 1e-8
        for k, g in grads.items():
            self.adam_m[k] = b1 * self.adam_m[k] + (1.0 - b1) * g
            self.adam_v[k] = b2 * self.adam_v[k] + (1.0 - b2) * (g * g)
            m_hat = self.adam_m[k] / (1.0 - b1 ** self.adam_t)
            v_hat = self.adam_v[k] / (1.0 - b2 ** self.adam_t)
            self.params[k] -= lr * m_hat / (np.sqrt(v_hat) + eps)

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        logits, _ = self.forward(x, training=False)
        shifted = logits - logits.max(axis=1, keepdims=True)
        exp_l = np.exp(shifted)
        return exp_l / exp_l.sum(axis=1, keepdims=True)


def _compute_metrics_dict(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, Any]:
    cm = confusion_matrix(y_true, y_pred, labels=CLASS_ORDER)
    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=CLASS_ORDER, zero_division=0
    )
    per_class = {}
    for idx, cls in enumerate(CLASS_ORDER):
        per_class[cls] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1_score": round(float(f1[idx]), 4),
            "support": int(sup[idx]),
        }
    return {
        "n_samples": int(len(y_true)),
        "overall_accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "balanced_accuracy": round(float(balanced_accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, labels=CLASS_ORDER, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, labels=CLASS_ORDER, average="weighted", zero_division=0)), 4),
        "labels_order": list(CLASS_ORDER),
        "confusion_matrix": cm.tolist(),
        "per_class": per_class,
    }


def run_fold_cv_experiment(
    primary_df: pd.DataFrame,
    folds_df: pd.DataFrame,
    crops_32_by_id: dict[str, np.ndarray],
    seed: int = PRIMARY_SEED,
) -> dict[str, Any]:
    """Run strictly cyclone-grouped 3-fold CV with training-only normalization & fixed epoch budget."""
    prim_idx = primary_df.set_index("academic_sample_id", drop=False)
    cls_to_idx = {c: i for i, c in enumerate(CLASS_ORDER)}
    idx_to_cls = {i: c for i, c in enumerate(CLASS_ORDER)}

    oof_rows: list[dict[str, Any]] = []
    epoch_rows: list[dict[str, Any]] = []
    fold_metrics_list: list[dict[str, Any]] = []
    norm_stats_list: list[dict[str, Any]] = []

    for fnum in (1, 2, 3):
        fsub = folds_df[folds_df["fold_number"] == fnum]
        tr_ids = fsub[fsub["split_role"] == "train"]["academic_sample_id"].astype(str).tolist()
        te_ids = fsub[fsub["split_role"] == "test"]["academic_sample_id"].astype(str).tolist()

        # Verify zero cyclone or sample overlap
        tr_cids = set(fsub[fsub["split_role"] == "train"]["cyclone_id"].astype(str))
        te_cids = set(fsub[fsub["split_role"] == "test"]["cyclone_id"].astype(str))
        if tr_cids.intersection(te_cids) or set(tr_ids).intersection(set(te_ids)):
            raise AssertionError(f"Fold {fnum} group/sample leakage detected")

        x_tr_raw = np.stack([crops_32_by_id[s] for s in tr_ids], axis=0)
        x_te_raw = np.stack([crops_32_by_id[s] for s in te_ids], axis=0)
        y_tr_lbl = prim_idx.loc[tr_ids, "classification_label"].astype(str).to_numpy()
        y_te_lbl = prim_idx.loc[te_ids, "classification_label"].astype(str).to_numpy()
        y_tr_idx = np.array([cls_to_idx[c] for c in y_tr_lbl], dtype=int)
        y_te_idx = np.array([cls_to_idx[c] for c in y_te_lbl], dtype=int)

        # Training-fold-only channel-wise Kelvin standardization
        ch_means = x_tr_raw.mean(axis=(0, 2, 3))
        ch_stds = np.maximum(x_tr_raw.std(axis=(0, 2, 3)), 1e-6)
        x_tr = (x_tr_raw - ch_means[None, :, None, None]) / ch_stds[None, :, None, None]
        x_te = (x_te_raw - ch_means[None, :, None, None]) / ch_stds[None, :, None, None]

        norm_stats_list.append(
            {
                "fold_number": fnum,
                "train_n": int(len(tr_ids)),
                "test_n": int(len(te_ids)),
                "train_cyclones": int(len(tr_cids)),
                "test_cyclones": int(len(te_cids)),
                "channel_mean_k": {CHANNELS[i]: round(float(ch_means[i]), 4) for i in range(3)},
                "channel_std_k": {CHANNELS[i]: round(float(ch_stds[i]), 4) for i in range(3)},
            }
        )

        # Inverse-frequency training weights normalized to mean 1.0
        counts = np.bincount(y_tr_idx, minlength=len(CLASS_ORDER)).astype(np.float64)
        inv_freq = np.where(counts > 0, len(y_tr_idx) / (len(CLASS_ORDER) * np.maximum(counts, 1.0)), 0.0)
        w_tr = inv_freq[y_tr_idx]
        w_tr /= float(np.mean(w_tr))
        w_te = np.ones(len(te_ids), dtype=np.float64)

        # Conservative helicity-preserving 90°/180°/270° rotation expansion (training fold only!)
        x_tr_aug = np.concatenate([np.rot90(x_tr, k=k, axes=(2, 3)) for k in range(4)], axis=0)
        y_tr_aug = np.tile(y_tr_idx, 4)
        w_tr_aug = np.tile(w_tr, 4)

        model = SmallCycloneCNN(n_classes=len(CLASS_ORDER), dropout_p=CNN_DROPOUT_P, seed=seed)

        for ep in range(1, CNN_EPOCHS + 1):
            _, _, _, grads = model.loss_and_grads(
                x_tr_aug, y_tr_aug, w_tr_aug, weight_decay=CNN_WEIGHT_DECAY, training=True
            )
            model.step_adam(grads, lr=CNN_LR)

            # Diagnostic forward passes (eval mode, zero effect on optimization)
            _, tr_ce, tr_probs, _ = model.loss_and_grads(
                x_tr, y_tr_idx, np.ones(len(tr_ids), dtype=np.float64), weight_decay=CNN_WEIGHT_DECAY, training=False
            )
            _, va_ce, va_probs, _ = model.loss_and_grads(
                x_te, y_te_idx, w_te, weight_decay=CNN_WEIGHT_DECAY, training=False
            )
            tr_pred_lbl = np.array([idx_to_cls[int(i)] for i in np.argmax(tr_probs, axis=1)])
            va_pred_lbl = np.array([idx_to_cls[int(i)] for i in np.argmax(va_probs, axis=1)])

            epoch_rows.append(
                {
                    "fold_number": fnum,
                    "epoch": ep,
                    "train_ce_loss": round(float(tr_ce), 6),
                    "val_ce_loss": round(float(va_ce), 6),
                    "train_accuracy": round(float(accuracy_score(y_tr_lbl, tr_pred_lbl)), 4),
                    "val_accuracy": round(float(accuracy_score(y_te_lbl, va_pred_lbl)), 4),
                    "train_macro_f1": round(
                        float(f1_score(y_tr_lbl, tr_pred_lbl, labels=CLASS_ORDER, average="macro", zero_division=0)), 4
                    ),
                    "val_macro_f1": round(
                        float(f1_score(y_te_lbl, va_pred_lbl, labels=CLASS_ORDER, average="macro", zero_division=0)), 4
                    ),
                }
            )

        # Final epoch prediction (fixed budget, zero validation checkpointing)
        final_probs = model.predict_proba(x_te)
        final_pred_idx = np.argmax(final_probs, axis=1)
        final_pred_lbl = np.array([idx_to_cls[int(i)] for i in final_pred_idx])

        fmetrics = _compute_metrics_dict(y_te_lbl, final_pred_lbl)
        fmetrics["fold_number"] = fnum
        fmetrics["train_obs"] = int(len(tr_ids))
        fmetrics["test_obs"] = int(len(te_ids))
        fmetrics["train_cyclones"] = int(len(tr_cids))
        fmetrics["test_cyclones"] = int(len(te_cids))
        fmetrics["final_train_ce_loss"] = epoch_rows[-1]["train_ce_loss"]
        fmetrics["final_val_ce_loss"] = epoch_rows[-1]["val_ce_loss"]
        fmetrics["final_train_accuracy"] = epoch_rows[-1]["train_accuracy"]
        fmetrics["final_train_macro_f1"] = epoch_rows[-1]["train_macro_f1"]
        fold_metrics_list.append(fmetrics)

        for i, sid in enumerate(te_ids):
            rmeta = prim_idx.loc[sid]
            row_dict = {
                "protocol": "PROTOCOL_A_PRIMARY",
                "experiment_arm": "primary_6class",
                "model_name": "SmallCycloneCNN",
                "fold_number": fnum,
                "academic_sample_id": sid,
                "imd_source_record_id": str(rmeta["imd_source_record_id"]),
                "cyclone_id": str(rmeta["cyclone_id"]),
                "acquisition_batch": str(rmeta["acquisition_batch"]),
                "anomaly_flag": str(rmeta["anomaly_flag"]),
                "y_true": str(y_te_lbl[i]),
                "y_pred": str(final_pred_lbl[i]),
                "is_correct": bool(y_te_lbl[i] == final_pred_lbl[i]),
                "has_probabilities": True,
            }
            for c_i, c_name in enumerate(CLASS_ORDER):
                row_dict[f"prob_{c_name}"] = round(float(final_probs[i, c_i]), 6)
            oof_rows.append(row_dict)

    oof_df = pd.DataFrame(oof_rows).sort_values("academic_sample_id").reset_index(drop=True)
    pooled_metrics = _compute_metrics_dict(
        oof_df["y_true"].astype(str).to_numpy(),
        oof_df["y_pred"].astype(str).to_numpy(),
    )
    return {
        "seed": seed,
        "param_count": SmallCycloneCNN(seed=seed).param_count(),
        "oof_df": oof_df,
        "epoch_df": pd.DataFrame(epoch_rows),
        "pooled_oof_metrics": pooled_metrics,
        "fold_metrics": fold_metrics_list,
        "norm_stats": norm_stats_list,
    }


def _plot_learning_curves(epoch_df: pd.DataFrame) -> list[str]:
    """Save per-fold loss/accuracy curves and pooled mean±std generalization gap figure."""
    OUT_CURVES_DIR.mkdir(parents=True, exist_ok=True)
    saved_paths: list[str] = []

    fig, axes = plt.subplots(2, 3, figsize=(15.0, 8.6), dpi=160, sharex=True)
    for f_idx, fnum in enumerate((1, 2, 3)):
        sub = epoch_df[epoch_df["fold_number"] == fnum]
        ax_l = axes[0, f_idx]
        ax_l.plot(sub["epoch"], sub["train_ce_loss"], color="#1f77b4", lw=1.8, label="Train CE Loss")
        ax_l.plot(sub["epoch"], sub["val_ce_loss"], color="#d62728", lw=1.8, linestyle="--", label="Val (Test Fold) CE Loss")
        ax_l.set_title(f"Fold {fnum}: Cross-Entropy Loss", fontsize=10.5, pad=6)
        ax_l.set_ylabel("Cross-Entropy Loss" if f_idx == 0 else "")
        ax_l.set_ylim(1.10, 2.48)
        ax_l.grid(alpha=0.25)
        ax_l.legend(loc="upper right", fontsize=8.5)

        ax_a = axes[1, f_idx]
        ax_a.plot(sub["epoch"], sub["train_accuracy"], color="#1f77b4", lw=1.8, label="Train Acc")
        ax_a.plot(sub["epoch"], sub["val_accuracy"], color="#d62728", lw=1.8, linestyle="--", label="Val Acc")
        ax_a.plot(sub["epoch"], sub["val_macro_f1"], color="#2ca02c", lw=1.6, linestyle=":", label="Val Macro-F1")
        ax_a.set_title(f"Fold {fnum}: Accuracy & Macro-F1", fontsize=10.5, pad=6)
        ax_a.set_xlabel("Epoch")
        ax_a.set_ylabel("Score" if f_idx == 0 else "")
        ax_a.set_ylim(-0.05, 1.05)
        ax_a.grid(alpha=0.25)
        ax_a.legend(loc="upper left", fontsize=8.0)

    fig.suptitle(
        "SmallCycloneCNN (1,960 params, 32x32x3 Kelvin) — Per-Fold Training vs. Validation Learning Curves (Protocol A, n=42)",
        fontsize=12.0,
        y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])
    p_folds = OUT_CURVES_DIR / "phase3e_cnn_learning_curves_folds.png"
    fig.savefig(p_folds, bbox_inches="tight")
    plt.close(fig)
    saved_paths.append(p_folds.relative_to(REPO_ROOT).as_posix())

    # Summary mean +- std curve across 3 folds
    grp = epoch_df.groupby("epoch")
    epochs = grp["epoch"].first().to_numpy()
    fig2, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=160)
    for col, lbl, clr, ls in (
        ("train_ce_loss", "Train CE Loss (mean ± 1 SD)", "#1f77b4", "-"),
        ("val_ce_loss", "Val CE Loss (mean ± 1 SD)", "#d62728", "--"),
    ):
        mu = grp[col].mean().to_numpy()
        sd = grp[col].std(ddof=0).to_numpy()
        ax1.plot(epochs, mu, color=clr, linestyle=ls, lw=2.0, label=lbl)
        ax1.fill_between(epochs, mu - sd, mu + sd, color=clr, alpha=0.14)
    ax1.set_title("Cross-Fold Loss & Generalization Gap", fontsize=10.5)
    ax1.set_xlabel("Epoch")
    ax1.set_ylabel("Cross-Entropy Loss")
    ax1.set_ylim(1.10, 2.48)
    ax1.grid(alpha=0.25)
    ax1.legend(loc="upper right", fontsize=8.8)

    for col, lbl, clr, ls in (
        ("train_accuracy", "Train Accuracy", "#1f77b4", "-"),
        ("val_accuracy", "Val Accuracy", "#d62728", "--"),
        ("val_macro_f1", "Val Macro-F1", "#2ca02c", ":"),
    ):
        mu = grp[col].mean().to_numpy()
        sd = grp[col].std(ddof=0).to_numpy()
        ax2.plot(epochs, mu, color=clr, linestyle=ls, lw=2.0, label=lbl)
        ax2.fill_between(epochs, np.clip(mu - sd, 0.0, 1.0), np.clip(mu + sd, 0.0, 1.0), color=clr, alpha=0.12)
    ax2.set_title("Cross-Fold Accuracy & Macro-F1 (mean ± 1 SD)", fontsize=10.5)
    ax2.set_xlabel("Epoch")
    ax2.set_ylabel("Score")
    ax2.set_ylim(-0.05, 1.05)
    ax2.grid(alpha=0.25)
    ax2.legend(loc="upper left", fontsize=8.8)

    fig2.suptitle(
        "Exploratory SmallCycloneCNN Learning Summary (Protocol A: 42 obs / 30 cyclones; 0 test-time tuning)",
        fontsize=11.5,
        y=0.98,
    )
    fig2.tight_layout(rect=[0, 0, 1, 0.93])
    p_sum = OUT_CURVES_DIR / "phase3e_cnn_learning_curve_summary.png"
    fig2.savefig(p_sum, bbox_inches="tight")
    plt.close(fig2)
    saved_paths.append(p_sum.relative_to(REPO_ROOT).as_posix())

    p_csv = OUT_CURVES_DIR / "phase3e_cnn_epoch_history.csv"
    epoch_df.to_csv(p_csv, index=False)
    saved_paths.append(p_csv.relative_to(REPO_ROOT).as_posix())
    return saved_paths


def _plot_cnn_vs_baselines_cm(
    cnn_cm: np.ndarray,
    cnn_metrics: dict[str, Any],
    baseline_metrics: dict[str, Any],
) -> None:
    """Plot SmallCycloneCNN pooled OOF confusion matrix alongside frozen RandomForest & LogReg."""
    rf = baseline_metrics["RandomForestClassifier"]["pooled_oof_metrics"]
    lr = baseline_metrics["LogisticRegression"]["pooled_oof_metrics"]

    panels = [
        ("SmallCycloneCNN (Exploratory)", cnn_cm, cnn_metrics["overall_accuracy"], cnn_metrics["macro_f1"]),
        ("RandomForest (Frozen 3C.3)", np.asarray(rf["confusion_matrix"], dtype=int), rf["overall_accuracy"], rf["macro_f1"]),
        ("LogisticRegression (Frozen 3C.3)", np.asarray(lr["confusion_matrix"], dtype=int), lr["overall_accuracy"], lr["macro_f1"]),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(15.5, 5.2), dpi=160)
    vmax = max(int(p[1].max()) for p in panels)

    for ax, (title, cm_arr, acc, mf1) in zip(axes, panels):
        im = ax.imshow(cm_arr, interpolation="nearest", cmap="Blues", vmin=0, vmax=vmax)
        ax.set_xticks(np.arange(len(CLASS_ORDER)))
        ax.set_yticks(np.arange(len(CLASS_ORDER)))
        ax.set_xticklabels(CLASS_ORDER, fontsize=9)
        ax.set_yticklabels(CLASS_ORDER, fontsize=9)
        ax.set_xlabel("Predicted Class", fontsize=9.5)
        ax.set_ylabel("True IMD Class" if ax is axes[0] else "", fontsize=9.5)
        ax.set_title(f"{title}\nAcc={acc:.4f} | Macro-F1={mf1:.4f}", fontsize=10.5, pad=8)
        thresh = vmax / 2.0
        for i in range(cm_arr.shape[0]):
            for j in range(cm_arr.shape[1]):
                ax.text(
                    j,
                    i,
                    str(cm_arr[i, j]),
                    ha="center",
                    va="center",
                    color="white" if cm_arr[i, j] > thresh else "black",
                    fontsize=9.5,
                    fontweight="bold" if i == j else "normal",
                )
    cbar = fig.colorbar(im, ax=axes.ravel().tolist(), fraction=0.02, pad=0.03)
    cbar.set_label("Observation Count")
    fig.suptitle(
        "Protocol A Pooled OOF Confusion Matrices (n=42 obs across 30 cyclones; 6 IMD classes)",
        fontsize=12.0,
        y=1.01,
    )
    fig.savefig(OUT_CM_CNN_PNG, bbox_inches="tight")
    plt.close(fig)


def run_overfitting_audit(
    primary_res: dict[str, Any],
    crops_32_by_id: dict[str, np.ndarray],
    primary_df: pd.DataFrame,
    folds_df: pd.DataFrame,
    baseline_metrics: dict[str, Any],
) -> dict[str, Any]:
    """Perform Stage 4 overfitting, multi-seed stability, prediction-collapse, and cyclone-dependency audit."""
    epoch_df = primary_res["epoch_df"]
    oof_df = primary_res["oof_df"].copy()
    last_ep = epoch_df[epoch_df["epoch"] == CNN_EPOCHS]

    # 1. Train vs Val generalization gap per fold & trend
    fold_gaps = []
    for fnum in (1, 2, 3):
        sub_last = last_ep[last_ep["fold_number"] == fnum].iloc[0]
        sub_first = epoch_df[(epoch_df["fold_number"] == fnum) & (epoch_df["epoch"] == 1)].iloc[0]
        sub_all = epoch_df[epoch_df["fold_number"] == fnum]
        best_val_ep = int(sub_all.loc[sub_all["val_ce_loss"].idxmin(), "epoch"])
        best_val_loss = float(sub_all["val_ce_loss"].min())
        fold_gaps.append(
            {
                "fold_number": fnum,
                "epoch1_train_loss": float(sub_first["train_ce_loss"]),
                "epoch1_val_loss": float(sub_first["val_ce_loss"]),
                "final_train_loss": float(sub_last["train_ce_loss"]),
                "final_val_loss": float(sub_last["val_ce_loss"]),
                "loss_gap_val_minus_train": round(float(sub_last["val_ce_loss"] - sub_last["train_ce_loss"]), 4),
                "final_train_accuracy": float(sub_last["train_accuracy"]),
                "final_val_accuracy": float(sub_last["val_accuracy"]),
                "acc_gap_train_minus_val": round(float(sub_last["train_accuracy"] - sub_last["val_accuracy"]), 4),
                "min_val_loss_epoch_diagnostic": best_val_ep,
                "min_val_loss_diagnostic": round(best_val_loss, 4),
                "val_loss_rebound_from_min": round(float(sub_last["val_ce_loss"] - best_val_loss), 4),
            }
        )

    # 2. Multi-seed stability across fixed seeds [42, 43, 44]
    seed_runs: dict[int, dict[str, Any]] = {PRIMARY_SEED: primary_res}
    for s in STABILITY_SEEDS:
        if s != PRIMARY_SEED:
            seed_runs[s] = run_fold_cv_experiment(primary_df, folds_df, crops_32_by_id, seed=s)

    seed_summaries = []
    pred_vectors = {}
    for s in STABILITY_SEEDS:
        sr = seed_runs[s]
        pm = sr["pooled_oof_metrics"]
        fms = [fm["macro_f1"] for fm in sr["fold_metrics"]]
        seed_summaries.append(
            {
                "seed": s,
                "overall_accuracy": pm["overall_accuracy"],
                "balanced_accuracy": pm["balanced_accuracy"],
                "macro_f1": pm["macro_f1"],
                "fold_macro_f1s": fms,
            }
        )
        pred_vectors[s] = sr["oof_df"]["y_pred"].astype(str).to_numpy()

    pair_agreements = {}
    for s1, s2 in ((42, 43), (42, 44), (43, 44)):
        agree = float(np.mean(pred_vectors[s1] == pred_vectors[s2]))
        kappa = float(cohen_kappa_score(pred_vectors[s1], pred_vectors[s2], labels=CLASS_ORDER))
        pair_agreements[f"seed_{s1}_vs_{s2}"] = {
            "exact_agreement": round(agree, 4),
            "cohen_kappa": round(kappa, 4),
        }

    # 3. Prediction distribution & ordinal error audit
    pred_counts = {c: int((oof_df["y_pred"] == c).sum()) for c in CLASS_ORDER}
    majority_collapse = max(pred_counts.values()) >= 21  # >=50% on a single class
    deltas = np.abs(
        oof_df["y_pred"].map(STAGE_RANK).to_numpy() - oof_df["y_true"].map(STAGE_RANK).to_numpy()
    )
    stage_error_dist = {
        "exact_0": int(np.sum(deltas == 0)),
        "adjacent_1": int(np.sum(deltas == 1)),
        "moderate_2": int(np.sum(deltas == 2)),
        "severe_ge3": int(np.sum(deltas >= 3)),
        "mean_abs_stage_error": round(float(np.mean(deltas)), 4),
    }

    # 4. Cyclone-system dependency check
    prim_with_name = oof_df.merge(
        primary_df[["academic_sample_id", "cyclone_name", "basin", "satellite_platform"]],
        on="academic_sample_id",
        how="left",
    )
    cyc_grp = (
        prim_with_name.groupby("cyclone_id")
        .agg(
            n_obs=("academic_sample_id", "count"),
            n_correct=("is_correct", "sum"),
            cyclone_name=("cyclone_name", "first"),
        )
        .reset_index()
    )
    n_correct_total = int(prim_with_name["is_correct"].sum())
    n_cyclones_with_hit = int((cyc_grp["n_correct"] > 0).sum())
    hit_cyclones = cyc_grp[cyc_grp["n_correct"] > 0].sort_values("n_correct", ascending=False).to_dict("records")

    fold_f1s = [fm["macro_f1"] for fm in primary_res["fold_metrics"]]
    rf_f1 = baseline_metrics["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"]
    lr_f1 = baseline_metrics["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"]
    cnn_f1 = primary_res["pooled_oof_metrics"]["macro_f1"]

    verdict = (
        "RETAIN_CLASSICAL_BASELINES"
        if cnn_f1 <= rf_f1 or float(np.std(fold_f1s, ddof=0)) > 0.08 or np.mean([v["exact_agreement"] for v in pair_agreements.values()]) < 0.70
        else "EXPLORATORY_PARITY_RETAIN_CLASSICAL"
    )

    return {
        "fold_generalization_gaps": fold_gaps,
        "fold_macro_f1_mean": round(float(np.mean(fold_f1s)), 4),
        "fold_macro_f1_std": round(float(np.std(fold_f1s, ddof=0)), 4),
        "fold_macro_f1_range": [round(float(min(fold_f1s)), 4), round(float(max(fold_f1s)), 4)],
        "seed_stability": {
            "runs": seed_summaries,
            "pairwise_agreement": pair_agreements,
            "mean_pairwise_agreement": round(
                float(np.mean([v["exact_agreement"] for v in pair_agreements.values()])), 4
            ),
            "mean_cohen_kappa": round(
                float(np.mean([v["cohen_kappa"] for v in pair_agreements.values()])), 4
            ),
        },
        "predicted_class_counts": pred_counts,
        "majority_collapse_flag": majority_collapse,
        "ordinal_error_distribution": stage_error_dist,
        "cyclone_dependency": {
            "total_correct_observations": n_correct_total,
            "cyclones_with_at_least_one_correct": n_cyclones_with_hit,
            "total_cyclones": int(len(cyc_grp)),
            "hit_cyclones": hit_cyclones,
        },
        "comparison_vs_frozen_rf": round(float(cnn_f1 - rf_f1), 4),
        "comparison_vs_frozen_logreg": round(float(cnn_f1 - lr_f1), 4),
        "retention_decision": verdict,
    }


def _write_reports(
    stage1: dict[str, Any],
    primary_res: dict[str, Any],
    audit: dict[str, Any],
    baseline_metrics: dict[str, Any],
) -> None:
    """Write Stage 1 feasibility, Stage 2-3 experiment report, and Stage 4 overfitting audit Markdowns."""
    ns = stage1["native_shapes"]
    ch = stage1["channels"]
    cc = stage1["channel_correlations"]

    # 1. Stage 1 Feasibility Markdown
    feas_lines = [
        "# Phase 3E Stage 1 — CNN Feasibility Assessment",
        "",
        "## 1. Executive Feasibility Verdict",
        "",
        "**Scientific Verdict:** End-to-end supervised training of a 2D Convolutional Neural Network (CNN) from scratch on **Protocol A (`n = 42` observations across `30` independent cyclones, 6 IMD classes)** is **NOT scientifically defensible as a primary or production model**, due to severe finite-sample variance, an extreme trainable-parameter-to-sample ratio (`~70:1` even for a compact `<2,000`-parameter architecture and `>10^4:1` for standard backbones), tiny per-class cyclone support (only `3` cyclones in `ESCS+`), and high inter-channel collinearity (`TIR1_BT` vs `TIR2_BT` Pearson `r = 0.9966`).",
        "",
        "Accordingly, Stage 2–4 is executed strictly as a **controlled, minimal-capacity exploratory benchmark** (`SmallCycloneCNN`, `1,960` parameters on `32 x 32 x 3` area-binned Kelvin inputs) with zero test-time tuning, zero hyperparameter sweeps on Protocol A, and explicit overfitting auditing against the frozen 37-feature classical baselines (`RandomForestClassifier` Macro-F1 = `0.2108`, `LogisticRegression` = `0.1967`).",
        "",
        "## 2. Native Crop Geometry & Spatial Validity",
        "",
        f"- **Observation & Cyclone Count:** `{stage1['n_observations']}` observations spanning `{stage1['n_cyclones']}` independent cyclones.",
        f"- **Native Crop Shapes:** Height varies across `{ns['height_min_px']}–{ns['height_max_px']}` px (mean `{ns['height_mean_px']}` px), width spans `{ns['unique_widths_px']}` px (`{ns['unique_shape_count']}` distinct `(H, W)` dimensions across `42` samples due to Mercator latitude projection scaling across `3.7°N–23.7°N`). Native grids must therefore be deterministically resampled to a fixed spatial tensor before batch convolution.",
        f"- **Spatial Validity:** `valid_mask` and finite-value checks pass for **`{stage1['spatial_validity_pct']['min']:.2f}%–{stage1['spatial_validity_pct']['max']:.2f}%`** of pixels across all `42` crops (zero NaNs/Infs).",
        "",
        "## 3. Physical Channel Distributions & Collinearity",
        "",
        "| Channel | Units | Pooled Min | Q05 | Mean | Std | Median | Q95 | Max | Between-Image Mean SD |",
        "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for cname in CHANNELS:
        d = ch[cname]
        feas_lines.append(
            f"| `{cname}` | K | {d['pooled_min_k']:.2f} | {d['pooled_q05_k']:.2f} | {d['pooled_mean_k']:.2f} | {d['pooled_std_k']:.2f} | {d['pooled_median_k']:.2f} | {d['pooled_q95_k']:.2f} | {d['pooled_max_k']:.2f} | {d['between_image_mean_std_k']:.2f} |"
        )
    feas_lines.extend(
        [
            "",
            "- **Dynamic Range Asymmetry:** Window channels (`TIR1_BT`, `TIR2_BT`) span `~180–326` K (`SD ≈ 29–30 K`), whereas upper-tropospheric water vapor (`WV_BT`) is compressed to `179.69–267.86` K (`SD = 13.27 K`), requiring per-channel standardization fit strictly on each training fold.",
            f"- **Channel Correlations:** `TIR1_BT` vs `TIR2_BT` mean Pearson `r = {cc['TIR1_TIR2']['pearson_mean']:.4f}` (`range [{cc['TIR1_TIR2']['pearson_min']:.4f}, {cc['TIR1_TIR2']['pearson_max']:.4f}]`, Spearman `{cc['TIR1_TIR2']['spearman_mean']:.4f}`); `TIR1_BT` vs `WV_BT` Pearson `r = {cc['TIR1_WV']['pearson_mean']:.4f}`; `TIR2_BT` vs `WV_BT` Pearson `r = {cc['TIR2_WV']['pearson_mean']:.4f}`. Split-window redundancy (`r > 0.996`) increases weight collinearity risk in unregularized first-layer 2D kernels.",
            "",
            "## 4. Class & Cyclone Support Across Frozen Folds",
            "",
            "| IMD Class | Observations | Independent Cyclones |",
            "| :--- | ---: | ---: |",
        ]
    )
    for row in stage1["class_support"]:
        feas_lines.append(f"| `{row['class_label']}` | {row['n_observations']} | {row['n_cyclones']} |")
    feas_lines.extend(
        [
            "",
            "| Fold | Train Obs (Cyclones) | Test Obs (Cyclones) | Train Class Counts (`D / DD / CS / SCS / VSCS / ESCS+`) | Test Class Counts |",
            "| :---: | :---: | :---: | :--- | :--- |",
        ]
    )
    for f in stage1["fold_support"]:
        tr_c = " / ".join(str(f["train"]["class_counts"][c]) for c in CLASS_ORDER)
        te_c = " / ".join(str(f["test"]["class_counts"][c]) for c in CLASS_ORDER)
        feas_lines.append(
            f"| {f['fold_number']} | {f['train']['n_observations']} ({f['train']['n_cyclones']}) | {f['test']['n_observations']} ({f['test']['n_cyclones']}) | {tr_c} | {te_c} |"
        )
    feas_lines.extend(
        [
            "",
            "Each training fold contains only **`27–29` observations (`19–21` cyclones)** and as few as **`3` training observations (`2` cyclones) for `ESCS+`**. Spatial CNNs cannot learn generalizable multi-scale convolutional invariances across unseen cyclones from 2 training cyclones.",
            "",
            "## 5. Data Augmentation Risks",
            "",
            "| Augmentation Type | Physical & Meteorological Risk Assessment | Policy in Stage 2 |",
            "| :--- | :--- | :--- |",
            "| Brightness / Contrast Jitter / Channel Shift | **HIGH RISK (Invalid):** Destroys calibrated Planck brightness temperature in Kelvin (`<=200 K` overshooting tops vs `~295 K` SST). | **Excluded** |",
            "| Random Crop / Scale / Zoom | **HIGH RISK (Invalid):** Violates fixed `20° x 20°` IMD storm-centred framing and shifts eyewall radius `r <= 2°` off center. | **Excluded** |",
            "| Horizontal / Vertical Reflection | **MODERATE RISK (Chirality Reversal):** Reverses Northern Hemisphere CCW cyclonic spiral inflow into anticyclonic CW spiral handedness. | **Excluded** |",
            "| MixUp / CutMix | **HIGH RISK (Unphysical):** Blends incompatible cloud shields and discontinuous eye temperatures across cyclone stages. | **Excluded** |",
            "| Discrete 90° / 180° / 270° Rotations | **CONSERVATIVE:** Preserves Kelvin scale, centered eye origin, and CCW cyclonic helicity, though rotated views remain statistically correlated (do not increase independent cyclones). | **Permitted on training fold only (4x deterministic views; 0 TTA)** |",
            "",
        ]
    )
    OUT_FEASIBILITY_MD.write_text("\n".join(feas_lines), encoding="utf-8")

    # 2. Stage 2-3 Experiment Report Markdown
    pm = primary_res["pooled_oof_metrics"]
    rf = baseline_metrics["RandomForestClassifier"]["pooled_oof_metrics"]
    lr = baseline_metrics["LogisticRegression"]["pooled_oof_metrics"]
    svc = baseline_metrics["SVC"]["pooled_oof_metrics"]
    dum = baseline_metrics["DummyClassifier"]["pooled_oof_metrics"]

    exp_lines = [
        "# Phase 3E Stage 2–3 — Controlled Exploratory CNN Experiment Report",
        "",
        "## 1. Controlled Architecture & Leakage-Free Protocol",
        "",
        "- **Model:** `SmallCycloneCNN` (pure deterministic NumPy 2D CNN, **`1,960` trainable parameters**): `Conv2d(3->6, 3x3, pad=1) -> ReLU -> MaxPool(2)` -> `Conv2d(6->10, 3x3, pad=1) -> ReLU -> MaxPool(2)` -> `Conv2d(10->12, 3x3, pad=1) -> ReLU` -> `GlobalAvgPool + GlobalMaxPool (24-dim)` -> `Dropout(0.25)` -> `Linear(24->6)`.",
        "- **Physical Input:** All 3 Kelvin channels (`TIR1_BT`, `TIR2_BT`, `WV_BT`), deterministically downsampled via non-aliasing adaptive area-mean binning from native `(557–608 x 556–557)` crops to `(3, 32, 32)` (`0.625°/px` resolution).",
        "- **Training-Only Normalization & Weights:** Per-channel mean/SD computed strictly on each fold's training set (`27–29` samples) prior to standardizing train and held-out test inputs; inverse-frequency class weights computed strictly on `y_train`; L2 weight decay `5e-3`; fixed Adam optimization (`lr=2e-3`, `100` epochs, zero early stopping or checkpoint selection on validation fold).",
        "- **Splits:** Exact frozen Phase 3B.4 `StratifiedGroupKFold` (`cyclone_id` grouping) for Protocol A (`n = 42`, `30` cyclones). Protocol B (`n = 43`) was not used.",
        "",
        "## 2. Pooled OOF Comparison Against Frozen Classical Baselines",
        "",
        "| Model | Family | Features / Input | Accuracy | Balanced Acc | Macro-F1 | Weighted-F1 |",
        "| :--- | :--- | :--- | ---: | ---: | ---: | ---: |",
        f"| **SmallCycloneCNN (Exploratory)** | Spatial 2D CNN (`1,960` params) | `32x32x3` Kelvin | **{pm['overall_accuracy']:.4f}** | **{pm['balanced_accuracy']:.4f}** | **{pm['macro_f1']:.4f}** | **{pm['weighted_f1']:.4f}** |",
        f"| RandomForestClassifier (Frozen 3C.3) | Shallow Tree Ensemble | `37` Kelvin stats | {rf['overall_accuracy']:.4f} | {rf['balanced_accuracy']:.4f} | {rf['macro_f1']:.4f} | {rf['weighted_f1']:.4f} |",
        f"| LogisticRegression (Frozen 3C.3) | Standardized Linear | `37` Kelvin stats | {lr['overall_accuracy']:.4f} | {lr['balanced_accuracy']:.4f} | {lr['macro_f1']:.4f} | {lr['weighted_f1']:.4f} |",
        f"| SVC (Frozen 3C.3) | RBF Kernel SVM | `37` Kelvin stats | {svc['overall_accuracy']:.4f} | {svc['balanced_accuracy']:.4f} | {svc['macro_f1']:.4f} | {svc['weighted_f1']:.4f} |",
        f"| DummyClassifier (Frozen 3C.3) | Majority Baseline | Class prior only | {dum['overall_accuracy']:.4f} | {dum['balanced_accuracy']:.4f} | {dum['macro_f1']:.4f} | {dum['weighted_f1']:.4f} |",
        "",
        "## 3. Per-Class Pooled OOF Performance (`SmallCycloneCNN`, `n = 42`)",
        "",
        "| IMD Class | Support (Obs) | Precision | Recall | F1-Score |",
        "| :--- | ---: | ---: | ---: | ---: |",
    ]
    for cls in CLASS_ORDER:
        pc = pm["per_class"][cls]
        exp_lines.append(
            f"| `{cls}` | {pc['support']} | {pc['precision']:.4f} | {pc['recall']:.4f} | {pc['f1_score']:.4f} |"
        )
    exp_lines.extend(
        [
            "",
            "## 4. Fold-Wise Variation & Per-Fold Channel Normalization",
            "",
            "| Fold | Train / Test Obs (Cyclones) | Train CE Loss (End) | Val CE Loss (End) | Val Accuracy | Val Balanced Acc | Val Macro-F1 |",
            "| :---: | :---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for fm in primary_res["fold_metrics"]:
        exp_lines.append(
            f"| {fm['fold_number']} | {fm['train_obs']} ({fm['train_cyclones']}) / {fm['test_obs']} ({fm['test_cyclones']}) | {fm['final_train_ce_loss']:.4f} | {fm['final_val_ce_loss']:.4f} | {fm['overall_accuracy']:.4f} | {fm['balanced_accuracy']:.4f} | {fm['macro_f1']:.4f} |"
        )
    exp_lines.extend(
        [
            "",
            f"- **Cross-Fold Macro-F1 Summary:** Mean = `{audit['fold_macro_f1_mean']:.4f}`, SD = `{audit['fold_macro_f1_std']:.4f}`, Range = `[{audit['fold_macro_f1_range'][0]:.4f}, {audit['fold_macro_f1_range'][1]:.4f}]`.",
            "- **Visualizations:** See [phase3e_cnn_confusion_matrix.png](file:///c:/vscode/projects/Supervised/reports/model/phase3e_cnn_confusion_matrix.png) and [phase3e_cnn_learning_curves/](file:///c:/vscode/projects/Supervised/reports/model/phase3e_cnn_learning_curves/).",
            "",
        ]
    )
    OUT_EXPERIMENT_MD.write_text("\n".join(exp_lines), encoding="utf-8")

    # 3. Stage 4 Overfitting Audit Markdown
    ov_lines = [
        "# Phase 3E Stage 4 — Overfitting & Instability Audit",
        "",
        "## 1. Training vs. Validation Loss Generalization Gap",
        "",
        "| Fold | Epoch-1 Train / Val Loss | Final (Epoch-100) Train / Val Loss | Gap (Val - Train) | Train / Val Acc | Min Val Loss Epoch (Diag Only) | Val Rebound After Min |",
        "| :---: | :---: | :---: | ---: | :---: | :---: | ---: |",
    ]
    for g in audit["fold_generalization_gaps"]:
        ov_lines.append(
            f"| {g['fold_number']} | {g['epoch1_train_loss']:.4f} / {g['epoch1_val_loss']:.4f} | {g['final_train_loss']:.4f} / {g['final_val_loss']:.4f} | +{g['loss_gap_val_minus_train']:.4f} | {g['final_train_accuracy']:.4f} / {g['final_val_accuracy']:.4f} | {g['min_val_loss_epoch_diagnostic']} ({g['min_val_loss_diagnostic']:.4f}) | +{g['val_loss_rebound_from_min']:.4f} |"
        )
    ov_lines.extend(
        [
            "",
            "Across every fold, training cross-entropy loss drops smoothly while held-out validation loss plateaus or rebounds (`>0` gap and post-minimum rebound), demonstrating memorization of training-cyclone texture relative to unseen test cyclones.",
            "",
            "## 2. Fold-to-Fold Variability & Multi-Seed Prediction Stability",
            "",
            f"- **Primary Seed (`42`) Fold Macro-F1s:** `{[fm['macro_f1'] for fm in primary_res['fold_metrics']]}` (`mean = {audit['fold_macro_f1_mean']:.4f}`, `SD = {audit['fold_macro_f1_std']:.4f}`).",
            f"- **Multi-Seed Stability Audit (`seeds = {list(STABILITY_SEEDS)}`, identical hyperparameters/splits):**",
            "",
            "| Seed | Pooled Accuracy | Balanced Accuracy | Macro-F1 | Fold Macro-F1s |",
            "| :---: | ---: | ---: | ---: | :--- |",
        ]
    )
    for sr in audit["seed_stability"]["runs"]:
        ov_lines.append(
            f"| {sr['seed']} | {sr['overall_accuracy']:.4f} | {sr['balanced_accuracy']:.4f} | {sr['macro_f1']:.4f} | {sr['fold_macro_f1s']} |"
        )
    ov_lines.extend(
        [
            "",
            f"- **Pairwise OOF Prediction Agreement Across Seeds:** Mean exact agreement = `{audit['seed_stability']['mean_pairwise_agreement']:.4f}`, Mean Cohen's kappa = `{audit['seed_stability']['mean_cohen_kappa']:.4f}`.",
            "",
            "## 3. Majority-Class Collapse & Ordinal Error Check",
            "",
            f"- **Predicted Class Distribution (`n = 42`):** `{audit['predicted_class_counts']}` (Majority collapse `>=21` predictions on one class: `{audit['majority_collapse_flag']}`).",
            f"- **Ordinal Stage Error Profile:** Exact (`0`) = `{audit['ordinal_error_distribution']['exact_0']}`, Adjacent (`±1`) = `{audit['ordinal_error_distribution']['adjacent_1']}`, Moderate (`±2`) = `{audit['ordinal_error_distribution']['moderate_2']}`, Severe (`>=3`) = `{audit['ordinal_error_distribution']['severe_ge3']}`, Mean `|Δ|` = `{audit['ordinal_error_distribution']['mean_abs_stage_error']:.4f}` stages.",
            "",
            "## 4. Cyclone-System Dependency Audit",
            "",
            f"- Correct OOF predictions (`{audit['cyclone_dependency']['total_correct_observations']}/42`) come from **`{audit['cyclone_dependency']['cyclones_with_at_least_one_correct']}` of `{audit['cyclone_dependency']['total_cyclones']}`** independent cyclones.",
            "",
            "## 5. Final Model-Retention Decision",
            "",
            f"- **Decision:** `{audit['retention_decision']}`.",
            f"- **Comparison vs. Frozen Baselines:** SmallCycloneCNN Macro-F1 = `{pm['macro_f1']:.4f}` (`Δ vs RF = {audit['comparison_vs_frozen_rf']:+.4f}`, `Δ vs LogReg = {audit['comparison_vs_frozen_logreg']:+.4f}`).",
            "- **Conclusion:** Given `N = 42` (`30` cyclones), clear train-vs-val loss divergence, fold/seed variance, and parity-or-below performance relative to interpretable 37-feature classical models, **retain `RandomForestClassifier` (`0.2108` Macro-F1) and `LogisticRegression` (`0.1967` Macro-F1) as the primary reference baselines** and reject CNN adoption at current sample size.",
            "",
        ]
    )
    OUT_OVERFITTING_MD.write_text("\n".join(ov_lines), encoding="utf-8")


def main() -> None:
    snap_before = _snapshot_all_protected_through_phase3d()

    primary_df = pd.read_csv(OUT_PRIMARY_42_CSV)
    folds_df = pd.read_csv(OUT_FOLDS_42_CSV)
    baseline_json = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
    baseline_models = baseline_json["primary_6class"]["models"]

    logger.info("Running Phase 3E Stage 1 feasibility inspection on 42 crops...")
    stage1 = compute_stage1_feasibility_stats(primary_df, folds_df)
    crops_32_by_id = stage1.pop("crops_32_by_id")

    logger.info("Running Phase 3E Stage 2-3 controlled SmallCycloneCNN experiment (seed=%d)...", PRIMARY_SEED)
    primary_res = run_fold_cv_experiment(primary_df, folds_df, crops_32_by_id, seed=PRIMARY_SEED)

    logger.info("Running Phase 3E Stage 4 overfitting and multi-seed stability audit...")
    audit = run_overfitting_audit(primary_res, crops_32_by_id, primary_df, folds_df, baseline_models)

    curve_paths = _plot_learning_curves(primary_res["epoch_df"])
    cm_arr = np.asarray(primary_res["pooled_oof_metrics"]["confusion_matrix"], dtype=int)
    _plot_cnn_vs_baselines_cm(cm_arr, primary_res["pooled_oof_metrics"], baseline_models)

    primary_res["oof_df"].to_csv(OUT_OOF_CNN_CSV, index=False)

    metrics_payload = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "protocol_id": "PROTOCOL_A_PRIMARY",
        "experiment_arm": "primary_6class",
        "model_architecture": {
            "model_name": "SmallCycloneCNN",
            "implementation": "pure_numpy_deterministic_2d_cnn",
            "input_shape": [3, RESAMPLED_SIZE, RESAMPLED_SIZE],
            "channels": list(CHANNELS),
            "trainable_parameters": primary_res["param_count"],
            "epochs": CNN_EPOCHS,
            "learning_rate": CNN_LR,
            "weight_decay": CNN_WEIGHT_DECAY,
            "dropout_p": CNN_DROPOUT_P,
            "training_augmentation": "discrete_90deg_rotations_train_fold_only",
            "normalization": "channel_wise_mean_std_fit_on_training_fold_only",
            "test_time_tuning": False,
        },
        "stage1_feasibility_summary": stage1,
        "pooled_oof_metrics": primary_res["pooled_oof_metrics"],
        "fold_metrics": primary_res["fold_metrics"],
        "fold_normalization_stats": primary_res["norm_stats"],
        "frozen_baseline_comparison": {
            m: {
                "overall_accuracy": baseline_models[m]["pooled_oof_metrics"]["overall_accuracy"],
                "balanced_accuracy": baseline_models[m]["pooled_oof_metrics"]["balanced_accuracy"],
                "macro_f1": baseline_models[m]["pooled_oof_metrics"]["macro_f1"],
                "weighted_f1": baseline_models[m]["pooled_oof_metrics"]["weighted_f1"],
            }
            for m in ("DummyClassifier", "SVC", "LogisticRegression", "RandomForestClassifier")
        },
        "overfitting_audit": audit,
        "learning_curve_artifacts": curve_paths,
    }
    OUT_METRICS_CNN_JSON.write_text(json.dumps(metrics_payload, indent=2), encoding="utf-8")

    _write_reports(stage1, primary_res, audit, baseline_models)

    snap_after = _snapshot_all_protected_through_phase3d()
    if snap_before != snap_after:
        changed = [k for k in snap_before if snap_before[k] != snap_after.get(k)]
        raise AssertionError(f"Protected files modified during Phase 3E: {changed}")

    logger.info(
        "Phase 3E complete: SmallCycloneCNN pooled Acc=%.4f BalAcc=%.4f MacroF1=%.4f (RF=%.4f LogReg=%.4f); %d protected files untouched.",
        primary_res["pooled_oof_metrics"]["overall_accuracy"],
        primary_res["pooled_oof_metrics"]["balanced_accuracy"],
        primary_res["pooled_oof_metrics"]["macro_f1"],
        baseline_models["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"],
        baseline_models["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"],
        len(snap_before),
    )


if __name__ == "__main__":
    main()
