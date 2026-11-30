"""Phase 6 UI Redesign Regression Tests: Light SaaS Theme, Horizontal Nav, 7 Modules, and Invariance."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.request

from src.dashboard.server import DASHBOARD_DIR, create_server
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import OUT_PHASE4A_BUNDLE_JOBLIB
from src.models.train_classical_baselines import OUT_METRICS_42_JSON

FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"


class TestPhase6UIRedesign(unittest.TestCase):
    """Validate light SaaS theme, horizontal top nav, scientific copy, live API contract, and invariance."""

    def test_light_saas_theme_horizontal_nav_and_scientific_integrity(self) -> None:
        html = (DASHBOARD_DIR / "index.html").read_text(encoding="utf-8")
        css = (DASHBOARD_DIR / "styles.css").read_text(encoding="utf-8")
        js = (DASHBOARD_DIR / "app.js").read_text(encoding="utf-8")

        # Light minimalist Vento-inspired palette & taste-skill structure
        for token in ("#E9ECEF", "#F7F8FA", "#FFFFFF", "#111827", "#2563EB", "#EAECEF", "16px"):
            self.assertIn(token, css)

        # Left vertical sidebar navigation + responsive drawer toggle + all 7 modules intact
        self.assertIn('class="sidebar"', html)
        self.assertIn('class="side-nav"', html)
        self.assertIn('id="navToggle"', html)
        for label in (
            "1. Overview",
            "2. Satellite Explorer",
            "3. Intensity Classification",
            "4. Model Comparison",
            "5. Explainability",
            "6. Dataset Explorer",
            "7. Research Limitations",
        ):
            self.assertIn(label, html)
        for mod_id in (
            "mod-overview",
            "mod-explorer",
            "mod-inference",
            "mod-comparison",
            "mod-explainability",
            "mod-dataset",
            "mod-limitations",
        ):
            self.assertIn(mod_id, html)

        # Responsive breakpoints for desktop (1440/1366), tablet (1180), mobile (780)
        self.assertIn("@media (max-width: 1440px)", css)
        self.assertIn("@media (max-width: 1180px)", css)
        self.assertIn("@media (max-width: 780px)", css)

        # Scientific integrity assertions
        self.assertIn("Option A — Academic Sample", js)
        self.assertIn("Option B — External NPZ Upload", js)
        self.assertIn("IN-SAMPLE DEMONSTRATION", js)
        self.assertIn("EXTERNAL INPUT", js)
        self.assertIn("GROUPED CROSS-VALIDATION", js)
        self.assertIn("Random Forest outputs raw averaged tree-vote proportions.", js)
        self.assertIn("Logistic Regression outputs uncalibrated model probability estimates.", js)
        self.assertIn("Automatic crop-midpoint fallback is disabled.", js)
        self.assertNotIn("fall back to the crop coordinate midpoint", js)

    def test_frontend_contract_and_frozen_research_invariance(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            with urllib.request.urlopen(f"{base}/") as resp:
                self.assertEqual(resp.status, 200)
                body = resp.read().decode("utf-8")
                self.assertIn("CycloneSense", body)
                self.assertIn('class="sidebar"', body)
            with urllib.request.urlopen(f"{base}/styles.css") as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("#F7F8FA", resp.read().decode("utf-8"))
            with urllib.request.urlopen(f"{base}/app.js") as resp:
                self.assertEqual(resp.status, 200)
                self.assertIn("renderOverview", resp.read().decode("utf-8"))
        finally:
            server.shutdown()
            server.server_close()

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
