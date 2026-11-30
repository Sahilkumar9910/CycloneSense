"""Phase 5B Regression Tests: Strict RFC 8259 JSON Serialization and Initialization Fix."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from src.dashboard.server import _sanitize_for_json, create_server
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import OUT_PHASE4A_BUNDLE_JOBLIB
from src.models.train_classical_baselines import OUT_METRICS_42_JSON
from tests.test_phase4_app import _make_synthetic_valid_npz

FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"


def _reject_non_rfc_constant(token: str) -> None:
    raise ValueError(f"Non-RFC-8259 JSON constant encountered: {token!r}")


def _strict_parse(raw: str) -> object:
    return json.loads(raw, parse_constant=_reject_non_rfc_constant)


class TestPhase5BStrictJsonSerialization(unittest.TestCase):
    """Verify RFC 8259 compliance across sanitizer, server endpoints, and research invariance."""

    def test_sanitize_for_json_handles_non_finite_and_preserves_valid_types(self) -> None:
        payload = {
            "nan_py": float("nan"),
            "nan_np": np.nan,
            "pos_inf": float("inf"),
            "neg_inf": float("-inf"),
            "np_inf": np.inf,
            "nested": {
                "list_vals": [1.5, float("nan"), -float("inf"), None, True, False, "NaN"],
                "tuple_vals": (0, np.int64(7), np.float64(2.25), float("inf")),
            },
            "finite_zero": 0,
            "finite_float": -12.345,
            "flag_true": True,
            "flag_false": False,
            "text": "INSAT-3D",
            "null_val": None,
        }

        sanitized = _sanitize_for_json(payload)
        self.assertIsNone(sanitized["nan_py"])
        self.assertIsNone(sanitized["nan_np"])
        self.assertIsNone(sanitized["pos_inf"])
        self.assertIsNone(sanitized["neg_inf"])
        self.assertIsNone(sanitized["np_inf"])

        nested_list = sanitized["nested"]["list_vals"]
        self.assertEqual(nested_list[0], 1.5)
        self.assertIsNone(nested_list[1])
        self.assertIsNone(nested_list[2])
        self.assertIsNone(nested_list[3])
        self.assertIs(nested_list[4], True)
        self.assertIs(nested_list[5], False)
        self.assertEqual(nested_list[6], "NaN")

        nested_tuple = sanitized["nested"]["tuple_vals"]
        self.assertEqual(nested_tuple[:3], [0, 7, 2.25])
        self.assertIsNone(nested_tuple[3])

        self.assertEqual(sanitized["finite_zero"], 0)
        self.assertEqual(sanitized["finite_float"], -12.345)
        self.assertIs(sanitized["flag_true"], True)
        self.assertIs(sanitized["flag_false"], False)
        self.assertEqual(sanitized["text"], "INSAT-3D")
        self.assertIsNone(sanitized["null_val"])

        raw = json.dumps(sanitized, allow_nan=False)
        parsed = _strict_parse(raw)
        self.assertIsNone(parsed["nan_py"])

        # Bypassing sanitization with allow_nan=False must raise ValueError
        with self.assertRaises(ValueError):
            json.dumps({"unsafe": float("nan")}, allow_nan=False)
        with self.assertRaises(ValueError):
            json.dumps({"unsafe_inf": float("inf")}, allow_nan=False)

    def test_all_dashboard_endpoints_emit_strict_rfc8259_json(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            for ep in (
                "/api/health",
                "/api/overview",
                "/api/samples",
                "/api/model-comparison",
                "/api/explainability",
                "/api/dataset-explorer",
            ):
                with urllib.request.urlopen(base + ep) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Content-Type"), "application/json; charset=utf-8")
                    raw = resp.read().decode("utf-8")
                    parsed = _strict_parse(raw)
                    if ep == "/api/explainability":
                        self.assertNotIn(": NaN", raw)
                        self.assertNotIn("Infinity", raw)
                        rf_recs = parsed["feature_stability"]["RandomForestClassifier"]
                        self.assertEqual(len(rf_recs), 15)
                        for rec in rf_recs:
                            self.assertIsNone(rec["coef_D_mean"])
                            self.assertIsNone(rec["coef_ESCS+_mean"])
                            self.assertIsNone(rec["coef_D_sign_consistent_3folds"])
                            self.assertIsNone(rec["coef_ESCS+_sign_consistent_3folds"])
                        lr_recs = parsed["feature_stability"]["LogisticRegression"]
                        self.assertEqual(len(lr_recs), 15)
                        self.assertIsInstance(lr_recs[0]["coef_D_mean"], float)

            # POST /api/predict/sample (in-sample demonstration behaviour preserved)
            req_s = urllib.request.Request(
                f"{base}/api/predict/sample",
                data=json.dumps({"academic_sample_id": "ACAD_21"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req_s) as resp:
                self.assertEqual(resp.status, 200)
                self.assertEqual(resp.headers.get("Content-Type"), "application/json; charset=utf-8")
                res_s = _strict_parse(resp.read().decode("utf-8"))
                self.assertEqual(res_s["evaluation_scope"], "IN-SAMPLE DEMONSTRATION")
                self.assertEqual(res_s["predicted_class"], "ESCS+")

            # POST /api/predict/upload (valid & rejected payloads return strict JSON)
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "ext.npz"
                _make_synthetic_valid_npz(p, size_hw=(120, 120))
                req_u = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=p.read_bytes(),
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "ext.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                        "X-Centre-Source-Category": "VERIFIED_SATELLITE_ANALYSIS",
                        "X-Centre-Source-Ref": "Phase 5B test fix",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req_u) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertEqual(resp.headers.get("Content-Type"), "application/json; charset=utf-8")
                    res_u = _strict_parse(resp.read().decode("utf-8"))
                    self.assertEqual(res_u["evaluation_scope"], "EXTERNAL INPUT")

                req_bad = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=p.read_bytes(),
                    headers={"Content-Type": "application/octet-stream", "X-Filename": "ext.npz"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req_bad)
                self.assertEqual(ctx.exception.code, 400)
                self.assertEqual(ctx.exception.headers.get("Content-Type"), "application/json; charset=utf-8")
                err_obj = _strict_parse(ctx.exception.read().decode("utf-8"))
                self.assertEqual(err_obj["input_validation_status"], "REJECTED")
        finally:
            server.shutdown()
            server.server_close()

    def test_frozen_model_bundle_metrics_and_protected_files_invariant(self) -> None:
        self.assertEqual(compute_file_sha256(OUT_PHASE4A_BUNDLE_JOBLIB), FROZEN_PHASE4A_BUNDLE_SHA256)
        m42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))["primary_6class"]["models"]
        self.assertEqual(m42["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.2108)
        self.assertEqual(m42["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"], 0.1967)
        self.assertEqual(m42["SVC"]["pooled_oof_metrics"]["macro_f1"], 0.1500)
        self.assertEqual(m42["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.0588)
        mcnn = json.loads(OUT_METRICS_CNN_JSON.read_text(encoding="utf-8"))["pooled_oof_metrics"]
        self.assertEqual(mcnn["macro_f1"], 0.1376)
        self.assertEqual(len(_snapshot_all_protected_through_phase3d()), 210)


if __name__ == "__main__":
    unittest.main()
