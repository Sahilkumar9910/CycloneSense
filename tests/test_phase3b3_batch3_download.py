"""Tests for Phase 3B.3 Batch 3 controlled acquisition, ACAD_31 exclusion, HDF5/LUT check, and 5 GB ledger."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import h5py
import numpy as np
import pandas as pd

from src.data.download_phase3b3_batch1 import HARD_BUDGET_BYTES, VERIFICATION_CSV, validate_downloaded_hdf5_granule
from src.data.download_phase3b3_batch2 import BATCH2_RAW_DIR, OUT_CUMULATIVE_LEDGER_CSV, _download_with_retries
from src.data.download_phase3b3_batch3 import (
    BATCH1_RAW_DIR,
    BATCH3_RAW_DIR,
    MANIFEST_CSV,
    OUT_BATCH3_LEDGER_CSV,
    OUT_BATCH3_SHA256_TXT,
    OUT_BATCH3_SUMMARY_JSON,
    compute_file_sha256,
    run_batch3_preflight_checks,
)


class TestPhase3B3Batch3Download(unittest.TestCase):
    def test_exact_16_batch3_auth_acad31_exclusion_and_budget_guard(self) -> None:
        def _fake_ok_day(prod: str, d_str: str) -> dict:
            return {"ok": True, "entries": [{}] * 48, "total_results": 48, "error": ""}

        df, summary = run_batch3_preflight_checks(day_fetcher=_fake_ok_day)
        self.assertEqual(len(df), 16)
        self.assertNotIn("ACAD_31", set(df["academic_seq_id"]))
        self.assertNotIn("bt_row_4642", set(df["imd_source_record_id"]))
        self.assertEqual(summary["excluded_acad31_status"], "AMBIGUOUS_CANDIDATE")
        self.assertEqual(summary["verified_existing_crops_count"], 27)
        self.assertEqual(summary["opensearch_truncated_count"], 0)
        self.assertEqual(int((df["satellite_platform"] == "INSAT-3DR").sum()), 5)
        self.assertTrue((df.loc[df["satellite_platform"] == "INSAT-3DR", "temporal_offset_minutes"] == -15.0).all())

        # Must reject if ACAD_31 is artificially marked CATALOG_AVAILABLE
        with tempfile.TemporaryDirectory() as tmp:
            bad_ver = Path(tmp) / "bad_ver.csv"
            vdf = pd.read_csv(VERIFICATION_CSV)
            vdf.loc[vdf["academic_seq_id"] == "ACAD_31", "matching_status"] = "CATALOG_AVAILABLE"
            vdf.to_csv(bad_ver, index=False)
            with self.assertRaises(ValueError):
                run_batch3_preflight_checks(verification_csv=bad_ver, day_fetcher=_fake_ok_day)

        # Must fail immediately if cumulative budget exceeded
        with self.assertRaises(ValueError):
            run_batch3_preflight_checks(day_fetcher=_fake_ok_day, hard_limit_bytes=2_500_000_000)

    def test_hdf5_lut_rejection_and_retry_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            cdir = tdir / "client"
            cdir.mkdir()
            (cdir / "mdapi.py").write_text("# stub\n", encoding="utf-8")
            dest = tdir / "raw" / "TEST3.h5"
            dest.parent.mkdir()
            cnt = {"n": 0}

            def _fake_run(*args, **kwargs):
                cnt["n"] += 1
                if cnt["n"] == 1:
                    dest.write_bytes(b"corrupt")
                else:
                    with h5py.File(dest, "w") as h5f:
                        h5f.attrs["Satellite_Name"] = b"INSAT-3DR"
                        h5f.attrs["Processing_Level"] = b"L1C"
                        h5f.create_dataset("IMG_TIR1", data=np.zeros((1, 4, 4), dtype=np.uint16))
                return subprocess.CompletedProcess(args=["python", "mdapi.py"], returncode=0, stdout="ok", stderr="")

            with patch("src.data.download_phase3b3_batch2.subprocess.run", side_effect=_fake_run), patch(
                "src.data.download_phase3b3_batch2.time.sleep", return_value=None
            ):
                status, attempts, retries, _, _ = _download_with_retries(
                    client_dir=cdir,
                    prod="3RIMG_L1C_SGP",
                    gid="999",
                    cat_fn="TEST3.h5",
                    dest_path=dest,
                    username="u",
                    password="p",
                    secrets=["u", "p"],
                    auth_verified=True,
                    python_executable="python",
                    max_attempts=3,
                )
            self.assertEqual(status, "DOWNLOADED")
            self.assertEqual(attempts, 2)
            self.assertEqual(len(retries), 1)

            vres = validate_downloaded_hdf5_granule(
                dest,
                pd.Series(
                    {
                        "satellite_platform": "INSAT-3DR",
                        "actual_catalog_timestamp_utc": "2024-11-29 23:45:00 UTC",
                        "cyclone_id": "2024_12",
                    }
                ),
            )
            self.assertEqual(vres["validation_status"], "VALIDATION_FAILED")

    def test_batch3_outputs_sha256_cumulative_ledger_and_prior_preservation(self) -> None:
        if not OUT_BATCH3_SUMMARY_JSON.exists() or not OUT_BATCH3_LEDGER_CSV.exists():
            self.skipTest("Phase 3B.3 Batch 3 download outputs not generated yet.")

        doc = json.loads(OUT_BATCH3_SUMMARY_JSON.read_text(encoding="utf-8"))
        json.dumps(doc, allow_nan=False)
        b3 = pd.read_csv(OUT_BATCH3_LEDGER_CSV)
        cum = pd.read_csv(OUT_CUMULATIVE_LEDGER_CSV)

        self.assertEqual(len(b3), 16)
        self.assertNotIn("ACAD_31", set(b3["academic_seq_id"]))
        self.assertEqual(len(cum), 43)  # 15 Batch 1 + 12 Batch 2 + 16 Batch 3
        self.assertEqual(doc["execution_results"]["validated_pass"], 16)
        self.assertTrue(doc["storage_ledger"]["within_hard_5gb_limit"])
        self.assertLessEqual(doc["storage_ledger"]["combined_additional_bytes"], HARD_BUDGET_BYTES)
        self.assertTrue(doc["protected_asset_integrity"]["all_prior_raw_crops_pilots_and_ledgers_unchanged"])
        self.assertEqual(len(list(BATCH3_RAW_DIR.glob("*.h5"))), 16)
        self.assertEqual(len(list(BATCH2_RAW_DIR.glob("*.h5"))), 12)
        self.assertEqual(len(list(BATCH1_RAW_DIR.glob("*.h5"))), 15)
        self.assertTrue(OUT_BATCH3_SHA256_TXT.exists())

        for _, r in b3.iterrows():
            fp = BATCH3_RAW_DIR / str(r["archive_granule_id"])
            self.assertEqual(compute_file_sha256(fp), str(r["sha256"]).lower())

        mdf = pd.read_csv(MANIFEST_CSV)
        self.assertEqual(len(mdf), 825)
        self.assertEqual(int((mdf["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)


if __name__ == "__main__":
    unittest.main()
