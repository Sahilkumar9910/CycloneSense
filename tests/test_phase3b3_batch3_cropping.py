"""Tests for Phase 3B.3 Batch 3 cropping, signed temporal offset titles, LUT calibration, and 43-record reconciliation."""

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
    MANIFEST_CSV,
    ORIG_CROP_DIR,
    ORIG_RAW_DIR,
    P3B1_CROP_DIR,
    P3B1_RAW_DIR,
    REPO_ROOT,
)
from src.data.crop_phase3b3_batch2 import BATCH2_CROP_OUT_DIR, BATCH2_RAW_DIR
from src.data.crop_phase3b3_batch3 import (
    BATCH3_RAW_DIR,
    BATCH3_VIZ_DIR,
    OUT_ALL_COMBINED_JSON,
    OUT_B3_CROP_LEDGER_CSV,
    OUT_B3_CROP_SUMMARY_JSON,
    OUT_B3_VISUAL_QC_MD,
)


class TestPhase3B3Batch3Cropping(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not OUT_B3_CROP_LEDGER_CSV.exists() or not OUT_B3_CROP_SUMMARY_JSON.exists():
            raise unittest.SkipTest("Batch 3 crop ledger/summary not generated yet.")
        cls.crop_df = pd.read_csv(OUT_B3_CROP_LEDGER_CSV)
        cls.summary = json.loads(OUT_B3_CROP_SUMMARY_JSON.read_text(encoding="utf-8"))
        cls.combined = json.loads(OUT_ALL_COMBINED_JSON.read_text(encoding="utf-8"))
        cls.manifest_df = pd.read_csv(MANIFEST_CSV)
        cls.acad_df = pd.read_csv(ACADEMIC_SEL_CSV)

    def test_linkage_offset_convention_viz_metadata_and_immutability(self) -> None:
        self.assertEqual(len(self.crop_df), 16)
        self.assertNotIn("ACAD_31", set(self.crop_df["academic_sample_id"]))
        self.assertTrue((self.crop_df["crop_status"] == "CROPPED_AND_QC_PASS").all())
        self.assertTrue(self.summary["protected_asset_integrity"]["all_prior_raw_crops_pilots_and_ledgers_unchanged"])

        # Prior assets strictly untouched
        self.assertEqual(len(list(ORIG_RAW_DIR.glob("*.h5"))), 8)
        self.assertEqual(len(list(ORIG_CROP_DIR.glob("*.npz"))), 8)
        self.assertEqual(len(list(P3B1_RAW_DIR.glob("*.h5"))), 12)
        self.assertEqual(len(list(P3B1_CROP_DIR.glob("*.npz"))), 12)
        self.assertEqual(len(list(BATCH1_RAW_DIR.glob("*.h5"))), 15)
        self.assertEqual(len(list((BATCH1_CROP_OUT_DIR / "crops").glob("*.npz"))), 15)
        self.assertEqual(len(list(BATCH2_RAW_DIR.glob("*.h5"))), 12)
        self.assertEqual(len(list((BATCH2_CROP_OUT_DIR / "crops").glob("*.npz"))), 12)
        self.assertEqual(len(list(BATCH3_RAW_DIR.glob("*.h5"))), 16)
        self.assertEqual(len(self.manifest_df), 825)

        # Signed temporal offset convention: sat_obs - IMD_target (-15.0 for all 5 INSAT-3DR, 0.0 for all 11 INSAT-3D)
        dr_rows = self.crop_df[self.crop_df["satellite_platform"] == "INSAT-3DR"]
        d_rows = self.crop_df[self.crop_df["satellite_platform"] == "INSAT-3D"]
        self.assertEqual(len(dr_rows), 5)
        self.assertEqual(len(d_rows), 11)
        self.assertTrue((dr_rows["offset_minutes"] == -15.0).all())
        self.assertTrue((d_rows["offset_minutes"] == 0.0).all())

        # Visual QC report & index formatting check (no "+15 min" for -15 min; no raw pandas Series dumps)
        qc_txt = OUT_B3_VISUAL_QC_MD.read_text(encoding="utf-8")
        self.assertIn("-15 min", qc_txt)
        self.assertNotIn("+15 min", qc_txt)
        self.assertNotIn("dtype:", qc_txt)
        vidx = json.loads((BATCH3_VIZ_DIR / "batch3_visualizations_index.json").read_text(encoding="utf-8"))
        self.assertEqual(len(vidx), 64)
        self.assertEqual(len(list(BATCH3_VIZ_DIR.glob("*.png"))), 64)

        man_map = {str(r["imd_source_record_id"]): r for _, r in self.manifest_df.iterrows()}
        acad_map = {str(r["academic_seq_id"]): r for _, r in self.acad_df.iterrows()}
        for _, cr in self.crop_df.iterrows():
            sid = str(cr["academic_sample_id"])
            rid = str(cr["imd_source_record_id"])
            self.assertEqual(str(acad_map[sid]["imd_source_record_id"]), rid)
            self.assertEqual(str(man_map[rid]["cyclone_id"]), str(cr["cyclone_id"]))
            self.assertAlmostEqual(float(cr["centre_latitude"]), float(man_map[rid]["imd_latitude"]), places=4)
            self.assertAlmostEqual(float(cr["centre_longitude"]), float(man_map[rid]["imd_longitude"]), places=4)
            self.assertEqual(str(cr["overall_mosdac_check"]), "WARNING")

    def test_mercator_bounds_kelvin_lut_and_combined_43_reconciliation(self) -> None:
        json.dumps(self.summary, allow_nan=False)
        json.dumps(self.combined, allow_nan=False)

        for _, cr in self.crop_df.iterrows():
            self.assertTrue(bool(cr["centre_inside_crop"]))
            self.assertTrue(bool(cr["orientation_north_up_east_right"]))
            h_px, w_px = int(cr["crop_height_px"]), int(cr["crop_width_px"])
            self.assertGreater(h_px, 500)
            self.assertGreater(w_px, 500)
            self.assertNotEqual(h_px, 224)
            self.assertNotEqual(w_px, 224)
            self.assertAlmostEqual(float(cr["geo_lat_max"]) - float(cr["geo_lat_min"]), 20.0, delta=0.25)
            self.assertAlmostEqual(float(cr["geo_lon_max"]) - float(cr["geo_lon_min"]), 20.0, delta=0.25)
            self.assertEqual(str(cr["channel_names"]), "TIR1_BT,TIR2_BT,WV_BT")
            self.assertEqual(str(cr["units"]), "K")

            npz_path = REPO_ROOT / str(cr["crop_npz_path"])
            with np.load(npz_path) as npz:
                self.assertEqual(sorted(npz.files), ["TIR1_BT", "TIR2_BT", "WV_BT", "lat_1d", "lon_1d", "valid_mask"])
                cy, cx = int(cr["centre_pixel_row_crop"]), int(cr["centre_pixel_col_crop"])
                self.assertAlmostEqual(float(npz["lat_1d"][cy]), float(cr["centre_latitude"]), delta=0.05)
                self.assertAlmostEqual(float(npz["lon_1d"][cx]), float(cr["centre_longitude"]), delta=0.05)
                vm = npz["valid_mask"]
                self.assertAlmostEqual((int(np.count_nonzero(vm)) / vm.size) * 100.0, float(cr["overall_valid_pct"]), places=3)

            raw_h5 = BATCH3_RAW_DIR / str(cr["satellite_filename"])
            with h5py.File(raw_h5, "r") as h5f, np.load(npz_path) as npz:
                cy_c, cx_c = int(cr["centre_pixel_row_crop"]), int(cr["centre_pixel_col_crop"])
                cy_f, cx_f = int(cr["centre_pixel_row_full"]), int(cr["centre_pixel_col_full"])
                for bt_ch, raw_ds, lut_ds in (
                    ("TIR1_BT", "IMG_TIR1", "IMG_TIR1_TEMP"),
                    ("TIR2_BT", "IMG_TIR2", "IMG_TIR2_TEMP"),
                    ("WV_BT", "IMG_WV", "IMG_WV_TEMP"),
                ):
                    lut = np.asarray(h5f[lut_ds][:], dtype=np.float32)
                    raw_val = int(h5f[raw_ds][0, cy_f, cx_f])
                    self.assertAlmostEqual(float(npz[bt_ch][cy_c, cx_c]), float(lut[raw_val]), places=4)

        p3 = self.combined["phase3b3_acquired_and_cropped"]
        self.assertEqual(p3["total_eligible_observations"], 43)
        self.assertEqual(p3["successful_crops"], 43)
        self.assertEqual(p3["failed_crops"], 0)
        self.assertEqual(sum(p3["observation_count_by_class"].values()), 43)
        self.assertLess(p3["unique_cyclone_systems"], 43)
        sep = self.combined["separate_prior_pilot_reconciliation"]
        self.assertEqual(sep["original_pilot"]["unique_imd_observations"], 8)
        self.assertEqual(sep["phase3b1_controlled_pilot"]["hdf5_granules"], 12)
        self.assertEqual(sep["phase3b1_controlled_pilot"]["unique_imd_observations"], 8)


if __name__ == "__main__":
    unittest.main()
