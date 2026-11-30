"""Phase 5D.2 External Upload Negative Testing & Live Server Resilience Verification."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np

from src.dashboard.server import create_server
from src.data.download_phase3b3_batch1 import compute_file_sha256
from src.models.explore_phase3e_cnn import OUT_METRICS_CNN_JSON, _snapshot_all_protected_through_phase3d
from src.models.inference_pipeline import OUT_PHASE4A_BUNDLE_JOBLIB
from src.models.train_classical_baselines import OUT_METRICS_42_JSON

TAUKTAE_REL = Path("data/processed/mosdac_phase3b_pilot/crops/2021_02_20210517_000000_INSAT3D_20x20.npz")
TAUKTAE_SHA256 = "c0573a38a1f23df6ea85c2eacac3ab2e6437c3cba2d1292683d652657ef6db04"
FROZEN_PHASE4A_BUNDLE_SHA256 = "c33178f4929788d9ebfd6421579b2260ef07d66105dbc8ab94647d9809a8a8bc"

VALID_TAUKTAE_HEADERS = {
    "Content-Type": "application/octet-stream",
    "X-Filename": "2021_02_20210517_000000_INSAT3D_20x20.npz",
    "X-Centre-Lat": "18.5",
    "X-Centre-Lon": "71.5",
    "X-Centre-Source-Category": "IMD_BEST_TRACK",
    "X-Centre-Source-Ref": "IMD Best Track bt_row_5808 (cyclone_id=2021_02 Tauktae, 2021-05-17 00:00:00 UTC; Phase 3B.1 P3B1_03)",
}


def _reject_non_rfc(token: str) -> None:
    raise ValueError(f"Non-RFC-8259 JSON token: {token!r}")


def _strict_json_loads(raw_text: str) -> Any:
    return json.loads(raw_text, parse_constant=_reject_non_rfc)


def _post_upload(base_url: str, body: bytes, headers: dict[str, str]) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(f"{base_url}/api/predict/upload", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req) as resp:
            status = int(resp.status)
            raw = resp.read().decode("utf-8")
            return status, _strict_json_loads(raw)
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        return int(err.code), _strict_json_loads(raw)


def _check_health_strict(base_url: str) -> bool:
    with urllib.request.urlopen(f"{base_url}/api/health") as resp:
        if resp.status != 200:
            return False
        obj = _strict_json_loads(resp.read().decode("utf-8"))
        return obj.get("status") == "ok"


def run_12_case_matrix(base_url: str) -> list[dict[str, Any]]:
    """Execute all 12 Phase 5D.2 upload cases using real Tauktae fixture + temp negative fixtures."""
    tauktae_bytes = TAUKTAE_REL.read_bytes()
    results: list[dict[str, Any]] = []

    def record(case_id: int, name: str, expected: str, body: bytes, hdrs: dict[str, str]) -> dict[str, Any]:
        status, payload = _post_upload(base_url, body, hdrs)
        healthy = _check_health_strict(base_url)
        entry = {
            "case_id": case_id,
            "case_name": name,
            "expected": expected,
            "http_status": status,
            "strict_json": True,
            "server_healthy_after": healthy,
            "validation_status": payload.get("input_validation_status"),
            "error_message": payload.get("error", ""),
            "payload": payload,
        }
        results.append(entry)
        return entry

    # 1. Valid Tauktae fixture with documented IMD provenance
    record(1, "Valid Tauktae fixture with documented IMD provenance", "ACCEPT", tauktae_bytes, dict(VALID_TAUKTAE_HEADERS))

    # 2. Missing centre latitude
    h2 = {k: v for k, v in VALID_TAUKTAE_HEADERS.items() if k != "X-Centre-Lat"}
    record(2, "Missing centre latitude", "REJECT", tauktae_bytes, h2)

    # 3. Missing centre longitude
    h3 = {k: v for k, v in VALID_TAUKTAE_HEADERS.items() if k != "X-Centre-Lon"}
    record(3, "Missing centre longitude", "REJECT", tauktae_bytes, h3)

    # 4. Missing centre source category
    h4 = {k: v for k, v in VALID_TAUKTAE_HEADERS.items() if k != "X-Centre-Source-Category"}
    record(4, "Missing centre source category", "REJECT", tauktae_bytes, h4)

    # 5. Missing centre source reference
    h5 = {k: v for k, v in VALID_TAUKTAE_HEADERS.items() if k != "X-Centre-Source-Ref"}
    record(5, "Missing centre source reference", "REJECT", tauktae_bytes, h5)

    # 6. Unsupported source category
    h6 = {**VALID_TAUKTAE_HEADERS, "X-Centre-Source-Category": "UNVERIFIED_WEB_GUESS"}
    record(6, "Unsupported source category", "REJECT", tauktae_bytes, h6)

    # 7. Latitude outside crop bounds (Tauktae crop lat bounds: 8.50742..28.47624)
    h7 = {**VALID_TAUKTAE_HEADERS, "X-Centre-Lat": "35.0"}
    record(7, "Latitude outside crop bounds", "REJECT", tauktae_bytes, h7)

    # 8. Longitude outside crop bounds (Tauktae crop lon bounds: 61.50604..81.48644)
    h8 = {**VALID_TAUKTAE_HEADERS, "X-Centre-Lon": "92.0"}
    record(8, "Longitude outside crop bounds", "REJECT", tauktae_bytes, h8)

    # 9. Corrupted NPZ archive
    record(9, "Corrupted NPZ archive", "REJECT", b"NOT_A_VALID_ZIP_NPZ_ARCHIVE_BYTES", dict(VALID_TAUKTAE_HEADERS))

    # 10-12: Temporary synthetic structural defects (never modifying original Tauktae)
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        base_h, base_w = 100, 100
        base_payload = {
            "TIR1_BT": np.full((base_h, base_w), 255.0, dtype=np.float32),
            "TIR2_BT": np.full((base_h, base_w), 253.0, dtype=np.float32),
            "WV_BT": np.full((base_h, base_w), 235.0, dtype=np.float32),
            "lat_1d": np.linspace(8.5, 28.5, base_h, dtype=np.float64),
            "lon_1d": np.linspace(61.5, 81.5, base_w, dtype=np.float64),
            "valid_mask": np.ones((base_h, base_w), dtype=bool),
        }

        # 10. Missing required channel (WV_BT dropped)
        p10 = td_p / "missing_wv.npz"
        np.savez(p10, **{k: v for k, v in base_payload.items() if k != "WV_BT"})
        record(10, "Missing required channel (WV_BT)", "REJECT", p10.read_bytes(), {**VALID_TAUKTAE_HEADERS, "X-Filename": "missing_wv.npz"})

        # 11. Incorrect channel dimensions (TIR2_BT shape mismatch 90x90 vs 100x100)
        p11 = td_p / "bad_dims.npz"
        bad_dims = dict(base_payload)
        bad_dims["TIR2_BT"] = np.full((90, 90), 253.0, dtype=np.float32)
        np.savez(p11, **bad_dims)
        record(11, "Incorrect channel dimensions", "REJECT", p11.read_bytes(), {**VALID_TAUKTAE_HEADERS, "X-Filename": "bad_dims.npz"})

        # 12. Invalid coordinate arrays (lat_1d out of [-90, 90] and length mismatch / NaN)
        p12 = td_p / "bad_coords.npz"
        bad_coords = dict(base_payload)
        lat_bad = np.linspace(8.5, 28.5, base_h, dtype=np.float64)
        lat_bad[0] = np.nan
        bad_coords["lat_1d"] = lat_bad
        np.savez(p12, **bad_coords)
        record(12, "Invalid coordinate arrays (NaN in lat_1d)", "REJECT", p12.read_bytes(), {**VALID_TAUKTAE_HEADERS, "X-Filename": "bad_coords.npz"})

    return results


class TestPhase5D2ExternalUploadNegative(unittest.TestCase):
    """Verify all 12 external upload accept/reject cases, server resilience, strict JSON, and invariance."""

    def test_external_upload_negative_matrix_and_invariance(self) -> None:
        self.assertEqual(compute_file_sha256(TAUKTAE_REL), TAUKTAE_SHA256)
        self.assertEqual(compute_file_sha256(OUT_PHASE4A_BUNDLE_JOBLIB), FROZEN_PHASE4A_BUNDLE_SHA256)

        server, _ = create_server(host="127.0.0.1", port=0)
        port = int(server.server_address[1])
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        base_url = f"http://127.0.0.1:{port}"
        try:
            records = run_12_case_matrix(base_url)
        finally:
            server.shutdown()
            server.server_close()

        self.assertEqual(len(records), 12)

        # Case 1: Valid Tauktae fixture accepted with exact Phase 4D external & score labels
        c1 = records[0]
        self.assertEqual(c1["http_status"], 200)
        self.assertTrue(c1["server_healthy_after"])
        p1 = c1["payload"]
        self.assertEqual(p1["input_validation_status"], "PASSED")
        self.assertEqual(p1["evaluation_scope"], "EXTERNAL INPUT")
        self.assertFalse(p1["is_in_sample"])
        sc = p1["storm_centre_assumption"]
        self.assertEqual(sc["centre_source_category"], "IMD_BEST_TRACK")
        self.assertEqual(sc["centre_verification_status"], "USER_DOCUMENTED_NOT_INDEPENDENTLY_VERIFIED")
        self.assertIn("not independently verified", sc["centre_provenance"].lower())
        self.assertFalse(sc["midpoint_fallback_permitted"])
        self.assertEqual(p1["score_label"], "Raw averaged tree-vote proportions")
        self.assertIn("NOT calibrated confidence estimates", p1["raw_score_note"])
        self.assertEqual(p1["secondary_comparison"]["score_label"], "Uncalibrated model probability estimates")
        self.assertIn("uncalibrated_probability_estimates", p1["secondary_comparison"])

        # Cases 2..12: All negative cases strictly rejected cleanly with HTTP 400 & server healthy
        for c in records[1:]:
            self.assertEqual(c["http_status"], 400, f"Case {c['case_id']} ({c['case_name']}) expected 400, got {c['http_status']}")
            self.assertEqual(c["validation_status"], "REJECTED")
            self.assertTrue(len(c["error_message"]) > 10)
            self.assertTrue(c["server_healthy_after"])

        # Verify original fixture, persisted model bundle, metrics, and protected files untouched
        self.assertEqual(compute_file_sha256(TAUKTAE_REL), TAUKTAE_SHA256)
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
