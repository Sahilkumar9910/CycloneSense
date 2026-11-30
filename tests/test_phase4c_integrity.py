"""Phase 4C Inference Integrity, Verified Storm Centre, Score Semantics & Immutability Tests."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

from src.dashboard.server import DASHBOARD_DIR, create_server
from src.data.build_phase3b4_splits import OUT_PRIMARY_42_CSV
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import (
    OUT_PHASE4A_BUNDLE_JOBLIB,
    OUT_PHASE4A_MANIFEST_JSON,
    InputValidationError,
    predict_from_npz,
    predict_from_npz_bytes,
    validate_npz_input,
)
from src.models.train_classical_baselines import OUT_METRICS_42_JSON
from tests.test_phase4_app import _make_synthetic_valid_npz

FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"


class TestPhase4CInferenceIntegrity(unittest.TestCase):
    """Verify Phase 4C corrections without retraining models or altering frozen metrics."""

    def test_persisted_model_bundle_hash_and_frozen_metrics_unchanged(self) -> None:
        actual_sha = compute_file_sha256(OUT_PHASE4A_BUNDLE_JOBLIB)
        self.assertEqual(actual_sha, FROZEN_PHASE4A_BUNDLE_SHA256)
        manifest = json.loads(OUT_PHASE4A_MANIFEST_JSON.read_text(encoding="utf-8"))
        self.assertEqual(manifest["bundle_sha256"], FROZEN_PHASE4A_BUNDLE_SHA256)

        m42 = json.loads(OUT_METRICS_42_JSON.read_text(encoding="utf-8"))["primary_6class"]["models"]
        self.assertEqual(m42["RandomForestClassifier"]["pooled_oof_metrics"]["overall_accuracy"], 0.2143)
        self.assertEqual(m42["RandomForestClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.2108)
        self.assertEqual(m42["LogisticRegression"]["pooled_oof_metrics"]["overall_accuracy"], 0.2143)
        self.assertEqual(m42["LogisticRegression"]["pooled_oof_metrics"]["macro_f1"], 0.1967)
        self.assertEqual(m42["SVC"]["pooled_oof_metrics"]["macro_f1"], 0.1500)
        self.assertEqual(m42["DummyClassifier"]["pooled_oof_metrics"]["macro_f1"], 0.0588)

        mcnn = json.loads(OUT_METRICS_CNN_JSON.read_text(encoding="utf-8"))["pooled_oof_metrics"]
        self.assertEqual(mcnn["macro_f1"], 0.1376)

        snap = _snapshot_all_protected_through_phase3d()
        self.assertEqual(len(snap), 210)

    def test_missing_or_out_of_crop_centre_rejected_and_no_midpoint_fallback(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            p_valid = Path(td) / "valid_crop.npz"
            _make_synthetic_valid_npz(p_valid, size_hw=(120, 120))
            raw_bytes = p_valid.read_bytes()

            # Missing centre_lat / centre_lon must fail classification validation
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_valid, centre_lat=None, centre_lon=None, require_verified_centre=True)
            with self.assertRaises(InputValidationError):
                predict_from_npz(p_valid, centre_lat=None, centre_lon=None)
            with self.assertRaises(InputValidationError):
                predict_from_npz_bytes(raw_bytes, filename="valid_crop.npz", centre_lat=None, centre_lon=None)
            with self.assertRaises(InputValidationError):
                predict_from_npz_bytes(raw_bytes, filename="valid_crop.npz", centre_lat=15.0, centre_lon=None)

            # Out-of-crop coordinates must fail classification validation (lats in [5, 25], lons in [75, 95])
            with self.assertRaises(InputValidationError):
                predict_from_npz(p_valid, centre_lat=30.5, centre_lon=85.0)
            with self.assertRaises(InputValidationError):
                predict_from_npz_bytes(raw_bytes, filename="valid_crop.npz", centre_lat=15.0, centre_lon=99.5)

            # Valid documented centre + provenance succeeds and explicitly disables midpoint fallback
            ok_res = predict_from_npz_bytes(
                raw_bytes,
                filename="valid_crop.npz",
                centre_lat=15.0,
                centre_lon=85.0,
                centre_source_category="VERIFIED_SATELLITE_ANALYSIS",
                centre_source_reference="Phase4C unit test bulletin fix",
                evaluation_scope="EXTERNAL INPUT",
            )
            self.assertEqual(ok_res["input_validation_status"], "PASSED")
            self.assertFalse(ok_res["storm_centre_assumption"]["midpoint_fallback_permitted"])
            self.assertNotEqual(
                ok_res["storm_centre_assumption"]["radial_origin_method"],
                "crop_coordinate_midpoint_fallback",
            )

    def test_insample_vs_external_labels_http_upload_and_ui_copy(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # 1. Academic sample endpoint returns IN-SAMPLE DEMONSTRATION & exact required copy
            req_s = urllib.request.Request(
                f"{base}/api/predict/sample",
                data=json.dumps({"academic_sample_id": "ACAD_21"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            sample_res = json.loads(urllib.request.urlopen(req_s).read().decode("utf-8"))
            self.assertEqual(sample_res["evaluation_scope"], "IN-SAMPLE DEMONSTRATION")
            self.assertTrue(sample_res["is_in_sample"])
            self.assertEqual(
                sample_res["scope_notice"],
                "Demonstration prediction only. This observation was included in model fitting. It is not a held-out test result.",
            )
            self.assertIn("Verified IMD Best-Track metadata", sample_res["storm_centre_assumption"]["centre_provenance"])
            self.assertEqual(sample_res["score_label"], "Raw averaged tree-vote proportions")
            self.assertEqual(sample_res["secondary_comparison"]["score_label"], "Uncalibrated model probability estimates")
            self.assertEqual(sample_res["grouped_cv_reference"]["label"], "GROUPED CROSS-VALIDATION")
            self.assertEqual(sample_res["grouped_cv_reference"]["random_forest_accuracy_pct"], 21.43)
            self.assertEqual(sample_res["grouped_cv_reference"]["random_forest_macro_f1"], 0.2108)
            self.assertEqual(sample_res["grouped_cv_reference"]["logistic_regression_accuracy_pct"], 21.43)
            self.assertEqual(sample_res["grouped_cv_reference"]["logistic_regression_macro_f1"], 0.1967)

            # 2. External upload endpoint rejects missing or out-of-crop centre with HTTP 400
            with tempfile.TemporaryDirectory() as td:
                p_up = Path(td) / "ext_crop.npz"
                _make_synthetic_valid_npz(p_up, size_hw=(120, 120))
                up_bytes = p_up.read_bytes()

                req_no_ctr = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=up_bytes,
                    headers={"Content-Type": "application/octet-stream", "X-Filename": "ext_crop.npz"},
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_miss:
                    urllib.request.urlopen(req_no_ctr)
                self.assertEqual(ctx_miss.exception.code, 400)

                req_oob = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=up_bytes,
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "ext_crop.npz",
                        "X-Centre-Lat": "40.0",
                        "X-Centre-Lon": "85.0",
                    },
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx_oob:
                    urllib.request.urlopen(req_oob)
                self.assertEqual(ctx_oob.exception.code, 400)

                req_ok = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=up_bytes,
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "ext_crop.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                        "X-Centre-Source-Category": "VERIFIED_SATELLITE_ANALYSIS",
                        "X-Centre-Source-Ref": "Unit test satellite fix #1",
                    },
                    method="POST",
                )
                ext_res = json.loads(urllib.request.urlopen(req_ok).read().decode("utf-8"))
                self.assertEqual(ext_res["evaluation_scope"], "EXTERNAL INPUT")
                self.assertFalse(ext_res["is_in_sample"])
                self.assertEqual(
                    ext_res["scope_notice"],
                    "External input. Prediction accuracy is unknown until independently verified against ground truth.",
                )
                self.assertFalse(ext_res["storm_centre_assumption"]["midpoint_fallback_permitted"])

            # 3. Dashboard frontend JS carries required visibility labels
            app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")
            self.assertIn("IN-SAMPLE DEMONSTRATION", app_js)
            self.assertIn("GROUPED CROSS-VALIDATION", app_js)
            self.assertIn("EXTERNAL INPUT", app_js)
            self.assertIn("Raw Averaged Tree-Vote Proportions", app_js)
            self.assertIn("Uncalibrated Model Probability Estimates", app_js)
            self.assertNotIn("Crop midpoint if blank", app_js)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
