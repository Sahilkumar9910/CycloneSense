"""Automated Phase 2 validation tests for the full 37-cyclone MOSDAC acquisition manifest."""

from __future__ import annotations

import hashlib
import json
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.generate_full_manifest import match_satellite_observation_to_target

MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
SELECTION_CSV = Path("data/interim/selected_cyclones_classification_identity_checked.csv")
BEST_TRACK_CSV = Path("data/processed/best_track.csv")
STATS_JSON = Path("reports/mosdac/acquisition_statistics.json")
PER_CYCLONE_CSV = Path("reports/mosdac/per_cyclone_acquisition_summary.csv")
STAGE_DIST_CSV = Path("reports/mosdac/intensity_stage_distribution.csv")

EXPECTED_PILOT_NPZ_SHA16 = {
    "2023_03_20230606_000000_INSAT3D_20x20.npz": "84940e82810183aa",
    "2023_03_20230611_000000_INSAT3D_20x20.npz": "cb859548e6e8a6cf",
    "2023_03_20230612_030000_INSAT3D_20x20.npz": "d3e9f393a59ef8d3",
    "2023_03_20230619_000000_INSAT3D_20x20.npz": "575b2352f82f4895",
    "2025_02_20250529_001500_INSAT3DR_20x20.npz": "74aee436aa4c0924",
    "2025_02_20250529_031500_INSAT3DR_20x20.npz": "bd5c5ee17c9eda0d",
    "2025_02_20250529_181500_INSAT3DR_20x20.npz": "f870365544592822",
    "2025_02_20250530_061500_INSAT3DR_20x20.npz": "15268a697bfded75",
}


