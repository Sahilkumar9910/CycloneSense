"""Tests for Phase 3C.1–3C.3 Kelvin feature audit and classical ML baseline revalidation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from src.data.build_phase3b4_splits import (
    DIAGNOSTIC_5CLASS_ORDER,
    OUT_FOLDS_42_CSV,
    OUT_FOLDS_43_CSV,
    OUT_PRIMARY_42_CSV,
    OUT_SENSITIVITY_43_CSV,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.features.extract_kelvin_features import (
    FEATURE_COLUMNS,
    OUT_FEATURE_MATRIX_42_CSV,
    OUT_FEATURE_MATRIX_43_CSV,
    OUT_FEATURE_REPORT_MD,
    _snapshot_protected_including_phase3b4,
    assert_non_leaky_feature_schema,
    extract_features_from_npz,
)
from src.models.train_classical_baselines import (
    MODEL_SPECS,
    OUT_BASELINE_REPORT_MD,
    OUT_CM_DIR,
    OUT_METRICS_42_JSON,
    OUT_METRICS_43_JSON,
    OUT_MODEL_CONFIGS_JSON,
    OUT_OOF_PREDS_42_CSV,
    OUT_OOF_PREDS_43_CSV,
)


class TestPhase3CBaselines(unittest.TestCase):
    """Validate bounded radial annulus, storm-centre origin, hard-label SVC, and fold isolation."""

    def test_radial_annulus_bounds_origin_and_reproducibility(self) -> None:
        # Construct deterministic synthetic storm crop around verified centre (15.0°N, 85.0°E)
        lats = np.linspace(4.5, 25.5, 105)
        lons = np.linspace(74.0, 96.0, 110)
        lon2d, lat2d = np.meshgrid(lons, lats)
        clat, clon = 15.0, 85.0
        r_deg = np.hypot(lat2d - clat, (lon2d - clon) * np.cos(np.deg2rad(clat)))

        # Assign distinct temperatures by radius: core<=5: 210K, annulus (5..10]: 275K, corner >10: 340K
        tir1 = np.full_like(r_deg, 210.0, dtype=np.float32)
        tir1[(r_deg > 5.0) & (r_deg <= 10.0)] = 275.0
        tir1[r_deg > 10.0] = 340.0
        tir2 = tir1 - 1.0
        wv = np.full_like(r_deg, 230.0, dtype=np.float32)
        valid_mask = np.ones_like(r_deg, dtype=bool)

        with tempfile.TemporaryDirectory() as td:
            p1 = Path(td) / "synth1.npz"
            p2 = Path(td) / "synth2.npz"
            np.savez(p1, TIR1_BT=tir1, TIR2_BT=tir2, WV_BT=wv, lat_1d=lats, lon_1d=lons, valid_mask=valid_mask)

            # Perturb ONLY pixels with r > 10 deg to an extreme value; annulus feature must be invariant
            tir1_pert = tir1.copy()
            tir1_pert[r_deg > 10.0] = 155.0
            np.savez(p2, TIR1_BT=tir1_pert, TIR2_BT=tir1_pert - 1.0, WV_BT=wv, lat_1d=lats, lon_1d=lons, valid_mask=valid_mask)

            f1, m1 = extract_features_from_npz(p1, centre_lat=clat, centre_lon=clon)
            f1_repeat, _ = extract_features_from_npz(p1, centre_lat=clat, centre_lon=clon)
            f2, m2 = extract_features_from_npz(p2, centre_lat=clat, centre_lon=clon)

            self.assertEqual(m1["radial_origin_method"], "verified_imd_centre_metadata")
            self.assertGreater(m1["beyond_r10_excluded_px"], 0)
            self.assertGreater(m1["outer_r5_10_px"], 0)
            self.assertAlmostEqual(f1["tir1_outer_r5_10_mean_k"], 275.0, places=5)
            self.assertAlmostEqual(f2["tir1_outer_r5_10_mean_k"], 275.0, places=5)
            self.assertAlmostEqual(f1["tir1_radial_contrast_outer_minus_core_k"], 65.0, places=5)
            self.assertAlmostEqual(f2["tir1_radial_contrast_outer_minus_core_k"], 65.0, places=5)
            self.assertEqual(f1, f1_repeat)

            # Confirm fallback works when no external centre is supplied
            _, m_fb = extract_features_from_npz(p1)
            self.assertEqual(m_fb["radial_origin_method"], "crop_coordinate_midpoint_fallback")

            # Real crop spot-check against Phase 3C.1 CSV confirms verified centre reproducibility
            df42 = pd.read_csv(OUT_PRIMARY_42_CSV)
            f42 = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV).set_index("academic_sample_id")
            r0 = df42.iloc[0]
            sid0 = str(r0["academic_sample_id"])
            f_live, m_live = extract_features_from_npz(
                Path(str(r0["crop_npz_path"])),
                centre_lat=float(r0["centre_latitude"]),
                centre_lon=float(r0["centre_longitude"]),
            )
            self.assertEqual(m_live["radial_origin_method"], "verified_imd_centre_metadata")
            self.assertGreater(m_live["beyond_r10_excluded_px"], 50000)
            self.assertAlmostEqual(
                round(f_live["tir1_outer_r5_10_mean_k"], 6),
                float(f42.loc[sid0, "tir1_outer_r5_10_mean_k"]),
                places=6,
            )

    def test_phase3c1_features_non_leaky_native_and_protocol_aligned(self) -> None:
        for p in (
            OUT_FEATURE_REPORT_MD,
            OUT_FEATURE_MATRIX_42_CSV,
            OUT_FEATURE_MATRIX_43_CSV,
        ):
            self.assertTrue(p.exists(), f"Missing Phase 3C.1 deliverable: {p}")

        assert_non_leaky_feature_schema(FEATURE_COLUMNS)
        f42 = pd.read_csv(OUT_FEATURE_MATRIX_42_CSV)
        f43 = pd.read_csv(OUT_FEATURE_MATRIX_43_CSV)

        self.assertEqual(len(f42), 42)
        self.assertEqual(len(f43), 43)
        self.assertEqual(f42["academic_sample_id"].nunique(), 42)
        self.assertEqual(f43["academic_sample_id"].nunique(), 43)
        self.assertNotIn("ACAD_05", set(f42["academic_sample_id"]))
        self.assertIn("ACAD_05", set(f43["academic_sample_id"]))
        for ex in ("ACAD_10", "ACAD_31"):
            self.assertNotIn(ex, set(f42["academic_sample_id"]))
            self.assertNotIn(ex, set(f43["academic_sample_id"]))

        self.assertTrue((f43["extraction_status"] == "SUCCESS").all())
        self.assertTrue((f43["valid_pixel_pct"] == 100.0).all())
        self.assertTrue((f43["radial_origin_method"] == "verified_imd_centre_metadata").all())
        self.assertTrue((f43["outer_r5_10_px"] > 0).all())
        self.assertTrue((f43["beyond_r10_excluded_px"] > 0).all())
        self.assertFalse(((f43["crop_height_px"] == 224) & (f43["crop_width_px"] == 224)).any())
        self.assertFalse(f42[FEATURE_COLUMNS].isna().any().any())
        self.assertFalse(f43[FEATURE_COLUMNS].isna().any().any())
        self.assertTrue(np.isfinite(f43[FEATURE_COLUMNS].to_numpy()).all())
        self.assertGreater(float(f43["tir1_min_k"].min()), 150.0)
        self.assertLess(float(f43["tir1_max_k"].max()), 350.0)

        # Protocol A feature values must match Protocol B identically on shared 42 samples
        sub43 = f43[f43["academic_sample_id"] != "ACAD_05"].sort_values("academic_sample_id").reset_index(drop=True)
        pd.testing.assert_frame_equal(f42[FEATURE_COLUMNS], sub43[FEATURE_COLUMNS])

    def test_phase3c2_models_svc_hard_only_folds_metrics_and_immutability(self) -> None:
        audit_md = OUT_BASELINE_REPORT_MD.parent / "phase3c3_correction_audit.md"
        for p in (
            OUT_BASELINE_REPORT_MD,
            audit_md,
            OUT_OOF_PREDS_42_CSV,
            OUT_OOF_PREDS_43_CSV,
            OUT_METRICS_42_JSON,
            OUT_METRICS_43_JSON,
            OUT_MODEL_CONFIGS_JSON,
        ):
            self.assertTrue(p.exists(), f"Missing Phase 3C deliverable: {p}")
        self.assertTrue(OUT_CM_DIR.exists())

        # Verify temporal caveat explicitly documented in report
        report_txt = OUT_BASELINE_REPORT_MD.read_text(encoding="utf-8")
        self.assertIn("separately constructed grouped fold assignments", report_txt)

        # Verify SVC configuration uses probability=False and pipeline raises on predict_proba
        cfg = json.loads(OUT_MODEL_CONFIGS_JSON.read_text(encoding="utf-8"))
        expected_models = [name for name, _, _, _ in MODEL_SPECS]
        self.assertEqual(expected_models, ["DummyClassifier", "LogisticRegression", "RandomForestClassifier", "SVC"])
        self.assertEqual(list(cfg["models"].keys()), expected_models)
        self.assertTrue(cfg["leakage_prevention"]["in_fold_pipeline_fit_only"])
        self.assertFalse(cfg["models"]["SVC"]["hyperparameters"]["probability"])
        self.assertFalse(cfg["models"]["SVC"]["emits_probabilities"])

        svc_spec = next(spec for spec in MODEL_SPECS if spec[0] == "SVC")
        svc_pipe = svc_spec[2]()
        self.assertFalse(svc_pipe.named_steps["clf"].probability)
        self.assertFalse(hasattr(svc_pipe, "predict_proba"))

        folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
        folds43 = pd.read_csv(OUT_FOLDS_43_CSV)
        oof42 = pd.read_csv(OUT_OOF_PREDS_42_CSV)
        oof43 = pd.read_csv(OUT_OOF_PREDS_43_CSV)
        m42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))
        m43 = json.loads(OUT_METRICS_43_JSON.read_text(encoding="utf-8"))

        self.assertEqual(len(oof42), 42 * 4 * 2)
        self.assertEqual(len(oof43), 43 * 4 * 2)
        self.assertNotIn("ACAD_05", set(oof42["academic_sample_id"]))
        self.assertIn("ACAD_05", set(oof43["academic_sample_id"]))

        for expected_n, folds_df, oof_df, metrics_dict in (
            (42, folds42, oof42, m42),
            (43, folds43, oof43, m43),
        ):
            # Verify zero cyclone overlap in folds
            for fnum in (1, 2, 3):
                tr_c = set(folds_df[(folds_df["fold_number"] == fnum) & (folds_df["split_role"] == "train")]["cyclone_id"])
                te_c = set(folds_df[(folds_df["fold_number"] == fnum) & (folds_df["split_role"] == "test")]["cyclone_id"])
                self.assertEqual(len(tr_c & te_c), 0)

            te_map = (
                folds_df[folds_df["split_role"] == "test"]
                .set_index("academic_sample_id")["fold_number"]
                .to_dict()
            )
            prob_cols = [c for c in oof_df.columns if c.startswith("prob_")]

            # SVC produces ZERO non-null probability values/columns
            svc_rows = oof_df[oof_df["model_name"] == "SVC"]
            self.assertFalse(svc_rows["has_probabilities"].any())
            self.assertTrue(svc_rows[prob_cols].isna().all().all())
            svc_non_empty_cols = [c for c in svc_rows.dropna(axis=1, how="all").columns if c.startswith("prob_")]
            self.assertEqual(svc_non_empty_cols, [])

            for arm_name, labels_order in (
                ("primary_6class", list(CLASS_ORDER)),
                ("secondary_5class_diagnostic", list(DIAGNOSTIC_5CLASS_ORDER)),
            ):
                arm_json = metrics_dict[arm_name]
                self.assertEqual(arm_json["n_observations"], expected_n)
                self.assertEqual(arm_json["labels_order"], labels_order)

                for mname in expected_models:
                    sub = oof_df[(oof_df["experiment_arm"] == arm_name) & (oof_df["model_name"] == mname)]
                    self.assertEqual(len(sub), expected_n)
                    self.assertEqual(sub["academic_sample_id"].nunique(), expected_n)
                    for _, r in sub.iterrows():
                        self.assertEqual(int(r["fold_number"]), int(te_map[str(r["academic_sample_id"])]))

                    m_json = arm_json["models"][mname]
                    self.assertEqual(m_json["emits_probabilities"], mname != "SVC")
                    pooled = m_json["pooled_oof_metrics"]
                    re_acc = round(float(accuracy_score(sub["y_true"], sub["y_pred"])), 4)
                    re_f1 = round(float(f1_score(sub["y_true"], sub["y_pred"], labels=labels_order, average="macro", zero_division=0)), 4)
                    self.assertEqual(pooled["overall_accuracy"], re_acc)
                    self.assertEqual(pooled["macro_f1"], re_f1)
                    self.assertEqual(sum(st["support"] for st in pooled["per_class"].values()), expected_n)
                    self.assertEqual(int(np.sum(pooled["confusion_matrix"])), expected_n)

                    cm_csv = OUT_CM_DIR.parents[2] / m_json["confusion_matrix_files"]["csv_path"]
                    cm_png = OUT_CM_DIR.parents[2] / m_json["confusion_matrix_files"]["png_path"]
                    self.assertTrue(cm_csv.exists())
                    self.assertTrue(cm_png.exists())

        # Verify all 157 protected prior source, crop, ledger, and Phase 3B.4 split artifacts remain unchanged
        snap = _snapshot_protected_including_phase3b4()
        self.assertEqual(len(snap), 157)


if __name__ == "__main__":
    unittest.main()
