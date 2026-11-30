"""Phase 4D Tests: Final Inference Score Semantics, Documented Storm-Centre Provenance, and Immutability."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from src.dashboard.server import DASHBOARD_DIR, create_server
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import (
    OUT_PHASE4A_BUNDLE_JOBLIB,
    SUPPORTED_CENTRE_SOURCE_CATEGORIES,
    InputValidationError,
    predict_from_npz_bytes,
    validate_npz_input,
)
from src.models.train_classical_baselines import OUT_METRICS_42_JSON
from tests.test_phase4_app import _make_synthetic_valid_npz

FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"


class TestPhase4DFinalIntegrity(unittest.TestCase):
    """Validate Phase 4D documented provenance enforcement and score semantics without model/metric drift."""

    def test_missing_or_invalid_centre_provenance_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "crop.npz"
            _make_synthetic_valid_npz(p, size_hw=(120, 120))
            raw = p.read_bytes()

            # Missing centre_source_category rejected
            with self.assertRaises(InputValidationError):
                validate_npz_input(
                    p,
                    centre_lat=15.0,
                    centre_lon=85.0,
                    centre_source_category=None,
                    centre_source_reference="IMD Bulletin 2026-01",
                    require_verified_centre=True,
                )

            # Unsupported centre_source_category rejected
            with self.assertRaises(InputValidationError):
                predict_from_npz_bytes(
                    raw,
                    filename="crop.npz",
                    centre_lat=15.0,
                    centre_lon=85.0,
                    centre_source_category="UNSUPPORTED_GUESS",
                    centre_source_reference="User guess",
                )

            # Missing / whitespace-only source reference rejected
            for bad_ref in (None, "", "   "):
                with self.assertRaises(InputValidationError):
                    predict_from_npz_bytes(
                        raw,
                        filename="crop.npz",
                        centre_lat=15.0,
                        centre_lon=85.0,
                        centre_source_category="IMD_BEST_TRACK",
                        centre_source_reference=bad_ref,
                    )

    def test_valid_documented_sources_audit_record_and_no_auto_verified_user_label(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "ext_crop.npz"
            _make_synthetic_valid_npz(p, size_hw=(120, 120))
            raw = p.read_bytes()
            audit_path = Path(td) / "audit.jsonl"

            for cat in SUPPORTED_CENTRE_SOURCE_CATEGORIES:
                res = predict_from_npz_bytes(
                    raw,
                    filename="ext_crop.npz",
                    centre_lat=15.0,
                    centre_lon=85.0,
                    centre_source_category=cat,
                    centre_source_reference=f"Documented test record for {cat}",
                    evaluation_scope="EXTERNAL INPUT",
                    audit_log_path=audit_path,
                )
                self.assertEqual(res["input_validation_status"], "PASSED")
                sc = res["storm_centre_assumption"]
                self.assertEqual(sc["centre_source_category"], cat)
                self.assertEqual(sc["centre_source_reference"], f"Documented test record for {cat}")
                # User-entered coordinates must NEVER be automatically labeled as verified
                self.assertEqual(sc["centre_verification_status"], "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED")
                self.assertIn("not independently verified", sc["centre_provenance"].lower())
                self.assertFalse(sc["midpoint_fallback_permitted"])

                # Audit record stored in response & JSONL file
                self.assertEqual(res["audit_record"]["centre_source_category"], cat)
                self.assertEqual(
                    res["audit_record"]["centre_verification_status"],
                    "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED",
                )

            logged_lines = audit_path.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(logged_lines), len(SUPPORTED_CENTRE_SOURCE_CATEGORIES))

    def test_academic_imd_provenance_score_labels_and_http_rejection(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1. Academic sample preserves verified IMD Best-Track metadata + exact Task 2 score labels
            req_s = urllib.request.Request(
                f"{base}/api/predict/sample",
                data=json.dumps({"academic_sample_id": "ACAD_01"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            res_s = json.loads(urllib.request.urlopen(req_s).read().decode("utf-8"))
            self.assertEqual(res_s["storm_centre_assumption"]["centre_source_category"], "IMD_BEST_TRACK")
            self.assertEqual(res_s["storm_centre_assumption"]["centre_verification_status"], "VERIFIED_ACADEMIC_IMD_METADATA")
            self.assertIn("Verified IMD Best-Track metadata", res_s["storm_centre_assumption"]["centre_provenance"])

            self.assertEqual(res_s["score_label"], "Raw averaged tree-vote proportions")
            self.assertIn("NOT calibrated confidence estimates", res_s["raw_score_note"])
            self.assertIn("no probability calibration has been performed", res_s["raw_score_note"])

            lr = res_s["secondary_comparison"]
            self.assertEqual(lr["score_label"], "Uncalibrated model probability estimates")
            self.assertIn("uncalibrated_probability_estimates", lr)
            self.assertNotIn("raw_class_scores", lr)
            self.assertNotIn("raw model scores", lr["score_note"].lower())
            self.assertIn("no probability calibration has been performed", lr["score_note"].lower())

            # 2. HTTP upload without source category or reference returns HTTP 400
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "up.npz"
                _make_synthetic_valid_npz(p, size_hw=(120, 120))
                up = p.read_bytes()

                for hdrs in (
                    {"X-Filename": "up.npz", "X-Centre-Lat": "15.0", "X-Centre-Lon": "85.0"},
                    {
                        "X-Filename": "up.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                        "X-Centre-Source-Category": "IMD_BEST_TRACK",
                        "X-Centre-Source-Ref": "",
                    },
                ):
                    req_bad = urllib.request.Request(
                        f"{base}/api/predict/upload",
                        data=up,
                        headers={"Content-Type": "application/octet-stream", **hdrs},
                        method="POST",
                    )
                    with self.assertRaises(urllib.error.HTTPError) as ctx:
                        urllib.request.urlopen(req_bad)
                    self.assertEqual(ctx.exception.code, 400)

                req_ok = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=up,
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "up.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                        "X-Centre-Source-Category": "OTHER_DOCUMENTED_SOURCE",
                        "X-Centre-Source-Ref": "Regional radar/synoptic bulletin fix",
                    },
                    method="POST",
                )
                res_u = json.loads(urllib.request.urlopen(req_ok).read().decode("utf-8"))
                self.assertEqual(res_u["storm_centre_assumption"]["centre_source_category"], "OTHER_DOCUMENTED_SOURCE")
                self.assertEqual(
                    res_u["storm_centre_assumption"]["centre_verification_status"],
                    "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED",
                )

            # 3. Dashboard JS reflects updated labels consistently
            app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")
            for cat in SUPPORTED_CENTRE_SOURCE_CATEGORIES:
                self.assertIn(cat, app_js)
            self.assertIn("Raw Averaged Tree-Vote Proportions (Random Forest)", app_js)
            self.assertIn("Uncalibrated Model Probability Estimates (Logistic Regression)", app_js)
            self.assertNotIn("raw uncalibrated model scores", app_js.lower())
        finally:
            server.shutdown()
            server.server_close()

    def test_bundle_hash_and_frozen_metrics_invariant(self) -> None:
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
