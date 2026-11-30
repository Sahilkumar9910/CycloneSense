"""Tests for Phase 3B.3 Batch 2 controlled download, temporal policy, retry cleanup, and budget ledger."""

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
from src.data.download_phase3b3_batch2 import (
    BATCH1_RAW_DIR,
    BATCH2_RAW_DIR,
    MANIFEST_CSV,
    OUT_BATCH2_LEDGER_CSV,
    OUT_BATCH2_SHA256_TXT,
    OUT_BATCH2_SUMMARY_JSON,
    OUT_CUMULATIVE_LEDGER_CSV,
    _download_with_retries,
    compute_file_sha256,
    run_batch2_preflight_checks,
)


class TestPhase3B3Batch2Download(unittest.TestCase):
    def test_exact_12_batch2_auth_policy_and_rejection_guards(self) -> None:
        def _fake_ok_day(prod: str, d_str: str) -> dict:
            return {"ok": True, "entries": [{}] * 48, "total_results": 48, "error": ""}

        df, summary = run_batch2_preflight_checks(day_fetcher=_fake_ok_day)
        self.assertEqual(len(df), 12)
        self.assertEqual(set(df["classification_label"]), {"SCS", "ESCS+"})
        self.assertEqual(int((df["satellite_platform"] == "INSAT-3DR").sum()), 1)
        self.assertEqual(float(df.loc[df["satellite_platform"] == "INSAT-3DR", "temporal_offset_minutes"].iloc[0]), -15.0)
        self.assertEqual(summary["opensearch_truncated_count"], 0)

        with tempfile.TemporaryDirectory() as tmp:
            # Must reject non-CATALOG_AVAILABLE / AMBIGUOUS candidate
            bad_ver = Path(tmp) / "bad_ver.csv"
            vdf = pd.read_csv(VERIFICATION_CSV)
            vdf.loc[vdf["academic_seq_id"] == "ACAD_17", "matching_status"] = "AMBIGUOUS_CANDIDATE"
            vdf.to_csv(bad_ver, index=False)
            with self.assertRaises(ValueError):
                run_batch2_preflight_checks(verification_csv=bad_ver, day_fetcher=_fake_ok_day)

            # Must reject +15m POST_TARGET INSAT-3DR policy violation
            bad_3dr = Path(tmp) / "bad_3dr.csv"
            vdf2 = pd.read_csv(VERIFICATION_CSV)
            vdf2.loc[vdf2["academic_seq_id"] == "ACAD_28", "temporal_offset_minutes"] = 15.0
            vdf2.loc[vdf2["academic_seq_id"] == "ACAD_28", "temporal_role"] = "POST_TARGET"
            vdf2.to_csv(bad_3dr, index=False)
            with self.assertRaises(ValueError):
                run_batch2_preflight_checks(verification_csv=bad_3dr, day_fetcher=_fake_ok_day)

        # Must reject exceeding 5 GB hard budget
        with self.assertRaises(ValueError):
            run_batch2_preflight_checks(day_fetcher=_fake_ok_day, hard_limit_bytes=1_500_000_000)

    def test_hdf5_lut_validation_and_truncated_cleanup_retry(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            client_dir = tmp_dir / "client"
            client_dir.mkdir()
            (client_dir / "mdapi.py").write_text("# stub\n", encoding="utf-8")
            dest_path = tmp_dir / "raw" / "TEST.h5"
            dest_path.parent.mkdir()

            # Simulate attempt 1 writing truncated invalid HDF5 -> cleaned up -> attempt 2 writing readable HDF5
            call_counter = {"n": 0}

            def _fake_subprocess(*args, **kwargs):
                call_counter["n"] += 1
                if call_counter["n"] == 1:
                    dest_path.write_bytes(b"not-an-hdf5-truncated")
                else:
                    with h5py.File(dest_path, "w") as h5f:
                        h5f.attrs["Satellite_Name"] = b"INSAT-3D"
                        h5f.attrs["Processing_Level"] = b"L1C"
                        h5f.create_dataset("IMG_TIR1", data=np.zeros((1, 4, 4), dtype=np.uint16))
                return subprocess.CompletedProcess(args=["python", "mdapi.py"], returncode=0, stdout="ok", stderr="")

            with patch("src.data.download_phase3b3_batch2.subprocess.run", side_effect=_fake_subprocess), patch(
                "src.data.download_phase3b3_batch2.time.sleep", return_value=None
            ):
                status, attempts, retries, _, auth_ok = _download_with_retries(
                    client_dir=client_dir,
                    prod="3DIMG_L1C_SGP",
                    gid="123",
                    cat_fn="TEST.h5",
                    dest_path=dest_path,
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
            self.assertTrue(auth_ok)

            # Missing LUT datasets must fail validate_downloaded_hdf5_granule even when file is readable HDF5
            fake_row = pd.Series(
                {
                    "satellite_platform": "INSAT-3D",
                    "actual_catalog_timestamp_utc": "2018-11-15 12:00:00 UTC",
                    "cyclone_id": "2018_13",
                }
            )
            vres = validate_downloaded_hdf5_granule(dest_path, fake_row)
            self.assertEqual(vres["validation_status"], "VALIDATION_FAILED")

    def test_batch2_outputs_sha256_cumulative_ledger_and_preservation(self) -> None:
        if not OUT_BATCH2_SUMMARY_JSON.exists() or not OUT_BATCH2_LEDGER_CSV.exists():
            self.skipTest("Phase 3B.3 Batch 2 download outputs not generated yet.")

        doc = json.loads(OUT_BATCH2_SUMMARY_JSON.read_text(encoding="utf-8"))
        json.dumps(doc, allow_nan=False)
        b2 = pd.read_csv(OUT_BATCH2_LEDGER_CSV)
        cum = pd.read_csv(OUT_CUMULATIVE_LEDGER_CSV)

        self.assertEqual(len(b2), 12)
        self.assertGreaterEqual(len(cum), 27)  # 15 Batch 1 + 12 Batch 2 (+ Batch 3 if acquired)
        self.assertEqual(
            int(cum["acquisition_batch"].isin(["BATCH_1_MISSING_CLASSES", "BATCH_2_RARE_AND_BASIN"]).sum()),
            27,
        )
        self.assertEqual(doc["execution_results"]["validated_pass"], 12)
        self.assertTrue(doc["storage_ledger"]["within_hard_5gb_limit"])
        self.assertTrue(doc["protected_asset_integrity"]["batch1_15_and_pilot_20_and_csvs_unchanged"])
        self.assertEqual(len(list(BATCH2_RAW_DIR.glob("*.h5"))), 12)
        self.assertEqual(len(list(BATCH1_RAW_DIR.glob("*.h5"))), 15)
        self.assertTrue(OUT_BATCH2_SHA256_TXT.exists())

        for _, r in b2.iterrows():
            fp = BATCH2_RAW_DIR / str(r["archive_granule_id"])
            self.assertEqual(compute_file_sha256(fp), str(r["sha256"]).lower())

        mdf = pd.read_csv(MANIFEST_CSV)
        self.assertEqual(len(mdf), 825)
        self.assertEqual(int((mdf["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)


if __name__ == "__main__":
    unittest.main()
