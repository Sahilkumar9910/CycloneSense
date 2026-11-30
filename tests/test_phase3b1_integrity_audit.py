"""Automated unit tests executing and verifying the Phase 3B.1 final integrity audit."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import pandas as pd

from src.data.verify_phase3b1_integrity import (
    OUT_AUDIT_MD,
    OUT_CAL_CSV,
    OUT_GEO_CSV,
    OUT_PILOT_JSON,
    run_final_integrity_audit,
)


class TestPhase3B1FinalIntegrityAudit(unittest.TestCase):
    def test_reproducible_integrity_audit_passes_all_four_checks(self) -> None:
        audit = run_final_integrity_audit()
        self.assertTrue(OUT_CAL_CSV.exists())
        self.assertTrue(OUT_GEO_CSV.exists())
        self.assertTrue(OUT_PILOT_JSON.exists())
        self.assertTrue(OUT_AUDIT_MD.exists())

        s = audit["phase3b1_summary"]
        self.assertEqual(s["total_calibration_checks"], 36)
        self.assertEqual(s["calibration_passed"], 36)
        self.assertEqual(s["max_abs_diff_k"], 0.0)
        self.assertFalse(s["double_calibration_any"])

        self.assertEqual(s["total_geolocation_checks"], 12)
        self.assertEqual(s["geolocation_passed"], 12)
        self.assertLess(s["max_corner_discrepancy_deg"], 0.01)
        self.assertLessEqual(s["max_viz_center_diff_km"], 0.002)
        self.assertTrue(s["temporal_separation_all_ok"])

        bw = audit["boundary_and_warning_audit"]
        self.assertTrue(bw["warnings_preserved_honestly"])
        self.assertEqual(bw["phase3b1_hdf5_validation_counts"]["FAIL"], 0)
        self.assertFalse(bw["michaung_included"])
        self.assertFalse(bw["remaining_815_targets_downloaded"])
        self.assertTrue(bw["original_8_pilot_hdf5_all_pass"])
        self.assertTrue(bw["original_8_pilot_npz_all_pass"])

        cal_df = pd.read_csv(OUT_CAL_CSV)
        geo_df = pd.read_csv(OUT_GEO_CSV)
        self.assertTrue((cal_df["verification_status"] == "PASS").all())
        self.assertTrue((geo_df["verification_status"] == "PASS").all())
        json.dumps(audit, allow_nan=False)


if __name__ == "__main__":
    unittest.main()
