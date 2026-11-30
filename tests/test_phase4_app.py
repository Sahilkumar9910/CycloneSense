"""Tests for Phase 4A Inference Pipeline and Phase 4B Research Dashboard Server."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from src.dashboard.server import create_server
from src.data.build_phase3b4_splits import OUT_PRIMARY_42_CSV
from src.data.build_pilot_dataset_index import CLASS_ORDER
from src.features.extract_kelvin_features import FEATURE_COLUMNS
from src.models.explore_phase3e_cnn import _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import (
    OUT_PHASE4A_BUNDLE_JOBLIB,
    OUT_PHASE4A_MANIFEST_JSON,
    InputValidationError,
    load_phase4a_bundle,
    predict_from_npz,
    validate_npz_input,
)


def _make_synthetic_valid_npz(path: Path, nan_pixel: bool = False, missing_mask: bool = False, bad_range: bool = False, size_hw: tuple[int, int] = (120, 120), drop_key: str | None = None) -> None:
    h, w = size_hw
    lats = np.linspace(5.0, 25.0, h)
    lons = np.linspace(75.0, 95.0, w)
    t1 = np.full((h, w), 25.0 if bad_range else 255.0, dtype=np.float32)
    t2 = np.full((h, w), 24.0 if bad_range else 253.0, dtype=np.float32)
    wv = np.full((h, w), 20.0 if bad_range else 235.0, dtype=np.float32)
    if nan_pixel:
        t1[10, 10] = np.nan
    vm = np.ones((h, w), dtype=bool)
    if missing_mask:
        vm[5, 5] = False
    payload = {"TIR1_BT": t1, "TIR2_BT": t2, "WV_BT": wv, "lat_1d": lats, "lon_1d": lons, "valid_mask": vm}
    if drop_key:
        payload.pop(drop_key)
    np.savez(path, **payload)


class TestPhase4InferenceAndDashboard(unittest.TestCase):
    """Validate Phase 4A persistence, strict validation, Phase 4B HTTP routes, and data immutability."""

    def test_phase4a_persisted_bundle_and_real_sample_inference(self) -> None:
        self.assertTrue(OUT_PHASE4A_BUNDLE_JOBLIB.exists(), "Missing persisted Phase 4A joblib bundle")
        self.assertTrue(OUT_PHASE4A_MANIFEST_JSON.exists(), "Missing Phase 4A manifest JSON")

        bundle = load_phase4a_bundle()
        self.assertEqual(bundle["primary_model_name"], "RandomForestClassifier")
        self.assertEqual(bundle["secondary_model_name"], "LogisticRegression")
        self.assertFalse(bundle["cnn_included_in_inference"])
        self.assertEqual(bundle["feature_columns"], FEATURE_COLUMNS)
        self.assertEqual(bundle["class_order"], list(CLASS_ORDER))
        self.assertEqual(bundle["n_observations"], 42)
        self.assertEqual(bundle["n_cyclones"], 30)

        prim = pd.read_csv(OUT_PRIMARY_42_CSV)
        r0 = prim.iloc[0]
        res = predict_from_npz(
            Path(str(r0["crop_npz_path"])),
            centre_lat=float(r0["centre_latitude"]),
            centre_lon=float(r0["centre_longitude"]),
            centre_source_category="IMD_BEST_TRACK",
            centre_source_reference=f"{r0['imd_source_record_id']} | {r0['imd_source_timestamp_utc']}",
            evaluation_scope="IN-SAMPLE DEMONSTRATION",
            bundle=bundle,
        )
        self.assertEqual(res["input_validation_status"], "PASSED")
        self.assertIn(res["predicted_class"], CLASS_ORDER)
        self.assertAlmostEqual(sum(res["raw_class_scores"].values()), 1.0, places=3)
        self.assertIn("NOT calibrated confidence estimates", res["raw_score_note"])
        self.assertIn("NOT FOR OPERATIONAL FORECASTING", res["research_prototype_warning"])
        self.assertEqual(len(res["feature_extraction_summary"]["all_37_features"]), 37)
        self.assertIn(res["secondary_comparison"]["predicted_class"], CLASS_ORDER)

    def test_input_validation_rejects_missing_nan_uncalibrated_and_224_crops(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            td_p = Path(td)
            p_nan = td_p / "nan.npz"
            _make_synthetic_valid_npz(p_nan, nan_pixel=True)
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_nan, centre_lat=15.0, centre_lon=85.0)

            p_mask = td_p / "mask.npz"
            _make_synthetic_valid_npz(p_mask, missing_mask=True)
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_mask, centre_lat=15.0, centre_lon=85.0)

            p_kel = td_p / "celsius.npz"
            _make_synthetic_valid_npz(p_kel, bad_range=True)
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_kel, centre_lat=15.0, centre_lon=85.0)

            p_224 = td_p / "bad224.npz"
            _make_synthetic_valid_npz(p_224, size_hw=(224, 224))
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_224, centre_lat=15.0, centre_lon=85.0)

            p_drop = td_p / "drop_wv.npz"
            _make_synthetic_valid_npz(p_drop, drop_key="WV_BT")
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_drop, centre_lat=15.0, centre_lon=85.0)

            p_txt = td_p / "bad.txt"
            p_txt.write_text("not npz", encoding="utf-8")
            with self.assertRaises(InputValidationError):
                validate_npz_input(p_txt, centre_lat=15.0, centre_lon=85.0)

    def test_dashboard_http_server_endpoints_and_immutability(self) -> None:
        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base = f"http://127.0.0.1:{port}"
        try:
            # Static shell & health
            with urllib.request.urlopen(f"{base}/") as resp:
                self.assertEqual(resp.status, 200)
                html = resp.read().decode("utf-8")
                self.assertIn("CycloneSense", html)
                self.assertIn("RESEARCH PROTOTYPE", html)

            # Overview & Model Comparison exact frozen benchmarks
            ov = json.loads(urllib.request.urlopen(f"{base}/api/overview").read().decode("utf-8"))
            self.assertEqual(ov["dataset_summary"]["n_observations"], 42)
            self.assertEqual(ov["approved_benchmarks"]["random_forest_macro_f1"], 0.2108)
            self.assertEqual(ov["approved_benchmarks"]["logistic_regression_macro_f1"], 0.1967)
            self.assertEqual(ov["approved_benchmarks"]["svc_macro_f1"], 0.1500)
            self.assertEqual(ov["approved_benchmarks"]["cnn_macro_f1"], 0.1376)

            mc = json.loads(urllib.request.urlopen(f"{base}/api/model-comparison").read().decode("utf-8"))
            self.assertEqual(set(mc.keys()), {"primary_6class", "secondary_5class_diagnostic"})
            self.assertEqual(mc["primary_6class"]["models"]["RandomForestClassifier"]["pooled"]["macro_f1"], 0.2108)

            # Dataset Explorer & ACAD_05 exclusion
            de = json.loads(urllib.request.urlopen(f"{base}/api/dataset-explorer").read().decode("utf-8"))
            self.assertEqual(de["acad_05_exclusion"]["academic_sample_id"], "ACAD_05")
            self.assertEqual(de["acad_05_exclusion"]["offset_minutes_recomputed"], 30.0)

            # Real PNG imagery endpoint
            png = urllib.request.urlopen(f"{base}/api/sample/ACAD_21/imagery.png").read()
            self.assertTrue(png.startswith(b"\x89PNG"))

            # POST /api/predict/sample
            req = urllib.request.Request(
                f"{base}/api/predict/sample",
                data=json.dumps({"academic_sample_id": "ACAD_21"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            pred = json.loads(urllib.request.urlopen(req).read().decode("utf-8"))
            self.assertEqual(pred["input_validation_status"], "PASSED")
            self.assertEqual(pred["predicted_class"], "ESCS+")

            # POST /api/predict/upload rejects invalid NaN crop cleanly with HTTP 400
            with tempfile.TemporaryDirectory() as td:
                p_bad = Path(td) / "bad.npz"
                _make_synthetic_valid_npz(p_bad, nan_pixel=True)
                req_bad = urllib.request.Request(
                    f"{base}/api/predict/upload",
                    data=p_bad.read_bytes(),
                    headers={
                        "Content-Type": "application/octet-stream",
                        "X-Filename": "bad.npz",
                        "X-Centre-Lat": "15.0",
                        "X-Centre-Lon": "85.0",
                    },
                    method="POST",
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req_bad)
                self.assertEqual(ctx.exception.code, 400)
                err_payload = json.loads(ctx.exception.read().decode("utf-8"))
                self.assertEqual(err_payload["input_validation_status"], "REJECTED")
        finally:
            server.shutdown()
            server.server_close()

        # Verify all 210 protected artifacts through Phase 3D are unchanged
        snap = _snapshot_all_protected_through_phase3d()
        self.assertEqual(len(snap), 210)


if __name__ == "__main__":
    unittest.main()
