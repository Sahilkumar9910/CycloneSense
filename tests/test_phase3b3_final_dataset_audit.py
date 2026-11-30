"""Tests for Phase 3B.3 final 43-observation dataset audit and model readiness checks."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.audit_phase3b3_final_dataset import (
    B1_CROP_LEDGER_CSV,
    B2_CROP_LEDGER_CSV,
    B3_CROP_LEDGER_CSV,
    OUT_CLASS_SUPPORT_JSON,
    OUT_CYCLONE_GROUPING_CSV,
    OUT_FINAL_AUDIT_MD,
    OUT_GROUPED_CV_JSON,
    OUT_TEMPORAL_AUDIT_CSV,
    P3B1_MANIFEST_CSV,
    REPO_ROOT,
    build_class_support_report,
    build_cyclone_grouping_table,
    generate_stratified_group_kfold_splits,
)
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.data.download_phase3b3_batch1 import compute_file_sha256


class TestPhase3B3FinalDatasetAudit(unittest.TestCase):
    """Validate temporal anomaly detection, cross-batch linkage, cyclone grouping, and grouped CV."""

    def test_required_deliverables_exist_and_temporal_plus30_anomaly_flagged(self) -> None:
        for p in (
            OUT_FINAL_AUDIT_MD,
            OUT_TEMPORAL_AUDIT_CSV,
            OUT_CYCLONE_GROUPING_CSV,
            OUT_CLASS_SUPPORT_JSON,
            OUT_GROUPED_CV_JSON,
        ):
            self.assertTrue(p.exists(), f"Missing deliverable: {p}")

        tdf = pd.read_csv(OUT_TEMPORAL_AUDIT_CSV)
        self.assertEqual(len(tdf), 43)
        self.assertEqual(tdf["academic_sample_id"].nunique(), 43)
        self.assertEqual(tdf["imd_source_record_id"].nunique(), 43)
        self.assertNotIn("ACAD_10", set(tdf["academic_sample_id"]))
        self.assertNotIn("ACAD_31", set(tdf["academic_sample_id"]))

        # Verify exact +30-minute anomaly on ACAD_05 (bt_row_5229) without silent rounding
        plus30 = tdf[tdf["offset_minutes_recomputed"] > 5.0]
        self.assertEqual(len(plus30), 1)
        row05 = plus30.iloc[0]
        self.assertEqual(row05["academic_sample_id"], "ACAD_05")
        self.assertEqual(row05["imd_source_record_id"], "bt_row_5229")
        self.assertEqual(row05["cyclone_id"], "2019_02")
        self.assertEqual(row05["classification_label"], "VSCS")
        self.assertEqual(float(row05["offset_minutes_recomputed"]), 30.0)
        self.assertEqual(row05["imd_source_timestamp_utc"], "2019-04-29 21:00:00 UTC")
        self.assertEqual(row05["candidate_nominal_timestamp_utc"], "2019-04-29 21:00:00 UTC")
        self.assertEqual(row05["hdf5_nominal_timestamp_utc"], "2019-04-29 21:30:00 UTC")
        self.assertEqual(row05["physical_temporal_role_recomputed"], "POST_TARGET")
        self.assertEqual(row05["anomaly_flag"], "TEMPORAL_POST_TARGET_ANOMALY_PLUS30")
        self.assertIn("EXCLUDE", str(row05["recommendation"]))

        # Verify exact -1m genuine scan (ACAD_27) and all 9 INSAT-3DR Policy A (-15m) samples
        self.assertEqual(
            float(tdf.loc[tdf["academic_sample_id"] == "ACAD_27", "offset_minutes_recomputed"].iloc[0]),
            -1.0,
        )
        insat3dr = tdf[tdf["satellite_platform"] == "INSAT-3DR"]
        self.assertEqual(len(insat3dr), 9)
        self.assertTrue((insat3dr["offset_minutes_recomputed"] == -15.0).all())
        self.assertTrue((insat3dr["physical_temporal_role_recomputed"] == "BRACKETS_TARGET_TIME").all())
        self.assertTrue((insat3dr["candidate_selection_policy"] == "POLICY_A_PRIMARY_MINUS15").all())
        self.assertFalse(tdf["silent_rounding_or_substitution_detected"].any())
        self.assertTrue(tdf["imd_targets_identical_all_sources"].all())
        self.assertTrue(tdf["sat_obs_timestamps_identical_all_sources"].all())

    def test_cross_batch_linkage_pilot_separation_and_binary_crops(self) -> None:
        tdf = pd.read_csv(OUT_TEMPORAL_AUDIT_CSV)
        b1 = pd.read_csv(B1_CROP_LEDGER_CSV)
        b2 = pd.read_csv(B2_CROP_LEDGER_CSV)
        b3 = pd.read_csv(B3_CROP_LEDGER_CSV)
        self.assertEqual((len(b1), len(b2), len(b3)), (15, 12, 16))
        self.assertEqual(
            set(tdf["academic_sample_id"]),
            set(b1["academic_sample_id"]) | set(b2["academic_sample_id"]) | set(b3["academic_sample_id"]),
        )

        # Keep Phase 3B.1 pilot strictly separate from 43 Phase 3B.3 observations
        p3b1_df = pd.read_csv(P3B1_MANIFEST_CSV)
        self.assertEqual(
            len(set(tdf["imd_source_record_id"]).intersection(set(p3b1_df["imd_source_record_id"]))),
            0,
        )

        # Verify crop statuses, NPZ channel order/units/native dims, and raw SHA256 linkage
        self.assertTrue((tdf["crop_status"] == "CROPPED_AND_QC_PASS").all())
        self.assertTrue((tdf["overall_valid_pct"] == 100.0).all())
        self.assertTrue((tdf["channel_names"] == "TIR1_BT,TIR2_BT,WV_BT").all())
        self.assertTrue((tdf["units"] == "K").all())
        self.assertFalse(((tdf["crop_height_px"] == 224) & (tdf["crop_width_px"] == 224)).any())

        # Spot-verify SHA256 + NPZ contents across Batch 1 anomaly (ACAD_05), Batch 2 (ACAD_24), Batch 3 (ACAD_41)
        for sid in ("ACAD_05", "ACAD_24", "ACAD_41"):
            row = tdf[tdf["academic_sample_id"] == sid].iloc[0]
            h5_path = REPO_ROOT / str(row["raw_hdf5_relpath"])
            npz_path = REPO_ROOT / str(row["crop_npz_path"])
            self.assertTrue(h5_path.exists())
            self.assertTrue(npz_path.exists())
            self.assertEqual(compute_file_sha256(h5_path), str(row["raw_sha256"]))
            with np.load(npz_path, allow_pickle=False) as d:
                self.assertEqual(list(d.keys()), ["TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask"])
                self.assertEqual(d["TIR1_BT"].shape, (int(row["crop_height_px"]), int(row["crop_width_px"])))
                self.assertTrue(np.all(d["valid_mask"]))
                self.assertGreaterEqual(float(d["TIR1_BT"].min()), 150.0)
                self.assertLessEqual(float(d["TIR1_BT"].max()), 350.0)

    def test_cyclone_grouping_multiclass_class_support_and_grouped_cv_feasibility(self) -> None:
        tdf = pd.read_csv(OUT_TEMPORAL_AUDIT_CSV)
        gdf_disk = pd.read_csv(OUT_CYCLONE_GROUPING_CSV)
        gdf_live = build_cyclone_grouping_table(tdf)
        self.assertEqual(len(gdf_disk), 30)
        self.assertEqual(len(gdf_live), 30)
        self.assertEqual(int(gdf_live["observation_count"].sum()), 43)

        # Multi-class cyclones must be detected rather than assuming 1 label per cyclone
        multiclass = gdf_live[gdf_live["is_multiclass_cyclone"]]
        self.assertEqual(
            set(multiclass["cyclone_id"]),
            {"2018_13", "2019_02", "2019_03", "2019_07", "2019_10", "2021_03", "2024_12", "2025_14"},
        )

        # Class support report checks
        csup = json.loads(OUT_CLASS_SUPPORT_JSON.read_text(encoding="utf-8"))
        csup_live = build_class_support_report(tdf)
        self.assertEqual(csup["full_43_primary"]["total_observations"], 43)
        self.assertEqual(csup_live["strict_non_post_target_42_excluding_ACAD_05"]["total_observations"], 42)
        self.assertEqual(csup["full_43_primary"]["per_class"]["ESCS+"]["observation_count"], 5)
        self.assertEqual(csup["full_43_primary"]["per_class"]["ESCS+"]["independent_cyclone_count"], 3)
        self.assertEqual(csup["full_43_primary"]["per_class"]["VSCS"]["observation_count"], 8)
        self.assertEqual(csup_live["strict_non_post_target_42_excluding_ACAD_05"]["per_class"]["VSCS"]["observation_count"], 7)

        # Grouped CV feasibility checks (strict zero cyclone leakage + 5-fold infeasible vs 3-fold coverage)
        cv_rep = json.loads(OUT_GROUPED_CV_JSON.read_text(encoding="utf-8"))
        self.assertFalse(cv_rep["full_43_5fold"]["all_folds_have_all_6_classes"])
        self.assertEqual(cv_rep["full_43_5fold"]["seeds_achieving_all_6_classes_in_every_train_and_test_fold"], 0)
        self.assertTrue(cv_rep["full_43_3fold"]["all_folds_have_all_6_classes"])
        self.assertTrue(cv_rep["strict_42_excl_acad05_3fold"]["all_folds_have_all_6_classes"])

        # Assert strict train/test cyclone isolation in memory for both k=5 and k=3
        for k in (5, 3):
            folds = generate_stratified_group_kfold_splits(tdf, n_splits=k, seed=42)
            self.assertEqual(len(folds), k)
            seen_test: set[str] = set()
            for fd in folds:
                test_cids = set(fd["test_cyclone_ids"])
                self.assertEqual(len(seen_test & test_cids), 0, "Cyclone appeared in multiple test folds")
                seen_test |= test_cids
            self.assertEqual(seen_test, set(tdf["cyclone_id"]))

        # Verify 5-fold necessarily leaves >=2 folds missing ESCS+
        folds5 = cv_rep["full_43_5fold"]["folds"]
        escs_empty_folds = sum(1 for fd in folds5 if fd["test_obs_by_class"]["ESCS+"] == 0)
        self.assertGreaterEqual(escs_empty_folds, 2)

        # Verify 3-fold covers every class D..ESCS+ in every train & test fold
        for fd in cv_rep["full_43_3fold"]["folds"]:
            for cls_name in CLASS_ORDER:
                self.assertGreaterEqual(fd["test_obs_by_class"][cls_name], 1)
                self.assertGreaterEqual(fd["train_obs_by_class"][cls_name], 1)


if __name__ == "__main__":
    unittest.main()
