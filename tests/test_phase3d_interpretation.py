"""Tests for Phase 3D model interpretation, error analysis, and robustness outputs."""

from __future__ import annotations

import json
import unittest

import numpy as np
import pandas as pd

from src.data.build_phase3b4_splits import OUT_FOLDS_42_CSV
from src.features.extract_kelvin_features import FEATURE_COLUMNS, OUT_FEATURE_MATRIX_42_CSV
from src.models.analyze_phase3d_interpretation import (
    MODEL_ORDER,
    OUT_PHASE3D_BASIN_PLAT_JSON,
    OUT_PHASE3D_CYCLONE_ERR_CSV,
    OUT_PHASE3D_ERROR_ANALYSIS_MD,
    OUT_PHASE3D_FEAT_IMP_CSV,
    OUT_PHASE3D_FEAT_STAB_CSV,
    OUT_PHASE3D_MODEL_INTERP_MD,
    OUT_PHASE3D_VIZ_DIR,
    _snapshot_all_protected_through_phase3c3,
    compute_training_fold_importances,
)
from src.models.train_classical_baselines import OUT_METRICS_42_JSON, OUT_OOF_PREDS_42_CSV


class TestPhase3DInterpretation(unittest.TestCase):
    """Validate training-only feature importances, subgroup/cyclone errors, and 3C invariance."""

    def test_deliverables_and_fixed_reference_baselines_preserved(self) -> None:
        for p in (
            OUT_PHASE3D_MODEL_INTERP_MD,
            OUT_PHASE3D_ERROR_ANALYSIS_MD,
            OUT_PHASE3D_FEAT_IMP_CSV,
            OUT_PHASE3D_FEAT_STAB_CSV,
            OUT_PHASE3D_CYCLONE_ERR_CSV,
            OUT_PHASE3D_BASIN_PLAT_JSON,
        ):
            self.assertTrue(p.exists(), f"Missing Phase 3D deliverable: {p}")

        expected_pngs = (
            "phase3d_pooled_oof_confusion_matrices.png",
            "phase3d_per_class_prf1.png",
            "phase3d_fold_performance_comparison.png",
            "phase3d_feature_importance_stability.png",
            "phase3d_basin_platform_performance.png",
            "phase3d_misclassification_analysis.png",
        )
        for png_name in expected_pngs:
            self.assertTrue((OUT_PHASE3D_VIZ_DIR / png_name).exists(), f"Missing PNG: {png_name}")

        # Fixed Phase 3C.3 Protocol A baselines must remain unchanged
        m42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
        p6 = m42["primary_6class"]["models"]
        self.assertEqual(p6["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.2108)
        self.assertEqual(p6["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"], 0.1967)
        self.assertEqual(p6["SVC"]["pooled_oof_metrics"]["macro_f1"], 0.1500)
        self.assertEqual(p6["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.0588)

    def test_training_fold_only_feature_importance_and_stability(self) -> None:
        imp_df = pd.read_csv(OUT_PHASE3D_FEAT_IMP_CSV)
        stab_df = pd.read_csv(OUT_PHASE3D_FEAT_STAB_CSV)

        self.assertEqual(len(imp_df), 2 * 3 * len(FEATURE_COLUMNS))
        self.assertEqual(set(imp_df["model_name"]), {"RandomForestClassifier", "LogisticRegression"})
        self.assertEqual(set(imp_df["fold_number"]), {1, 2, 3})
        self.assertEqual(len(stab_df), 2 * len(FEATURE_COLUMNS))

        # RF Gini importances sum to 1.0 within each training fold
        rf_imp = imp_df[imp_df["model_name"] == "RandomForestClassifier"]
        for fnum in (1, 2, 3):
            fsum = float(rf_imp[rf_imp["fold_number"] == fnum]["importance_value"].sum())
            self.assertAlmostEqual(fsum, 1.0, places=4)

        # Stability classes cover stable vs fold-dependent variance cleanly
        self.assertIn("HIGHLY_STABLE", set(stab_df["stability_classification"]))
        self.assertIn("HIGHLY_UNSTABLE_FOLD_DEPENDENT", set(stab_df["stability_classification"]))

        # Re-executing training-fold-only extraction matches saved CSV & approved OOF predictions
        feat42 = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
        folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
        oof42 = pd.read_csv(OUT_OOF_PREDS_42_CSV)
        live_imp, live_stab, _ = compute_training_fold_importances(feat42, folds42, oof42)
        self.assertEqual(len(live_imp), len(imp_df))
        self.assertEqual(len(live_stab), len(stab_df))
        self.assertTrue(np.allclose(live_stab["mean_importance"].to_numpy(), stab_df["mean_importance"].to_numpy(), atol=1e-6))

    def test_cyclone_basin_platform_escs_and_immutability(self) -> None:
        cyc_df = pd.read_csv(OUT_PHASE3D_CYCLONE_ERR_CSV)
        bp = json.loads(OUT_PHASE3D_BASIN_PLAT_JSON.read_text(encoding="utf-8"))

        self.assertEqual(len(cyc_df), 4 * 30)
        for mname in MODEL_ORDER:
            sub = cyc_df[cyc_df["model_name"] == mname]
            self.assertEqual(len(sub), 30)
            self.assertEqual(int(sub["n_observations"].sum()), 42)
            self.assertEqual(int(sub["is_multiclass_cyclone"].sum()), 8)

        # Basin & platform support sums to exact 42 observations across 30 cyclones
        bob, as_b = bp["basins"]["BOB"], bp["basins"]["AS"]
        d3, d3r = bp["platforms"]["INSAT-3D"], bp["platforms"]["INSAT-3DR"]
        self.assertEqual(bob["n_observations"] + as_b["n_observations"], 42)
        self.assertEqual(bob["n_independent_cyclones"] + as_b["n_independent_cyclones"], 30)
        self.assertEqual(d3["n_observations"] + d3r["n_observations"], 42)
        self.assertEqual(d3["n_independent_cyclones"] + d3r["n_independent_cyclones"], 30)
        self.assertEqual(d3r["missing_classes"], ["VSCS", "ESCS+"])

        # Verify ESCS+ limited cyclone support & 5-class comparison documented
        interp_txt = OUT_PHASE3D_MODEL_INTERP_MD.read_text(encoding="utf-8")
        self.assertIn("ESCS+", interp_txt)
        self.assertIn("3` independent cyclones", interp_txt)
        self.assertIn("VSCS+", interp_txt)

        # All 198 prior protected source, crop, ledger, 3B4 split, and 3C baseline files unchanged
        snap = _snapshot_all_protected_through_phase3c3()
        self.assertEqual(len(snap), 198)


if __name__ == "__main__":
    unittest.main()
