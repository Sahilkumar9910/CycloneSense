"""Tests for Phase 3E CNN feasibility, gradient correctness, OOF evaluation, and baseline invariance."""

from __future__ import annotations

import json
import unittest

import numpy as np
import pandas as pd

from src.data.build_phase3b4_splits import OUT_FOLDS_42_CSV, OUT_PRIMARY_42_CSV
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.models.explore_phase3e_cnn import (
    CHANNELS,
    OUT_CM_CNN_PNG,
    OUT_CURVES_DIR,
    OUT_EXPERIMENT_MD,
    OUT_FEASIBILITY_MD,
    OUT_METRICS_CNN_JSON,
    OUT_OOF_CNN_CSV,
    OUT_OVERFITTING_MD,
    RESAMPLED_SIZE,
    SmallCycloneCNN,
    _snapshot_all_protected_through_phase3d,
    adaptive_area_downsample,
)
from src.models.train_classical_baselines import OUT_METRICS_42_JSON


class TestPhase3ECNN(unittest.TestCase):
    """Validate 2D CNN analytical backprop, leakage-free evaluation, deliverables, and prior baselines."""

    def test_analytical_gradients_match_finite_differences(self) -> None:
        rng = np.random.default_rng(123)
        x = rng.normal(size=(2, 3, 12, 12))
        y = np.array([0, 5], dtype=int)
        sw = np.array([1.25, 0.75], dtype=np.float64)

        cnn = SmallCycloneCNN(dropout_p=0.0, seed=123)
        self.assertEqual(cnn.param_count(), 1960)
        _, _, _, grads = cnn.loss_and_grads(x, y, sw, weight_decay=5e-3, training=False)

        eps = 1e-6
        max_rel = 0.0
        for pname in ("W1", "b1", "W2", "b2", "W3", "b3", "W4", "b4"):
            p = cnn.params[pname].ravel()
            g = grads[pname].ravel()
            sample_idx = rng.choice(len(p), size=min(8, len(p)), replace=False)
            for idx in sample_idx:
                orig = p[idx]
                p[idx] = orig + eps
                lp, _, _, _ = cnn.loss_and_grads(x, y, sw, weight_decay=5e-3, training=False)
                p[idx] = orig - eps
                lm, _, _, _ = cnn.loss_and_grads(x, y, sw, weight_decay=5e-3, training=False)
                p[idx] = orig
                num_g = (lp - lm) / (2.0 * eps)
                rel = abs(num_g - g[idx]) / max(1e-8, abs(num_g) + abs(g[idx]))
                max_rel = max(max_rel, rel)

        self.assertLess(max_rel, 1e-5)

    def test_adaptive_area_downsample_preserves_mean_energy_and_channels(self) -> None:
        arr = np.zeros((3, 560, 557), dtype=np.float64)
        arr[0] = 265.0
        arr[1] = 262.0
        arr[2] = 238.0
        out = adaptive_area_downsample(arr, out_size=RESAMPLED_SIZE)
        self.assertEqual(out.shape, (3, RESAMPLED_SIZE, RESAMPLED_SIZE))
        self.assertAlmostEqual(float(out[0].mean()), 265.0, places=6)
        self.assertAlmostEqual(float(out[1].mean()), 262.0, places=6)
        self.assertAlmostEqual(float(out[2].mean()), 238.0, places=6)

    def test_deliverables_fold_alignment_and_frozen_baselines_untouched(self) -> None:
        for p in (
            OUT_FEASIBILITY_MD,
            OUT_EXPERIMENT_MD,
            OUT_OOF_CNN_CSV,
            OUT_METRICS_CNN_JSON,
            OUT_CM_CNN_PNG,
            OUT_OVERFITTING_MD,
            OUT_CURVES_DIR / "phase3e_cnn_learning_curves_folds.png",
            OUT_CURVES_DIR / "phase3e_cnn_learning_curve_summary.png",
            OUT_CURVES_DIR / "phase3e_cnn_epoch_history.csv",
        ):
            self.assertTrue(p.exists(), f"Missing Phase 3E deliverable: {p}")

        oof = pd.read_csv(OUT_OOF_CNN_CSV)
        prim = pd.read_csv(OUT_PRIMARY_42_CSV)
        folds = pd.read_csv(OUT_FOLDS_42_CSV)

        self.assertEqual(len(oof), 42)
        self.assertEqual(set(oof["academic_sample_id"]), set(prim["academic_sample_id"]))
        expected_test_folds = (
            folds[folds["split_role"] == "test"]
            .set_index("academic_sample_id")["fold_number"]
            .to_dict()
        )
        for _, r in oof.iterrows():
            self.assertEqual(int(r["fold_number"]), int(expected_test_folds[str(r["academic_sample_id"])]))
            prob_sum = sum(float(r[f"prob_{c}"]) for c in CLASS_ORDER)
            self.assertAlmostEqual(prob_sum, 1.0, places=4)

        metrics = json.loads(OUT_METRICS_CNN_JSON.read_text(encoding="utf-8"))
        self.assertFalse(metrics["model_architecture"]["test_time_tuning"])
        self.assertEqual(metrics["model_architecture"]["channels"], list(CHANNELS))
        self.assertEqual(metrics["stage1_feasibility_summary"]["n_observations"], 42)
        self.assertEqual(metrics["stage1_feasibility_summary"]["n_cyclones"], 30)
        self.assertEqual(
            metrics["overfitting_audit"]["retention_decision"],
            "RETAIN_CLASSICAL_BASELINES",
        )

        # Frozen Phase 3C.3 baselines remain unmodified
        m42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
        p6 = m42["primary_6class"]["models"]
        self.assertEqual(p6["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.2108)
        self.assertEqual(p6["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"], 0.1967)
        self.assertEqual(p6["SVC"]["pooled_oof_metrics"]["macro_f1"], 0.1500)
        self.assertEqual(p6["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.0588)

        # All 210 protected files through Phase 3D unchanged
        snap = _snapshot_all_protected_through_phase3d()
        self.assertEqual(len(snap), 210)


if __name__ == "__main__":
    unittest.main()
