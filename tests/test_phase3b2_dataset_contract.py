"""Tests for Phase 3B.2 dataset contract, deterministic IDs, label/temporal policies, and group splits."""

from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.data.build_pilot_dataset_index import (
    OUT_INDEX_CSV,
    OUT_LABEL_DIST_CSV,
    OUT_SPLITS_CSV,
    assign_temporal_role,
    build_pilot_dataset_index,
    make_deterministic_sample_id,
    map_imd_grade_to_class,
)
from src.data.validate_pilot_dataset import validate_pilot_dataset


class TestPhase3B2DatasetContract(unittest.TestCase):
    def test_deterministic_sample_ids_and_reproducible_index_generation(self) -> None:
        id1 = make_deterministic_sample_id("2024_09", "bt_row_6207", "earlier_minus15", 14436141)
        id2 = make_deterministic_sample_id("2024_09", "bt_row_6207", "earlier_minus15", 14436141)
        self.assertEqual(id1, id2)
        self.assertEqual(id1, "CYC_2024_09_bt_row_6207_M15_14436141")

        # Build into temp directory and confirm exact reproducibility against committed artifacts
        with tempfile.TemporaryDirectory() as tmp:
            tpath = Path(tmp)
            idx_a, dist_a, spl_a = build_pilot_dataset_index(
                out_index_csv=tpath / "idx.csv",
                out_label_dist_csv=tpath / "dist.csv",
                out_splits_csv=tpath / "spl.csv",
            )
            self.assertEqual((tpath / "idx.csv").read_text(encoding="utf-8"), OUT_INDEX_CSV.read_text(encoding="utf-8"))
            self.assertEqual((tpath / "dist.csv").read_text(encoding="utf-8"), OUT_LABEL_DIST_CSV.read_text(encoding="utf-8"))
            self.assertEqual((tpath / "spl.csv").read_text(encoding="utf-8"), OUT_SPLITS_CSV.read_text(encoding="utf-8"))
            self.assertEqual(len(idx_a), 12)
            self.assertEqual(len(dist_a), 7)
            self.assertEqual(len(spl_a), 37)

    def test_label_mapping_and_unknown_grade_handling(self) -> None:
        self.assertEqual(map_imd_grade_to_class("D"), ("D", "D", 0))
        self.assertEqual(map_imd_grade_to_class("Cs"), ("Cs", "CS", 2))
        self.assertEqual(map_imd_grade_to_class("ESCS"), ("ESCS", "ESCS+", 5))
        self.assertEqual(map_imd_grade_to_class("SuCS"), ("SuCS", "ESCS+", 5))
        self.assertEqual(map_imd_grade_to_class("SUCS"), ("SUCS", "ESCS+", 5))
        self.assertEqual(map_imd_grade_to_class("UNKNOWN"), ("UNKNOWN", "UNKNOWN", -1))
        self.assertEqual(map_imd_grade_to_class(None), ("UNKNOWN", "UNKNOWN", -1))
        self.assertEqual(map_imd_grade_to_class("WEIRD_GRADE"), ("WEIRD_GRADE", "UNKNOWN", -1))

    def test_temporal_role_assignment_and_3dr_candidate_separation(self) -> None:
        # INSAT-3D exact/near target
        self.assertEqual(
            assign_temporal_role(
                0.0,
                "2016-05-19 12:00:05 UTC",
                "2016-05-19 12:26:55 UTC",
                "2016-05-19 12:00:00 UTC",
            ),
            "EXACT_OR_NEAR_TARGET",
        )
        # INSAT-3DR -15m physically brackets T0
        self.assertEqual(
            assign_temporal_role(
                -15.0,
                "2024-10-13 11:45:33 UTC",
                "2024-10-13 12:12:27 UTC",
                "2024-10-13 12:00:00 UTC",
            ),
            "BRACKETS_TARGET_TIME",
        )
        # INSAT-3DR +15m physically post-T0
        self.assertEqual(
            assign_temporal_role(
                15.0,
                "2024-10-13 12:15:33 UTC",
                "2024-10-13 12:42:27 UTC",
                "2024-10-13 12:00:00 UTC",
            ),
            "POST_TARGET",
        )
        # Missing bounds -> UNKNOWN_TEMPORAL_ROLE
        self.assertEqual(assign_temporal_role(-15.0, None, None, "2024-10-13 12:00:00 UTC"), "UNKNOWN_TEMPORAL_ROLE")

    def test_pilot_index_integrity_split_isolation_and_zero_source_mutation(self) -> None:
        res = validate_pilot_dataset(out_report_md=None)
        self.assertEqual(res["status"], "PASS")
        self.assertEqual(res["index_rows"], 12)
        self.assertEqual(res["unique_imd_targets"], 8)
        self.assertEqual(res["unique_pilot_cyclones"], 8)
        self.assertEqual(res["split_total_cyclones"], 37)
        self.assertEqual(res["errors"], [])

        splits_df = pd.read_csv(OUT_SPLITS_CSV)
        train_cids = set(splits_df[splits_df["proposed_split"] == "train"]["cyclone_id"])
        val_cids = set(splits_df[splits_df["proposed_split"] == "val"]["cyclone_id"])
        test_cids = set(splits_df[splits_df["proposed_split"] == "test"]["cyclone_id"])
        self.assertEqual(len(train_cids & val_cids), 0)
        self.assertEqual(len(train_cids & test_cids), 0)
        self.assertEqual(len(val_cids & test_cids), 0)

    def test_validator_detects_missing_crop_missing_channel_and_bad_kelvin_units(self) -> None:
        idx_df = pd.read_csv(OUT_INDEX_CSV)
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)

            # 1. Missing crop file
            bad_missing = idx_df.copy()
            bad_missing.loc[0, "crop_file_path"] = str(tmp_path / "does_not_exist.npz")
            p1 = tmp_path / "bad_missing.csv"
            bad_missing.to_csv(p1, index=False)
            r1 = validate_pilot_dataset(index_csv=p1, out_report_md=None)
            self.assertEqual(r1["status"], "FAIL")
            self.assertTrue(any("Missing crop NPZ file" in e for e in r1["errors"]))

            # 2. Missing channel inside NPZ
            bad_npz = tmp_path / "missing_ch.npz"
            np.savez(
                bad_npz,
                TIR1_BT=np.full((10, 10), 250.0, dtype=np.float32),
                valid_mask=np.ones((10, 10), dtype=bool),
            )
            bad_ch = idx_df.copy()
            bad_ch.loc[0, "crop_file_path"] = str(bad_npz)
            bad_ch.loc[0, "crop_height"] = 10
            bad_ch.loc[0, "crop_width"] = 10
            p2 = tmp_path / "bad_ch.csv"
            bad_ch.to_csv(p2, index=False)
            r2 = validate_pilot_dataset(index_csv=p2, out_report_md=None)
            self.assertEqual(r2["status"], "FAIL")
            self.assertTrue(any("missing channels" in e for e in r2["errors"]))

            # 3. Non-Kelvin units / uncalibrated values
            bad_u = idx_df.copy()
            bad_u.loc[0, "channel_units"] = "C"
            p3 = tmp_path / "bad_units.csv"
            bad_u.to_csv(p3, index=False)
            r3 = validate_pilot_dataset(index_csv=p3, out_report_md=None)
            self.assertEqual(r3["status"], "FAIL")
            self.assertTrue(any("expected 'K'" in e for e in r3["errors"]))

        # Confirm zero modification to baseline manifest and Phase 3B.1 pilot inventory
        m_df = pd.read_csv("data/interim/mosdac_manifest.csv")
        self.assertEqual(len(m_df), 825)
        self.assertEqual(int((m_df["archive_availability_status"] == "AVAILABILITY_NOT_CHECKED").sum()), 815)


if __name__ == "__main__":
    unittest.main()
