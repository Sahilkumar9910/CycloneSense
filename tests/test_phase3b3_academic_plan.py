"""Tests for Phase 3B.3 Academic Acquisition Redesign (<=5 GB budget, 6-class balance, zero leakage)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import pandas as pd

from src.data.plan_phase3b3_academic import (
    HARD_BUDGET_BYTES,
    OUT_BATCHES_CSV,
    OUT_BUDGET_JSON,
    OUT_SELECTION_CSV,
    build_academic_acquisition_plan,
    validate_academic_storage_budget,
)


class TestPhase3B3AcademicAcquisition(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.budget_doc = build_academic_acquisition_plan()
        cls.sel_df = pd.read_csv(OUT_SELECTION_CSV)
        cls.batch_df = pd.read_csv(OUT_BATCHES_CSV)

    def test_strict_5gb_budget_and_validator_guard(self) -> None:
        b = self.budget_doc["budget"]
        self.assertLessEqual(b["expected_new_bytes"], HARD_BUDGET_BYTES)
        self.assertLessEqual(b["worst_case_max_bytes"], HARD_BUDGET_BYTES)
        self.assertTrue(b["within_hard_5gb_limit"])
        self.assertTrue(b["worst_case_within_5gb_limit"])
        self.assertAlmostEqual(b["expected_new_gb"], 3.94, delta=0.25)

        # Exceeding 5 GB must fail validation explicitly
        over_df = self.sel_df.copy()
        over_df["estimated_file_size_bytes"] = 200_000_000
        with self.assertRaises(ValueError):
            validate_academic_storage_budget(over_df)

    def test_no_overlap_with_existing_pilots_or_michaung_and_policy_a_enforced(self) -> None:
        m_df = pd.read_csv("data/interim/mosdac_manifest.csv")
        dl_df = pd.read_csv("reports/mosdac/phase3b1_download_log.csv")
        orig_ids = set(m_df.loc[m_df["archive_availability_status"] == "AVAILABLE_VERIFIED", "imd_source_record_id"])
        p3b1_ids = set(dl_df["imd_source_record_id"])
        sel_ids = set(self.sel_df["imd_source_record_id"])

        self.assertEqual(len(self.sel_df), 45)
        self.assertEqual(self.sel_df["imd_source_record_id"].nunique(), 45)
        self.assertTrue(sel_ids.isdisjoint(orig_ids))
        self.assertTrue(sel_ids.isdisjoint(p3b1_ids))
        self.assertFalse((self.sel_df["cyclone_id"] == "2023_09").any())

        # Strict Policy A on INSAT-3DR (zero +15m POST_TARGET rows)
        self.assertFalse((self.sel_df["temporal_role"] == "POST_TARGET").any())
        self.assertEqual(set(self.sel_df["temporal_role"]), {"EXACT_OR_NEAR_TARGET", "BRACKETS_TARGET_TIME"})
        self.assertTrue((self.sel_df["download_status"] == "NOT_DOWNLOADED").all())
        self.assertTrue((self.sel_df["validation_status"] == "NOT_VALIDATED").all())

    def test_all_six_classes_both_basins_and_broad_cyclone_coverage(self) -> None:
        cov = self.budget_doc["combined_dataset_coverage"]
        for cls_name in ("D", "DD", "CS", "SCS", "VSCS", "ESCS+"):
            self.assertGreaterEqual(cov["class_counts"][cls_name], 9)
        self.assertGreaterEqual(self.budget_doc["counts"]["combined_unique_cyclones"], 35)
        self.assertIn("BOB", cov["basin_counts"])
        self.assertIn("AS", cov["basin_counts"])
        self.assertIn("INSAT-3D", cov["platform_counts"])
        self.assertIn("INSAT-3DR", cov["platform_counts"])
        self.assertEqual(set(self.sel_df["imd_grade_original"]) >= {"ESCS", "SuCS"}, True)

        # Baseline manifest & 825 rows completely untouched
        m_df = pd.read_csv("data/interim/mosdac_manifest.csv")
        self.assertEqual(len(m_df), 825)
        self.assertEqual(int((m_df["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)
        json.dumps(self.budget_doc, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
