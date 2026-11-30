"""Tests for Phase 3B.3 pre-download MOSDAC OpenSearch catalog verification (offline + output invariants)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import pandas as pd

from src.data.verify_phase3b3_catalog import (
    MANIFEST_CSV,
    OUT_BATCH1_PREFLIGHT_JSON,
    OUT_VERIFICATION_CSV,
    HARD_BUDGET_BYTES,
    evaluate_policy_a_candidates,
)


class TestPhase3B3CatalogVerification(unittest.TestCase):
    def test_policy_a_matching_distinguishes_confirmed_unavailable_and_ambiguous(self) -> None:
        # 1) INSAT-3D unambiguous nearest
        res_3d = evaluate_policy_a_candidates(
            "INSAT-3D",
            [
                {
                    "identifier": "3DIMG_10OCT2018_0600_L1C_SGP_V01R00.h5",
                    "metaid": "101",
                    "catalog_timestamp_utc": "2018-10-10 06:00:00 UTC",
                    "signed_offset_minutes": 0.0,
                    "abs_offset_minutes": 0.0,
                }
            ],
        )
        self.assertEqual(res_3d["matching_status"], "CATALOG_AVAILABLE")
        self.assertEqual(res_3d["selected"]["identifier"], "3DIMG_10OCT2018_0600_L1C_SGP_V01R00.h5")

        # 2) INSAT-3D symmetric tie -> AMBIGUOUS_CANDIDATE (must not pick)
        res_3d_tie = evaluate_policy_a_candidates(
            "INSAT-3D",
            [
                {"identifier": "A.h5", "metaid": "1", "signed_offset_minutes": -30.0, "abs_offset_minutes": 30.0},
                {"identifier": "B.h5", "metaid": "2", "signed_offset_minutes": 30.0, "abs_offset_minutes": 30.0},
            ],
        )
        self.assertEqual(res_3d_tie["matching_status"], "AMBIGUOUS_CANDIDATE")
        self.assertIsNone(res_3d_tie["selected"])

        # 3) INSAT-3DR Policy A (-15m + +15m) -> picks -15m strictly, logs excluded +15m
        res_3dr = evaluate_policy_a_candidates(
            "INSAT-3DR",
            [
                {"identifier": "M15.h5", "metaid": "11", "signed_offset_minutes": -15.0, "abs_offset_minutes": 15.0},
                {"identifier": "P15.h5", "metaid": "12", "signed_offset_minutes": 15.0, "abs_offset_minutes": 15.0},
            ],
        )
        self.assertEqual(res_3dr["matching_status"], "CATALOG_AVAILABLE")
        self.assertEqual(res_3dr["selected"]["identifier"], "M15.h5")
        self.assertEqual(len(res_3dr["excluded_post_target"]), 1)
        self.assertEqual(res_3dr["excluded_post_target"][0]["identifier"], "P15.h5")

        # 4) INSAT-3DR with ONLY +15m POST_TARGET -> NOT_FOUND_IN_CATALOG under strict Policy A
        res_3dr_only_post = evaluate_policy_a_candidates(
            "INSAT-3DR",
            [
                {"identifier": "P15.h5", "metaid": "12", "signed_offset_minutes": 15.0, "abs_offset_minutes": 15.0},
            ],
        )
        self.assertEqual(res_3dr_only_post["matching_status"], "NOT_FOUND_IN_CATALOG")
        self.assertIsNone(res_3dr_only_post["selected"])

        # 5) INSAT-3DR multiple competing candidates at -15m -> AMBIGUOUS_CANDIDATE
        res_3dr_dup = evaluate_policy_a_candidates(
            "INSAT-3DR",
            [
                {"identifier": "M15_V01.h5", "metaid": "11", "signed_offset_minutes": -15.0, "abs_offset_minutes": 15.0},
                {"identifier": "M15_V02.h5", "metaid": "13", "signed_offset_minutes": -15.0, "abs_offset_minutes": 15.0},
            ],
        )
        self.assertEqual(res_3dr_dup["matching_status"], "AMBIGUOUS_CANDIDATE")
        self.assertIsNone(res_3dr_dup["selected"])

    def test_generated_catalog_verification_preserves_9_phase3a_and_separates_statuses(self) -> None:
        if not OUT_VERIFICATION_CSV.exists():
            self.skipTest("Phase 3B.3 catalog verification CSV not generated yet.")

        ver_df = pd.read_csv(OUT_VERIFICATION_CSV)
        self.assertEqual(len(ver_df), 45)
        self.assertEqual(int((ver_df["verification_mode"] == "PRESERVED_PHASE3A").sum()), 9)
        self.assertEqual(int((ver_df["verification_mode"] == "LIVE_OPENSEARCH_PHASE3B3").sum()), 36)

        # Download & validation statuses strictly never marked true merely from catalog lookup
        self.assertTrue((ver_df["download_status"] == "NOT_DOWNLOADED").all())
        self.assertTrue((ver_df["validation_status"] == "NOT_VALIDATED").all())

        # Zero catalog query errors allowed in clean verified artifact
        self.assertEqual(int((ver_df["matching_status"] == "CATALOG_QUERY_ERROR").sum()), 0)

        # Baseline 825-row manifest untouched
        m_df = pd.read_csv(MANIFEST_CSV)
        self.assertEqual(len(m_df), 825)
        self.assertEqual(int((m_df["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)

    def test_batch1_preflight_json_budget_and_counts_consistent(self) -> None:
        if not OUT_BATCH1_PREFLIGHT_JSON.exists():
            self.skipTest("Phase 3B.3 Batch 1 preflight JSON not generated yet.")

        doc = json.loads(OUT_BATCH1_PREFLIGHT_JSON.read_text(encoding="utf-8"))
        json.dumps(doc, allow_nan=False)

        b1 = doc["batch_1_preflight"]
        self.assertEqual(b1["total_planned_targets"], 16)
        self.assertEqual(
            b1["confirmed_count"] + b1["unavailable_count"] + b1["ambiguous_count"] + b1["query_error_count"],
            16,
        )
        overall = doc["overall_45_target_verification"]
        self.assertEqual(overall["total_targets"], 45)
        self.assertLessEqual(overall["total_estimated_bytes"], HARD_BUDGET_BYTES)
        self.assertTrue(overall["within_5gb_hard_limit"])


if __name__ == "__main__":
    unittest.main()
