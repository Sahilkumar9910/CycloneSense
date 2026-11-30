"""Automated tests for Phase 3A representative availability audit artifacts and matching rules."""

from __future__ import annotations

import datetime as dt
import json
import unittest
from pathlib import Path

import pandas as pd

from src.data.audit_mosdac_availability import match_catalog_entries

SAMPLE_CSV = Path("reports/mosdac/phase3a_sample_targets.csv")
RESULTS_CSV = Path("reports/mosdac/phase3a_availability_results.csv")
FEASIBILITY_JSON = Path("reports/mosdac/phase3a_acquisition_feasibility.json")
MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")


class TestPhase3AAvailabilityAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.sample_df = pd.read_csv(SAMPLE_CSV)
        cls.results_df = pd.read_csv(RESULTS_CSV)
        cls.manifest_df = pd.read_csv(MANIFEST_CSV)
        with open(FEASIBILITY_JSON, "r", encoding="utf-8") as f:
            cls.feasibility = json.load(f)

    def test_representative_sample_coverage_and_exclusions(self) -> None:
        self.assertEqual(len(self.sample_df), 18)
        self.assertEqual(len(self.results_df), 18)
        self.assertEqual(self.sample_df["imd_source_record_id"].nunique(), 18)

        # Must cover both candidate platforms, both basins, >=8 years, >=6 stages, and 3+ lifecycle phases
        self.assertEqual(set(self.sample_df["candidate_satellite"]), {"INSAT-3D", "INSAT-3DR"})
        self.assertEqual(set(self.sample_df["basin"]), {"BOB", "AS"})
        self.assertGreaterEqual(self.sample_df["year"].nunique(), 9)
        self.assertGreaterEqual(self.sample_df["imd_grade"].nunique(), 6)
        self.assertTrue({"early", "middle", "late"}.issubset(set(self.sample_df["lifecycle_phase"])))

        # Must strictly exclude 8 pilot rows and 2 MICHAUNG ambiguous rows
        pilot_ids = set(
            self.manifest_df[self.manifest_df["archive_availability_status"] == "AVAILABLE_VERIFIED"][
                "imd_source_record_id"
            ]
        )
        michaung_ambig_ids = set(
            self.manifest_df[self.manifest_df["matching_status"] == "AMBIGUOUS"][
                "imd_source_record_id"
            ]
        )
        sample_ids = set(self.sample_df["imd_source_record_id"])
        self.assertTrue(sample_ids.isdisjoint(pilot_ids))
        self.assertTrue(sample_ids.isdisjoint(michaung_ambig_ids))

    def test_allowed_statuses_and_no_download_conflation(self) -> None:
        allowed = {
            "AVAILABLE_VERIFIED",
            "UNAVAILABLE_VERIFIED",
            "AVAILABILITY_NOT_CHECKED",
            "PENDING_MANUAL_REVIEW",
        }
        self.assertTrue(set(self.results_df["final_availability_status"]).issubset(allowed))
        self.assertEqual(self.feasibility["downloaded_count_in_sample"], 0)
        # Manifest remains untouched (815 unchecked, 8 pilot verified, 2 michaung pending)
        self.assertEqual(
            int((self.manifest_df["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()),
            815,
        )

    def test_catalog_entry_matching_tolerance_and_equal_offset_ambiguity(self) -> None:
        target = dt.datetime(2024, 10, 13, 12, 0, 0, tzinfo=dt.timezone.utc)
        entries_3dr = [
            {"identifier": "3RIMG_13OCT2024_1145_L1C_SGP_V01R00.h5", "updated_utc": "2024-10-13T11:45:00Z"},
            {"identifier": "3RIMG_13OCT2024_1215_L1C_SGP_V01R00.h5", "updated_utc": "2024-10-13T12:15:00Z"},
        ]
        m_tie = match_catalog_entries(target, entries_3dr, tolerance_minutes=30)
        self.assertEqual(m_tie["status"], "AMBIGUOUS")

        entries_out = [
            {"identifier": "TOO_FAR.h5", "updated_utc": "2024-10-13T12:31:00Z"},
        ]
        m_out = match_catalog_entries(target, entries_out, tolerance_minutes=30)
        self.assertEqual(m_out["status"], "NO_MATCH")

    def test_feasibility_json_valid_strict(self) -> None:
        s = json.dumps(self.feasibility, allow_nan=False)
        self.assertIsInstance(s, str)

    def test_phase3a1_sample_rationales_and_policy_comparison(self) -> None:
        # Every sample target's selection_rationale must include its exact imd_grade and lifecycle_phase
        for _, row in self.sample_df.iterrows():
            rationale = str(row["selection_rationale"])
            self.assertIn(str(row["imd_grade"]), rationale)
            self.assertIn(str(row["lifecycle_phase"]), rationale)

        # Policy comparison CSV must preserve all 3 policies (A=-15, B=+15, C=both)
        comp_path = Path("reports/mosdac/phase3a1_matching_policy_comparison.csv")
        self.assertTrue(comp_path.exists())
        comp_df = pd.read_csv(comp_path)
        self.assertEqual(list(comp_df["policy_id"]), ["A", "B", "C"])

        # All 4 INSAT-3DR sample targets remain PENDING_MANUAL_REVIEW in Phase 3A results
        insat3dr_res = self.results_df[self.results_df["candidate_satellite"] == "INSAT-3DR"]
        self.assertEqual(len(insat3dr_res), 4)
        self.assertTrue((insat3dr_res["final_availability_status"] == "PENDING_MANUAL_REVIEW").all())


if __name__ == "__main__":
    unittest.main()
