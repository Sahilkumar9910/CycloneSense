"""Tests for Phase 3B.3 controlled acquisition planning, reconciliation, Policy A vs C, and MICHAUNG exclusion."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import pandas as pd

from src.data.plan_phase3b3_acquisition import (
    OUT_AUDIT_CSV,
    OUT_BATCH_CSV,
    OUT_STORAGE_JSON,
    build_phase3b3_plan,
)


class TestPhase3B3AcquisitionPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.storage = build_phase3b3_plan()
        cls.audit_df = pd.read_csv(OUT_AUDIT_CSV)
        cls.batch_df = pd.read_csv(OUT_BATCH_CSV)

    def test_exact_825_reconciliation_and_policy_counts(self) -> None:
        rec = self.storage["reconciliation"]
        self.assertEqual(rec["total_manifest_imd_rows"], 825)
        self.assertEqual(rec["already_acquired_original_pilot_targets"], 8)
        self.assertEqual(rec["already_acquired_phase3b1_targets"], 8)
        self.assertEqual(rec["excluded_michaung_ambiguous_rows"], 2)
        self.assertEqual(rec["remaining_eligible_unique_imd_targets"], 807)
        self.assertEqual(rec["remaining_eligible_insat3d_targets"], 672)
        self.assertEqual(rec["remaining_eligible_insat3dr_targets"], 135)
        self.assertEqual(rec["remaining_catalog_verified_not_downloaded"], 10)

        elig_c = self.audit_df[self.audit_df["eligible_for_automation"]]
        elig_a = elig_c[elig_c["policy_a_selected"]]
        self.assertEqual(len(elig_a), 807)
        self.assertEqual(len(elig_c), 942)
        self.assertEqual(elig_c["imd_source_record_id"].nunique(), 807)

        # Every eligible INSAT-3DR target must appear as -15m BRACKETS_TARGET_TIME and +15m POST_TARGET
        insat3dr_c = elig_c[elig_c["satellite"] == "INSAT-3DR"]
        self.assertEqual(len(insat3dr_c), 270)
        for rid, grp in insat3dr_c.groupby("imd_source_record_id"):
            self.assertEqual(set(grp["temporal_role"]), {"BRACKETS_TARGET_TIME", "POST_TARGET"})
            self.assertEqual(int(grp["policy_a_selected"].sum()), 1)
            self.assertEqual(float(grp.loc[grp["policy_a_selected"], "planned_offset_minutes"].iloc[0]), -15.0)

    def test_michaung_excluded_and_statuses_not_conflated(self) -> None:
        excl = self.audit_df[~self.audit_df["eligible_for_automation"]]
        self.assertEqual(set(excl["imd_source_record_id"]), {"bt_row_6139", "bt_row_6140"})
        self.assertTrue((excl["cyclone_id"] == "2023_09").all())
        self.assertTrue((excl["request_approval_status"] == "BLOCKED_IMD_AMBIGUITY").all())

        # No unacquired row is falsely marked downloaded or validated
        self.assertTrue((self.audit_df["download_status"] == "NOT_DOWNLOADED").all())
        self.assertTrue((self.audit_df["validation_status"] == "NOT_VALIDATED").all())
        self.assertEqual(
            set(self.audit_df["catalog_availability_status"]),
            {"CATALOG_AVAILABLE_VERIFIED", "AVAILABILITY_NOT_CHECKED", "PENDING_MANUAL_REVIEW"},
        )

    def test_batch_coverage_and_storage_json_strict(self) -> None:
        active_batches = self.batch_df[self.batch_df["acquisition_batch"] != "EXCLUDED_AMBIGUOUS"]
        self.assertEqual(int(active_batches["unique_imd_targets"].sum()), 807)
        self.assertEqual(int(active_batches["policy_a_granules"].sum()), 807)
        self.assertEqual(int(active_batches["policy_c_granules"].sum()), 942)

        # Batch 1 covers all 6 intensity stages, both platforms, >= 15 cyclones
        b1 = active_batches[active_batches["acquisition_batch"] == "BATCH_1_REPRESENTATIVE"].iloc[0]
        self.assertGreater(int(b1["insat3d_targets"]), 0)
        self.assertGreater(int(b1["insat3dr_targets"]), 0)
        for col in ("targets_D", "targets_DD", "targets_CS", "targets_SCS", "targets_VSCS", "targets_ESCS_plus"):
            self.assertGreater(int(b1[col]), 0)

        # Batch 2 covers all remaining DD, VSCS, SCS, ESCS+
        b3_4 = active_batches[
            active_batches["acquisition_batch"].isin(
                ["BATCH_3_SEQUENTIAL_FORECASTING", "BATCH_4_REMAINING_ELIGIBLE"]
            )
        ]
        for col in ("targets_DD", "targets_SCS", "targets_VSCS", "targets_ESCS_plus"):
            self.assertEqual(int(b3_4[col].sum()), 0)

        json.dumps(json.loads(OUT_STORAGE_JSON.read_text(encoding="utf-8")), allow_nan=False)

        # Baseline 825-row manifest remains strictly untouched
        m_df = pd.read_csv("data/interim/mosdac_manifest.csv")
        self.assertEqual(len(m_df), 825)
        self.assertEqual(int((m_df["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)


if __name__ == "__main__":
    unittest.main()
