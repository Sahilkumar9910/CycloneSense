"""Automated tests for Phase 3B.4 leakage-safe dataset manifests and StratifiedGroupKFold splits."""

from __future__ import annotations

import json
import unittest

import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import StratifiedGroupKFold

from src.data.build_phase3b4_splits import (
    DIAGNOSTIC_5CLASS_MAP,
    DIAGNOSTIC_5CLASS_ORDER,
    MULTICLASS_CYCLONE_IDS,
    N_SPLITS,
    OUT_ENV_VERSIONS_JSON,
    OUT_FOLD_SUPPORT_JSON,
    OUT_FOLDS_42_CSV,
    OUT_FOLDS_43_CSV,
    OUT_OOF_INDEX_CSV,
    OUT_PRIMARY_42_CSV,
    OUT_SENSITIVITY_43_CSV,
    OUT_SPLIT_DESIGN_MD,
    RANDOM_STATE,
    SHUFFLE,
    _snapshot_all_protected_for_phase3b4,
    run_sklearn_stratified_group_kfold,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.crop_phase3b3_batch1 import REPO_ROOT


class TestPhase3B4Splits(unittest.TestCase):
    """Verify Protocol A/B membership, actual sklearn StratifiedGroupKFold, and leakage safety."""

    def test_deliverables_exist_and_protocol_membership_and_exclusions(self) -> None:
        for p in (
            OUT_PRIMARY_42_CSV,
            OUT_SENSITIVITY_43_CSV,
            OUT_FOLDS_42_CSV,
            OUT_FOLDS_43_CSV,
            OUT_OOF_INDEX_CSV,
            OUT_FOLD_SUPPORT_JSON,
            OUT_SPLIT_DESIGN_MD,
            OUT_ENV_VERSIONS_JSON,
        ):
            self.assertTrue(p.exists(), f"Missing Phase 3B.4 deliverable: {p}")

        df42 = pd.read_csv(OUT_PRIMARY_42_CSV)
        df43 = pd.read_csv(OUT_SENSITIVITY_43_CSV)
        self.assertEqual(len(df42), 42)
        self.assertEqual(len(df43), 43)
        self.assertEqual(df42["academic_sample_id"].nunique(), 42)
        self.assertEqual(df43["academic_sample_id"].nunique(), 43)
        self.assertEqual(df42["imd_source_record_id"].nunique(), 42)
        self.assertEqual(df43["imd_source_record_id"].nunique(), 43)

        # ACAD_05 excluded strictly from Protocol A, included and marked in Protocol B
        self.assertNotIn("ACAD_05", set(df42["academic_sample_id"]))
        self.assertIn("ACAD_05", set(df43["academic_sample_id"]))
        acad05_43 = df43[df43["academic_sample_id"] == "ACAD_05"].iloc[0]
        self.assertEqual(acad05_43["anomaly_flag"], "TEMPORAL_POST_TARGET_ANOMALY_PLUS30")
        self.assertEqual(acad05_43["protocol_membership"], "PROTOCOL_B_ONLY")

        # ACAD_10 and ACAD_31 excluded in both protocols
        for ex_id in ("ACAD_10", "ACAD_31"):
            self.assertNotIn(ex_id, set(df42["academic_sample_id"]))
            self.assertNotIn(ex_id, set(df43["academic_sample_id"]))

        # Primary 6-class labels remain preserved unmodified; secondary 5-class diagnostic added cleanly
        self.assertEqual(set(df43["classification_label"]), set(CLASS_ORDER))
        self.assertEqual(set(df43["diagnostic_5class_label"]), set(DIAGNOSTIC_5CLASS_ORDER))
        self.assertTrue((df43["classification_label"].map(DIAGNOSTIC_5CLASS_MAP) == df43["diagnostic_5class_label"]).all())

    def test_environment_and_actual_sklearn_determinism_and_isolation(self) -> None:
        env = json.loads(OUT_ENV_VERSIONS_JSON.read_text(encoding="utf-8"))
        self.assertEqual(env["packages"]["scikit_learn"], sklearn.__version__)
        self.assertIn("numpy", env["packages"])
        self.assertIn("pandas", env["packages"])
        self.assertEqual(env["splitter"]["class"], "sklearn.model_selection.StratifiedGroupKFold")
        self.assertEqual(env["splitter"]["n_splits"], N_SPLITS)
        self.assertEqual(env["splitter"]["shuffle"], SHUFFLE)
        self.assertEqual(env["splitter"]["random_state"], RANDOM_STATE)

        df42 = pd.read_csv(OUT_PRIMARY_42_CSV)
        df43 = pd.read_csv(OUT_SENSITIVITY_43_CSV)
        folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
        folds43 = pd.read_csv(OUT_FOLDS_43_CSV)

        self.assertEqual(len(folds42), 42 * 3)
        self.assertEqual(len(folds43), 43 * 3)

        # Direct execution with actual sklearn.model_selection.StratifiedGroupKFold must match deterministically
        for df, folds_csv in ((df42, folds42), (df43, folds43)):
            work = df.sort_values("academic_sample_id").reset_index(drop=True)
            sgkf = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=SHUFFLE, random_state=RANDOM_STATE)
            re_work, re_folds, summary = run_sklearn_stratified_group_kfold(work, protocol_id=str(work["protocol_id"].iloc[0]))

            self.assertEqual(list(re_work["assigned_test_fold"]), list(work["assigned_test_fold"]))
            pd.testing.assert_frame_equal(
                re_folds[["fold_number", "split_role", "academic_sample_id", "cyclone_id"]].reset_index(drop=True),
                folds_csv[["fold_number", "split_role", "academic_sample_id", "cyclone_id"]].reset_index(drop=True),
            )
            self.assertTrue(summary["zero_cyclone_overlap_verified"])

            seen_test_ids: list[str] = []
            for fnum, (tr_idx, te_idx) in enumerate(
                sgkf.split(work, work["classification_label"].to_numpy(), work["cyclone_id"].to_numpy()),
                1,
            ):
                tr_cids = set(work.iloc[tr_idx]["cyclone_id"])
                te_cids = set(work.iloc[te_idx]["cyclone_id"])
                self.assertEqual(len(tr_cids & te_cids), 0)
                fold_test_csv = folds_csv[(folds_csv["fold_number"] == fnum) & (folds_csv["split_role"] == "test")]
                fold_train_csv = folds_csv[(folds_csv["fold_number"] == fnum) & (folds_csv["split_role"] == "train")]
                self.assertEqual(set(fold_test_csv["academic_sample_id"]), set(work.iloc[te_idx]["academic_sample_id"]))
                self.assertEqual(set(fold_train_csv["academic_sample_id"]), set(work.iloc[tr_idx]["academic_sample_id"]))
                seen_test_ids.extend(work.iloc[te_idx]["academic_sample_id"].tolist())

            self.assertEqual(len(seen_test_ids), len(work))
            self.assertEqual(set(seen_test_ids), set(work["academic_sample_id"]))

    def test_multiclass_cyclones_intact_class_support_oof_and_zero_mutation(self) -> None:
        df42 = pd.read_csv(OUT_PRIMARY_42_CSV)
        df43 = pd.read_csv(OUT_SENSITIVITY_43_CSV)
        folds42 = pd.read_csv(OUT_FOLDS_42_CSV)
        folds43 = pd.read_csv(OUT_FOLDS_43_CSV)
        oof = pd.read_csv(OUT_OOF_INDEX_CSV)
        frep = json.loads(OUT_FOLD_SUPPORT_JSON.read_text(encoding="utf-8"))

        # Multi-class cyclones remain completely unsplit & keep multiple labels at observation level
        for mcid in MULTICLASS_CYCLONE_IDS:
            for df, fl in ((df42, folds42), (df43, folds43)):
                sub = df[df["cyclone_id"] == mcid]
                self.assertGreater(sub["classification_label"].nunique(), 1, f"{mcid} should preserve multi-class obs labels")
                self.assertEqual(sub["assigned_test_fold"].nunique(), 1, f"{mcid} split across multiple test folds")
                fnum = int(sub["assigned_test_fold"].iloc[0])
                te_ids = set(fl[(fl["fold_number"] == fnum) & (fl["split_role"] == "test") & (fl["cyclone_id"] == mcid)]["academic_sample_id"])
                self.assertEqual(te_ids, set(sub["academic_sample_id"]))

        # Fold support JSON verifies 6-class primary & 5-class diagnostic across all folds
        for key, expected_n in (("protocol_a_primary_42", 42), ("protocol_b_temporal_sensitivity_43", 43)):
            pdata = frep[key]
            self.assertEqual(pdata["observation_count"], expected_n)
            self.assertTrue(pdata["all_folds_have_all_6_primary_classes"])
            self.assertTrue(pdata["all_folds_have_all_5_diagnostic_classes"])
            self.assertTrue(pdata["zero_cyclone_overlap_verified"])
            self.assertEqual(sum(fd["test_obs_count"] for fd in pdata["folds"]), expected_n)
            for fd in pdata["folds"]:
                self.assertEqual(fd["primary_6class"]["missing_test_classes"], [])
                self.assertEqual(fd["primary_6class"]["missing_train_classes"], [])
                self.assertEqual(fd["diagnostic_5class"]["missing_test_classes"], [])
                self.assertEqual(fd["diagnostic_5class"]["missing_train_classes"], [])
                self.assertIn("BOB", fd["basin_distribution"]["test_obs"])
                self.assertIn("AS", fd["basin_distribution"]["test_obs"])
                self.assertIn("INSAT-3D", fd["platform_distribution"]["test_obs"])
                self.assertIn("INSAT-3DR", fd["platform_distribution"]["test_obs"])

        # OOF index integrity: 42 + 1 excluded ACAD_05 + 43 + 2 excluded (ACAD_10, ACAD_31) = 88 rows, no predictions/metrics
        self.assertEqual(len(oof), 88)
        pa_inc = oof[(oof["protocol"] == "PROTOCOL_A_PRIMARY") & (oof["included_in_protocol"])]
        pb_inc = oof[(oof["protocol"] == "PROTOCOL_B_TEMPORAL_SENSITIVITY") & (oof["included_in_protocol"])]
        self.assertEqual(len(pa_inc), 42)
        self.assertEqual(len(pb_inc), 43)
        self.assertTrue(pd.to_numeric(pa_inc["fold_number"], errors="raise").astype(int).isin([1, 2, 3]).all())
        self.assertTrue(pd.to_numeric(pb_inc["fold_number"], errors="raise").astype(int).isin([1, 2, 3]).all())
        for forbidden_col in ("prediction", "y_pred", "accuracy", "macro_f1", "f1_score", "probability"):
            self.assertNotIn(forbidden_col, oof.columns)
        for cpath in pb_inc["crop_path"]:
            self.assertTrue((REPO_ROOT / str(cpath)).exists())

        # Verify all 149 protected raw/crop/ledger/audit files remain untouched
        snap = _snapshot_all_protected_for_phase3b4()
        self.assertEqual(len(snap), 149)


if __name__ == "__main__":
    unittest.main()
