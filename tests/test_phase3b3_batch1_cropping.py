"""Tests for Phase 3B.3 Batch 1 storm-centred cropping, geolocation, Kelvin units, and zero mutation."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import h5py
import numpy as np
import pandas as pd

from src.data.crop_phase3b3_batch1 import (
    ACADEMIC_SEL_CSV,
    BATCH1_CROP_OUT_DIR,
    BATCH1_RAW_DIR,
    BATCH1_VIZ_DIR,
    MANIFEST_CSV,
    ORIG_CROP_DIR,
    ORIG_RAW_DIR,
    OUT_CROP_LEDGER_CSV,
    OUT_CROP_SUMMARY_JSON,
    P3B1_CROP_DIR,
    P3B1_RAW_DIR,
    REPO_ROOT,
)


class TestPhase3B3Batch1Cropping(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not OUT_CROP_LEDGER_CSV.exists() or not OUT_CROP_SUMMARY_JSON.exists():
            raise unittest.SkipTest("Batch 1 crop ledger/summary not generated yet.")
        cls.crop_df = pd.read_csv(OUT_CROP_LEDGER_CSV)
        cls.summary = json.loads(OUT_CROP_SUMMARY_JSON.read_text(encoding="utf-8"))
        cls.manifest_df = pd.read_csv(MANIFEST_CSV)
        cls.acad_df = pd.read_csv(ACADEMIC_SEL_CSV)

    def test_exact_imd_linkage_and_protected_asset_immutability(self) -> None:
        self.assertEqual(len(self.crop_df), 15)
        self.assertTrue((self.crop_df["crop_status"] == "CROPPED_AND_QC_PASS").all())
        self.assertNotIn("ACAD_10", set(self.crop_df["academic_sample_id"]))
        self.assertTrue(self.summary["protected_asset_integrity"]["all_raw_pilots_manifest_and_ledger_unchanged"])

        # Protected counts unchanged on disk
        self.assertEqual(len(list(ORIG_RAW_DIR.glob("*.h5"))), 8)
        self.assertEqual(len(list(ORIG_CROP_DIR.glob("*.npz"))), 8)
        self.assertEqual(len(list(P3B1_RAW_DIR.glob("*.h5"))), 12)
        self.assertEqual(len(list(P3B1_CROP_DIR.glob("*.npz"))), 12)
        self.assertEqual(len(list(BATCH1_RAW_DIR.glob("*.h5"))), 15)
        self.assertEqual(len(self.manifest_df), 825)

        acad_map = {str(r["academic_seq_id"]): r for _, r in self.acad_df.iterrows()}
        man_map = {str(r["imd_source_record_id"]): r for _, r in self.manifest_df.iterrows()}
        for _, cr in self.crop_df.iterrows():
            sid = str(cr["academic_sample_id"])
            rid = str(cr["imd_source_record_id"])
            self.assertEqual(str(acad_map[sid]["imd_source_record_id"]), rid)
            self.assertEqual(str(man_map[rid]["cyclone_id"]), str(cr["cyclone_id"]))
            self.assertAlmostEqual(float(cr["centre_latitude"]), float(man_map[rid]["imd_latitude"]), places=4)
            self.assertAlmostEqual(float(cr["centre_longitude"]), float(man_map[rid]["imd_longitude"]), places=4)
            self.assertEqual(str(cr["imd_target_timestamp"]), str(man_map[rid]["imd_timestamp_utc"]))

    def test_geolocation_crop_bounds_native_dimensions_and_kelvin_units(self) -> None:
        json.dumps(self.summary, allow_nan=False)
        self.assertEqual(self.summary["cropping_results"]["total_visual_qc_pngs"], 60)
        self.assertEqual(len(list(BATCH1_VIZ_DIR.glob("*.png"))), 60)

        for _, cr in self.crop_df.iterrows():
            # Centre strictly inside native 20x20 crop
            self.assertTrue(bool(cr["centre_inside_crop"]))
            h_px = int(cr["crop_height_px"])
            w_px = int(cr["crop_width_px"])
            self.assertGreater(h_px, 500)
            self.assertGreater(w_px, 500)
            self.assertNotEqual(h_px, 224)
            self.assertNotEqual(w_px, 224)

            cy = int(cr["centre_pixel_row_crop"])
            cx = int(cr["centre_pixel_col_crop"])
            self.assertTrue(0 <= cy < h_px)
            self.assertTrue(0 <= cx < w_px)

            # Geographic extent matches 20x20 deg box
            self.assertAlmostEqual(float(cr["geo_lat_max"]) - float(cr["geo_lat_min"]), 20.0, delta=0.25)
            self.assertAlmostEqual(float(cr["geo_lon_max"]) - float(cr["geo_lon_min"]), 20.0, delta=0.25)
            self.assertEqual(str(cr["channel_names"]), "TIR1_BT,TIR2_BT,WV_BT")
            self.assertEqual(str(cr["units"]), "K")

            # Verify saved NPZ contents, shapes, valid_mask accounting, no labels/metadata leaked, and LUT calibration equivalence
            npz_path = REPO_ROOT / str(cr["crop_npz_path"])
            self.assertTrue(npz_path.exists())
            with np.load(npz_path) as npz:
                self.assertEqual(sorted(npz.files), ["TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask"])
                self.assertAlmostEqual(float(npz["lat_1d"][cy]), float(cr["centre_latitude"]), delta=0.05)
                self.assertAlmostEqual(float(npz["lon_1d"][cx]), float(cr["centre_longitude"]), delta=0.05)

                vmask = npz["valid_mask"]
                self.assertEqual(vmask.shape, (h_px, w_px))
                valid_pct = (int(np.count_nonzero(vmask)) / vmask.size) * 100.0
                self.assertAlmostEqual(valid_pct, float(cr["overall_valid_pct"]), places=3)

                for ch in ("TIR1_BT", "TIR2_BT", "WV_BT"):
                    arr = npz[ch]
                    self.assertEqual(arr.shape, (h_px, w_px))
                    vals = arr[np.isfinite(arr)]
                    self.assertGreater(vals.size, 0)
                    self.assertGreaterEqual(float(vals.min()), 150.0)
                    self.assertLessEqual(float(vals.max()), 350.0)

        # Spot-check LUT calibration equivalence on first granule against raw HDF5 (proving zero double-calibration)
        first = self.crop_df.iloc[0]
        raw_h5 = BATCH1_RAW_DIR / str(first["satellite_filename"])
        with h5py.File(raw_h5, "r") as h5f, np.load(REPO_ROOT / str(first["crop_npz_path"])) as npz:
            lut = np.asarray(h5f["IMG_TIR1_TEMP"][:], dtype=np.float32)
            cy_c, cx_c = int(first["centre_pixel_row_crop"]), int(first["centre_pixel_col_crop"])
            cy_f, cx_f = int(first["centre_pixel_row_full"]), int(first["centre_pixel_col_full"])
            raw_val = int(h5f["IMG_TIR1"][0, cy_f, cx_f])
            expected_k = float(lut[raw_val])
            self.assertAlmostEqual(float(npz["TIR1_BT"][cy_c, cx_c]), expected_k, places=4)


if __name__ == "__main__":
    unittest.main()