class TestFullManifestPhase2(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = pd.read_csv(MANIFEST_CSV)
        cls.selection = pd.read_csv(SELECTION_CSV)
        cls.best_track = pd.read_csv(BEST_TRACK_CSV)
        with open(STATS_JSON, "r", encoding="utf-8") as f:
            cls.stats = json.load(f)

    def test_37_cyclones_and_825_imd_observations_reconciled(self) -> None:
        self.assertEqual(self.selection["cyclone_id"].nunique(), 37)
        self.assertEqual(self.manifest["cyclone_id"].nunique(), 37)
        self.assertEqual(set(self.manifest["cyclone_id"]), set(self.selection["cyclone_id"]))

        bt_37 = self.best_track[self.best_track["cyclone_id"].isin(self.selection["cyclone_id"])]
        self.assertEqual(len(bt_37), 825)
        self.assertEqual(len(self.manifest), 825)
        self.assertEqual(self.manifest["imd_source_record_id"].nunique(), 825)

    def test_every_manifest_record_maps_to_real_imd_observation_no_fabrication(self) -> None:
        bt_by_id = {f"bt_row_{int(idx)}": row for idx, row in self.best_track.iterrows()}
        for _, mrow in self.manifest.iterrows():
            rec_id = mrow["imd_source_record_id"]
            self.assertIn(rec_id, bt_by_id)
            src = bt_by_id[rec_id]
            self.assertEqual(str(mrow["cyclone_id"]), str(src["cyclone_id"]))
            self.assertAlmostEqual(float(mrow["imd_latitude"]), float(src["latitude"]), places=6)
            self.assertAlmostEqual(float(mrow["imd_longitude"]), float(src["longitude"]), places=6)
            src_ts = pd.to_datetime(src["timestamp_utc"], utc=True).strftime("%Y-%m-%d %H:%M:%S UTC")
            self.assertEqual(mrow["imd_timestamp_utc"], src_ts)
            # Target matches actual IMD timestamp (no synthetic/interpolated targets)
            self.assertEqual(mrow["satellite_target_timestamp_utc"], mrow["imd_timestamp_utc"])

    def test_unknown_identities_preserved_and_no_cross_cyclone_matching(self) -> None:
        # 13 systems in the 37 pool have UNKNOWN validated_name
        unknown_cids = set(
            self.selection[self.selection["identity_status"] == "UNKNOWN_NAME"]["cyclone_id"]
        ) | {"2019_11", "2021_08", "2024_06", "2024_09", "2024_13"}
        sub = self.manifest[self.manifest["cyclone_id"].isin(unknown_cids)]
        self.assertTrue((sub["cyclone_name"] == "UNKNOWN").all())

        # No verified satellite filename assigned to more than 1 target row
        assigned_files = self.manifest["satellite_filename"].dropna()
        self.assertEqual(len(assigned_files), 8)
        self.assertEqual(assigned_files.nunique(), 8)

    def test_pilot_satellite_timestamps_preserved_and_unchecked_remain_null(self) -> None:
        verified = self.manifest[self.manifest["archive_availability_status"] == "AVAILABLE_VERIFIED"]
        self.assertEqual(len(verified), 8)
        self.assertEqual((verified["matching_status"] == "MATCHED").sum(), 8)

        # INSAT-3DR 2025 timestamps retain actual +15 min offsets
        v_2025 = verified[verified["cyclone_id"] == "2025_02"]
        self.assertEqual(len(v_2025), 4)
        self.assertTrue((v_2025["satellite_offset_minutes"] == 15.0).all())
        self.assertTrue(
            all(ts.endswith(":15:00 UTC") for ts in v_2025["satellite_observation_timestamp_utc"])
        )

        # Unchecked rows have AVAILABILITY_NOT_CHECKED and strictly null filenames/timestamps
        unchecked = self.manifest[
            self.manifest["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED"
        ]
        self.assertEqual(len(unchecked), 815)
        self.assertTrue(unchecked["satellite_filename"].isna().all())
        self.assertTrue(unchecked["satellite_observation_timestamp_utc"].isna().all())
        self.assertTrue(unchecked["product_identifier"].isna().all())

        # Conflicting duplicate IMD rows for 2023_09 detected as AMBIGUOUS / PENDING_MANUAL_REVIEW
        ambig = self.manifest[self.manifest["matching_status"] == "AMBIGUOUS"]
        self.assertEqual(len(ambig), 2)
        self.assertTrue((ambig["cyclone_id"] == "2023_09").all())
        self.assertTrue((ambig["archive_availability_status"] == "PENDING_MANUAL_REVIEW").all())

    def test_satellite_matching_tolerance_and_equal_offset_ambiguity(self) -> None:
        # Outside ±30 min rejected
        out = match_satellite_observation_to_target(
            "2025-05-29 00:00:00 UTC",
            [{"satellite_observation_timestamp_utc": "2025-05-29 00:31:00 UTC"}],
            tolerance_minutes=30,
        )
        self.assertEqual(out["matching_status"], "UNMATCHED")

        # Equal-offset competing satellite observations flagged AMBIGUOUS
        amb = match_satellite_observation_to_target(
            "2025-05-29 00:00:00 UTC",
            [
                {"satellite_observation_timestamp_utc": "2025-05-28 23:45:00 UTC", "id": "A"},
                {"satellite_observation_timestamp_utc": "2025-05-29 00:15:00 UTC", "id": "B"},
            ],
            tolerance_minutes=30,
        )
        self.assertEqual(amb["matching_status"], "AMBIGUOUS")
        self.assertIsNone(amb["matched_record"])

    def test_reports_json_valid_and_pilot_files_unchanged(self) -> None:
        self.assertTrue(PER_CYCLONE_CSV.exists())
        self.assertTrue(STAGE_DIST_CSV.exists())
        serialized = json.dumps(self.stats, allow_nan=False)
        self.assertIsInstance(serialized, str)

        # Verify all 8 raw HDF5 files and 8 NPZ crops remain unchanged
        raw_h5 = list(Path("data/raw/mosdac").glob("*.h5"))
        self.assertEqual(len(raw_h5), 8)
        for fname, exp_sha in EXPECTED_PILOT_NPZ_SHA16.items():
            p = Path("data/processed/mosdac_pilot/crops") / fname
            self.assertTrue(p.exists())
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest()[:16], exp_sha)

    def test_phase2_1_pilot_notes_candidate_vs_actual_and_michaung(self) -> None:
        # 1-3. All 4 BIPARJOY (2023_03) and all 4 2025_02 pilot notes describe actual satellite without false fallback wording
        verified = self.manifest[self.manifest["archive_availability_status"] == "AVAILABLE_VERIFIED"]
        self.assertEqual(len(verified), 8)

        bip = verified[verified["cyclone_id"] == "2023_03"]
        self.assertEqual(len(bip), 4)
        self.assertTrue((bip["satellite"] == "INSAT-3D").all())
        self.assertTrue((bip["product_identifier"] == "3DIMG_L1C_SGP").all())
        self.assertTrue((bip["satellite_offset_minutes"] == 0.0).all())
        self.assertEqual(
            set(bip["satellite_filename"]),
            {
                "3DIMG_06JUN2023_0000_L1C_SGP_V01R00_B346.h5",
                "3DIMG_11JUN2023_0000_L1C_SGP_V01R00_B346.h5",
                "3DIMG_12JUN2023_0300_L1C_SGP_V01R00_B346.h5",
                "3DIMG_19JUN2023_0000_L1C_SGP_V01R00_B346.h5",
            },
        )
        for note in bip["review_notes"]:
            self.assertIn("primary candidate INSAT-3D (3DIMG_L1C_SGP)", note)
            self.assertNotIn("INSAT-3DR", note)
            self.assertNotIn("fallback", note.lower())

        sys25 = verified[verified["cyclone_id"] == "2025_02"]
        self.assertEqual(len(sys25), 4)
        self.assertTrue((sys25["satellite"] == "INSAT-3DR").all())
        self.assertTrue((sys25["product_identifier"] == "3RIMG_L1C_SGP").all())
        self.assertTrue((sys25["satellite_offset_minutes"] == 15.0).all())
        self.assertEqual(
            set(sys25["satellite_filename"]),
            {
                "3RIMG_29MAY2025_0015_L1C_SGP_V01R00_B346.h5",
                "3RIMG_29MAY2025_0315_L1C_SGP_V01R00_B346.h5",
                "3RIMG_29MAY2025_1815_L1C_SGP_V01R00_B346.h5",
                "3RIMG_30MAY2025_0615_L1C_SGP_V01R00_B346.h5",
            },
        )
        for note in sys25["review_notes"]:
            self.assertIn("primary candidate INSAT-3DR (3RIMG_L1C_SGP)", note)
            self.assertNotIn("INSAT-3D (", note)
            self.assertNotIn("fallback", note.lower())

        # 4. Candidate vs actual fields remain distinct across all 817 non-verified rows
        non_verified = self.manifest[self.manifest["archive_availability_status"] != "AVAILABLE_VERIFIED"]
        self.assertEqual(len(non_verified), 817)
        self.assertTrue(non_verified["candidate_satellite"].notna().all())
        self.assertTrue(non_verified["candidate_product_identifier"].notna().all())
        self.assertTrue(non_verified["satellite"].isna().all())
        self.assertTrue(non_verified["product_identifier"].isna().all())

        # 5. MICHAUNG (2023_09) duplicate records remain AMBIGUOUS / PENDING_MANUAL_REVIEW
        michaung_dup = self.manifest[
            (self.manifest["cyclone_id"] == "2023_09")
            & (self.manifest["imd_timestamp_utc"] == "2023-12-01 00:00:00 UTC")
        ]
        self.assertEqual(len(michaung_dup), 2)
        self.assertTrue((michaung_dup["matching_status"] == "AMBIGUOUS").all())
        self.assertTrue((michaung_dup["archive_availability_status"] == "PENDING_MANUAL_REVIEW").all())
        per_cyc = pd.read_csv(PER_CYCLONE_CSV)
        m_row = per_cyc[per_cyc["cyclone_id"] == "2023_09"].iloc[0]
        self.assertEqual(int(m_row["imd_observation_count"]), 34)
        self.assertEqual(int(m_row["duplicate_0h_count"]), 1)
        self.assertEqual(int(m_row["ambiguous_count"]), 2)
        self.assertEqual(int(m_row["pending_manual_review"]), 2)

        # 6-8. Unique record IDs and remaining 815 targets AVAILABILITY_NOT_CHECKED
        self.assertEqual(self.manifest["imd_source_record_id"].nunique(), 825)
        self.assertEqual(
            int((self.manifest["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()),
            815,
        )

    def test_phase2_2_pilot_crop_notes_and_actual_npz_dimensions(self) -> None:
        # No review note anywhere in the manifest may contain '20x20'
        self.assertFalse(
            self.manifest["review_notes"].astype(str).str.contains("20x20", case=False).any()
        )

        crops_meta = pd.read_csv("data/processed/mosdac_pilot/pilot_crops_metadata.csv")
        by_h5 = crops_meta.set_index("original_hdf5_filename").to_dict(orient="index")

        verified = self.manifest[self.manifest["archive_availability_status"] == "AVAILABLE_VERIFIED"]
        self.assertEqual(len(verified), 8)

        for _, row in verified.iterrows():
            fname = str(row["satellite_filename"])
            note = str(row["review_notes"])
            self.assertIn("native-resolution storm crop", note)
            self.assertNotIn("20x20", note)

            cmeta = by_h5[fname]
            npz_path = Path(cmeta["crop_npz_path"])
            with np.load(npz_path) as npz:
                actual_h, actual_w = npz["TIR1_BT"].shape
            self.assertEqual(actual_h, int(cmeta["crop_height_px"]))
            self.assertEqual(actual_w, int(cmeta["crop_width_px"]))
            self.assertIn(f"({actual_h}x{actual_w} px)", note)


if __name__ == "__main__":
    unittest.main()
