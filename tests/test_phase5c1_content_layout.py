"""Phase 5C.1 Regression Tests: Dashboard Content Consistency, Score Semantics, Layout & Invariance."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from src.dashboard.server import DASHBOARD_DIR, DASHBOARD_RESEARCH_WARNING, create_server
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import OUT_PHASE4A_BUNDLE_JOBLIB
from src.models.train_classical_baselines import OUT_METRICS_42_JSON
from tests.test_phase4_app import _make_synthetic_valid_npz

FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"


class TestPhase5C1ContentAndLayout(unittest.TestCase):
    """Verify Phase 5C.1 text consistency, score semantics, responsive CSS, 7 modules, and invariance."""

    def test_no_outdated_midpoint_fallback_or_generic_score_wording(self) -> None:
        index_html = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
        app_js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")
        styles_css = (DASHBOARD_DIR / "styles.css").read_text(encoding="utf-8")

        # Issue 1: Midpoint fallback claim removed & exact Phase 4D limitation wording present
        self.assertNotIn("fall back to the crop coordinate midpoint", app_js)
        self.assertNotIn("Assumes known storm centre", index_html)
        self.assertIn(
            "Feature extraction and inference require accurate prior knowledge of storm-centre latitude/longitude. "
            "External uploads must provide coordinates within crop bounds and documented source provenance. "
            "Automatic crop-midpoint fallback is disabled. User-supplied coordinates are documented but are not independently verified.",
            app_js,
        )

        # Issue 2: Exact RF and LogReg score descriptions present; stale warning text absent
        self.assertNotIn("Emitted scores are RAW uncalibrated model class scores", app_js)
        self.assertNotIn("Emitted scores are RAW uncalibrated model class scores", DASHBOARD_RESEARCH_WARNING)
        self.assertIn(
            "Random Forest outputs raw averaged tree-vote proportions. "
            "Logistic Regression outputs uncalibrated model probability estimates. "
            "Neither has undergone probability calibration, and neither should be interpreted as calibrated confidence.",
            DASHBOARD_RESEARCH_WARNING,
        )
        self.assertIn("Raw Averaged Tree-Vote Proportions (Random Forest)", app_js)
        self.assertIn("Uncalibrated Model Probability Estimates (Logistic Regression)", app_js)

        # Issue 3 & 4: All 7 modules + responsive layout rules intact
        for mod_id in (
            "mod-overview",
            "mod-explorer",
            "mod-inference",
            "mod-comparison",
            "mod-explainability",
            "mod-dataset",
            "mod-limitations",
        ):
            self.assertIn(mod_id, index_html)
        for render_fn in (
            "renderOverview()",
            "renderExplorer()",
            "renderInferenceShell()",
            "renderComparison()",
            "renderExplainability()",
            "renderDataset()",
            "renderLimitations()",
        ):
            self.assertIn(render_fn, app_js)
        self.assertIn("@media (max-width: 1440px)", styles_css)
        self.assertIn("overflow-wrap: anywhere", styles_css)
        self.assertIn("overflow-x: clip", styles_css)

    def test_live_api_warnings_and_provenance_consistent(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            ov = json.loads(urllib.request.urlopen(f"{base}/api/overview").read().decode("utf-8"))
            self.assertIn("Random Forest outputs raw averaged tree-vote proportions.", ov["warning"])
            self.assertIn("Logistic Regression outputs uncalibrated model probability estimates.", ov["warning"])
            self.assertNotIn("RAW uncalibrated model class scores", ov["warning"])

            req_s = urllib.request.Request(
                f"{base}/api/predict/sample",
                data=json.dumps({"academic_sample_id": "ACAD_21"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            pred_s = json.loads(urllib.request.urlopen(req_s).read().decode("utf-8"))
            self.assertEqual(pred_s["research_prototype_warning"], DASHBOARD_RESEARCH_WARNING)
            self.assertEqual(pred_s["score_label"], "Raw averaged tree-vote proportions")
            self.assertEqual(pred_s["secondary_comparison"]["score_label"], "Uncalibrated model probability estimates")
            self.assertEqual(pred_s["storm_centre_assumption"]["centre_source_category"], "IMD_BEST_TRACK")

            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "ext.npz"
                _make_synthetic_valid_npz(p, size_hw=(100, 100))
                req_u = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=p.read_bytes(),
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "ext.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                        "X-Centre-Source-Category": "VERIFIED_SATELLITE_ANALYSIS",
                        "X-Centre-Source-Ref": "Phase 5C.1 test fix",
                    },
                    method="POST",
                )
                pred_u = json.loads(urllib.request.urlopen(req_u).read().decode("utf-8"))
                self.assertEqual(pred_u["research_prototype_warning"], DASHBOARD_RESEARCH_WARNING)
                self.assertEqual(
                    pred_u["storm_centre_assumption"]["centre_verification_status"],
                    "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED",
                )
        finally:
            server.shutdown()
            server.server_close()

    def test_frozen_metrics_model_bundle_hash_and_protected_files_unchanged(self) -> None:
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
