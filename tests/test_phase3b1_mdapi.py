"""Tests for Phase 3B.1 official mdapi.py wrapper, credential safety, and preflight checks."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from src.data.download_phase3b1_mdapi import (
    _sanitize_text,
    load_external_credentials,
    run_controlled_download,
    validate_preflight,
    write_client_config,
)


class TestPhase3B1MdapiAutomation(unittest.TestCase):
    def test_preflight_validates_12_unique_granules_and_external_client(self) -> None:
        df = validate_preflight()
        self.assertEqual(len(df), 12)
        self.assertEqual(df["mosdac_metaid"].nunique(), 12)

    def test_placeholder_credentials_halt_before_authentication_and_keep_secrets_safe(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ext_client = tmp_path / "mosdac_client"
            ext_client.mkdir()
            (ext_client / "mdapi.py").write_text("# dummy official client\n", encoding="utf-8")
            (ext_client / "config.json").write_text(
                json.dumps(
                    {
                        "user_credentials": {
                            "username/email": "your_username",
                            "password": "your_password",
                        }
                    }
                ),
                encoding="utf-8",
            )
            raw_dir = tmp_path / "phase3b_pilot"
            log_csv = tmp_path / "download_log.csv"
            err_log = tmp_path / "download_errors.log"
            sum_md = tmp_path / "download_summary.md"

            with patch.dict(os.environ, {}, clear=False):
                os.environ.pop("MOSDAC_USERNAME", None)
                os.environ.pop("MOSDAC_PASSWORD", None)
                u, p, src = load_external_credentials(ext_client)
                self.assertIsNone(u)
                self.assertIsNone(p)
                self.assertEqual(src, "unavailable")

                with patch("subprocess.run") as mock_sub:
                    res = run_controlled_download(
                        client_dir=ext_client,
                        raw_pilot_dir=raw_dir,
                        out_log_csv=log_csv,
                        out_error_log=err_log,
                        out_summary_md=sum_md,
                    )
                    mock_sub.assert_not_called()

            self.assertTrue(res["auth_halted"])
            self.assertEqual(res["halt_reason"], "MISSING_CREDENTIALS")
            self.assertEqual(res["queued"], 12)
            self.assertEqual(res["downloaded"], 0)
            self.assertEqual(res["validated"], 0)

            log_df = pd.read_csv(log_csv)
            self.assertEqual(len(log_df), 12)
            self.assertTrue((log_df["download_status"] == "STOPPED_MISSING_CREDENTIALS").all())
            cfg = json.loads((ext_client / "config.json").read_text(encoding="utf-8"))
            self.assertEqual(cfg["search_parameters"]["gId"], str(pd.read_csv("reports/mosdac/phase3b1_download_queue.csv").iloc[0]["mosdac_metaid"]))
            self.assertFalse(cfg["download_settings"]["skip_user_input"])
            self.assertTrue(cfg["download_settings"]["generate_error_logs"])

    def test_auth_failure_halts_immediately_without_retrying_or_leaking_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            ext_client = tmp_path / "mosdac_client"
            ext_client.mkdir()
            (ext_client / "mdapi.py").write_text("# dummy official client\n", encoding="utf-8")
            write_client_config(
                client_dir=ext_client,
                dataset_id="3DIMG_L1C_SGP",
                granule_id="3585138",
                raw_pilot_dir=tmp_path / "raw",
                skip_user_input=False,
                username="secret_user_123",
                password="secret_password_xyz",
            )
            fake_proc = unittest.mock.Mock(
                returncode=1,
                stdout="Verifying User Credentials..\nInvalid username or password for secret_user_123! Bearer tok123",
                stderr="",
            )
            with patch("subprocess.run", return_value=fake_proc) as mock_sub:
                res = run_controlled_download(
                    client_dir=ext_client,
                    raw_pilot_dir=tmp_path / "raw",
                    out_log_csv=tmp_path / "log.csv",
                    out_error_log=tmp_path / "err.log",
                    out_summary_md=tmp_path / "sum.md",
                )
                self.assertEqual(mock_sub.call_count, 1)

            self.assertEqual(res["halt_reason"], "AUTH_FAILED")
            self.assertEqual(res["downloaded"], 0)
            self.assertEqual(res["failed"], 1)
            err_txt = (tmp_path / "err.log").read_text(encoding="utf-8")
            sum_txt = (tmp_path / "sum.md").read_text(encoding="utf-8")
            self.assertNotIn("secret_user_123", err_txt)
            self.assertNotIn("secret_password_xyz", err_txt)
            self.assertNotIn("tok123", err_txt)
            self.assertNotIn("secret_user_123", sum_txt)

    def test_sanitize_text_redacts_secrets_and_bearer_tokens(self) -> None:
        out = _sanitize_text("Hello alice! Bearer abc.def-123 pwd=mysecret", ["alice", "mysecret"])
        self.assertNotIn("alice", out)
        self.assertNotIn("mysecret", out)
        self.assertNotIn("abc.def-123", out)


if __name__ == "__main__":
    unittest.main()
