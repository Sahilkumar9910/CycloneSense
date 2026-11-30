"""Tests for Phase 3B.3 Batch 1 controlled downloader, budget guard, and HDF5 validation."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

from src.data.download_phase3b3_batch1 import (
    BATCH1_RAW_DIR,
    HARD_BUDGET_BYTES,
    MANIFEST_CSV,
    OUT_LEDGER_CSV,
    OUT_SHA256_TXT,
    OUT_SUMMARY_JSON,
    PREFLIGHT_JSON,
    VERIFICATION_CSV,
    run_batch1_preflight_checks,
    validate_downloaded_hdf5_granule,
)


class TestPhase3B3Batch1Download(unittest.TestCase):
    def test_preflight_enforces_no_truncation_and_acad10_exclusion(self) -> None:
        def _fake_ok_day(prod: str, d_str: str) -> dict:
            return {"ok": True, "entries": [{}] * 48, "total_results": 48, "error": ""}

        df, summary = run_batch1_preflight_checks(day_fetcher=_fake_ok_day)
        self.assertEqual(len(df), 15)
        self.assertNotIn("ACAD_10", set(df["academic_seq_id"]))
        self.assertNotIn("bt_row_5643", set(df["imd_source_record_id"]))
        self.assertEqual(summary["opensearch_truncated_count"], 0)
        self.assertEqual(summary["excluded_acad10_status"], "AMBIGUOUS_CANDIDATE")

        # Must fail immediately if totalResults > returned entries (truncated feed)
        def _fake_truncated(prod: str, d_str: str) -> dict:
            return {"ok": True, "entries": [{}] * 10, "total_results": 48, "error": ""}

        with self.assertRaises(RuntimeError):
            run_batch1_preflight_checks(day_fetcher=_fake_truncated)

        # Must fail if ACAD_10 is artificially flipped to CATALOG_AVAILABLE
        with tempfile.TemporaryDirectory() as tmp:
            bad_csv = Path(tmp) / "ver.csv"
            vdf = pd.read_csv(VERIFICATION_CSV)
            vdf.loc[vdf["academic_seq_id"] == "ACAD_10", "matching_status"] = "CATALOG_AVAILABLE"
            vdf.to_csv(bad_csv, index=False)
            with self.assertRaises(ValueError):
                run_batch1_preflight_checks(verification_csv=bad_csv, day_fetcher=_fake_ok_day)

    def test_validator_rejects_corrupt_or_mismatched_hdf5_and_budget_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bad_h5 = Path(tmp) / "bad.h5"
            bad_h5.write_bytes(b"")  # 0-byte file must fail
            fake_row = pd.Series(
                {
                    "satellite_platform": "INSAT-3D",
                    "actual_catalog_timestamp_utc": "2018-10-10 06:00:00 UTC",
                    "cyclone_id": "2018_12",
                }
            )
            res0 = validate_downloaded_hdf5_granule(bad_h5, fake_row)
            self.assertEqual(res0["validation_status"], "VALIDATION_FAILED")

            # Missing channels & wrong satellite must fail even if readable HDF5
            small_h5 = Path(tmp) / "small.h5"
            with h5py.File(small_h5, "w") as h5f:
                h5f.attrs["Satellite_Name"] = b"INSAT-3DR"
                h5f.attrs["Processing_Level"] = b"L1C"
                h5f.create_dataset("IMG_TIR1", data=np.zeros((1, 4, 4), dtype=np.uint16))
            res_bad = validate_downloaded_hdf5_granule(small_h5, fake_row)
            self.assertEqual(res_bad["validation_status"], "VALIDATION_FAILED")

        # Strict tight hard limit must fail
        def _fake_ok_day(prod: str, d_str: str) -> dict:
            return {"ok": True, "entries": [{}] * 48, "total_results": 48, "error": ""}

        with self.assertRaises(ValueError):
            run_batch1_preflight_checks(day_fetcher=_fake_ok_day, hard_limit_bytes=100_000_000)

    def test_batch1_download_outputs_reconciled_with_disk(self) -> None:
        if not OUT_SUMMARY_JSON.exists() or not OUT_LEDGER_CSV.exists():
            self.skipTest("Phase 3B.3 Batch 1 download outputs not generated yet.")

        doc = json.loads(OUT_SUMMARY_JSON.read_text(encoding="utf-8"))
        json.dumps(doc, allow_nan=False)
        ledger = pd.read_csv(OUT_LEDGER_CSV)

        self.assertEqual(len(ledger), 15)
        self.assertNotIn("ACAD_10", set(ledger["academic_seq_id"]))
        self.assertTrue(doc["baseline_integrity"]["original_8_plus_phase3b1_12_unchanged"])
        self.assertLessEqual(doc["storage_ledger"]["actual_total_bytes"], HARD_BUDGET_BYTES)
        self.assertEqual(doc["execution_results"]["validated_pass"], 15)
        self.assertEqual(len(list(BATCH1_RAW_DIR.glob("*.h5"))), 15)
        self.assertTrue(OUT_SHA256_TXT.exists())

        # Baseline 825-row manifest completely untouched
        mdf = pd.read_csv(MANIFEST_CSV)
        self.assertEqual(len(mdf), 825)
        self.assertEqual(int((mdf["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)


if __name__ == "__main__":
    unittest.main()
