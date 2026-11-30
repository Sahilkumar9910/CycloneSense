"""Phase 3B.2: Build canonical pilot dataset index, label distribution, and cyclone-level split plan."""

from __future__ import annotations

import datetime as dt
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.data.generate_full_manifest import extract_clean_cyclone_name

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("build_pilot_dataset_index")

BEST_TRACK_CSV = Path("data/processed/best_track.csv")
CYCLONE_MASTER_CSV = Path("data/processed/cyclone_master.csv")
SELECTION_CSV = Path("data/interim/selected_cyclones_classification_identity_checked.csv")
FULL_MANIFEST_CSV = Path("data/interim/mosdac_manifest.csv")
PHASE3B1_MANIFEST_CSV = Path("data/interim/mosdac_phase3b1_manifest.csv")
QUEUE_CSV = Path("reports/mosdac/phase3b1_download_queue.csv")
DOWNLOAD_LOG_CSV = Path("reports/mosdac/phase3b1_download_log.csv")
CAL_VER_CSV = Path("reports/mosdac/phase3b1_calibration_verification.csv")
GEO_VER_CSV = Path("reports/mosdac/phase3b1_geolocation_verification.csv")
CROPS_META_CSV = Path("data/processed/mosdac_phase3b_pilot/pilot_crops_metadata.csv")
RAW_PHASE3B_DIR = Path("data/raw/mosdac/phase3b_pilot")

OUT_INDEX_CSV = Path("data/interim/cycloneai_pilot_dataset_index.csv")
OUT_LABEL_DIST_CSV = Path("data/interim/cycloneai_pilot_label_distribution.csv")
OUT_SPLITS_CSV = Path("data/interim/cycloneai_proposed_group_splits.csv")

CLASS_ORDER = ["D", "DD", "CS", "SCS", "VSCS", "ESCS+"]
CLASS_TO_ID = {cls_name: idx for idx, cls_name in enumerate(CLASS_ORDER)}

# Deterministic stratified-group assignment for the 37 audited cyclones:
# Stratifies by max_class_merged across Train (~60%: 22 cyclones), Val (~19%: 7), Test (~21%: 8)
# so every partition contains every intensity class D..ESCS+ and zero cyclone leakage.
PROPOSED_CYCLONE_SPLIT_MAP: dict[str, tuple[str, str]] = {
    # ESCS+ (5 cyclones: 3 train / 1 val / 1 test)
    "2019_02": ("train", "ESCS+ stratum train (BOB Fani, 64 obs)"),
    "2020_01": ("train", "ESCS+ stratum train (BOB AMPHAN, 44 obs)"),
    "2021_02": ("train", "ESCS+ stratum train (AS Tauktae, 6 obs, Phase 3B.1 pilot)"),
    "2023_03": ("val", "ESCS+ stratum val (AS BIPARJOY, 97 obs, 2023 pilot cyclone)"),
    "2019_07": ("test", "ESCS+ stratum test (AS KYAAR, 74 obs, Phase 3B.1 pilot)"),
    # VSCS (4 cyclones: 2 train / 1 val / 1 test)
    "2018_13": ("train", "VSCS stratum train (BOB GAJA, 63 obs)"),
    "2021_03": ("train", "VSCS stratum train (BOB YAAS, 5 obs)"),
    "2018_12": ("val", "VSCS stratum val (BOB TITLI, 34 obs)"),
    "2019_03": ("test", "VSCS stratum test (AS Vayu, 59 obs)"),
    # SCS (4 cyclones: 2 train / 1 val / 1 test)
    "2023_09": ("train", "SCS stratum train (BOB MICHAUNG, 34 obs; 2 duplicate rows flagged unresolved)"),
    "2024_11": ("train", "SCS stratum train (BOB DANA, 4 obs, INSAT-3DR Phase 3B.1 pilot)"),
    "2023_08": ("val", "SCS stratum val (BOB MIDHILI, 17 obs, Phase 3B.1 pilot)"),
    "2020_03": ("test", "SCS stratum test (AS NISARGA, 23 obs)"),
    # CS (6 cyclones: 4 train / 1 val / 1 test)
    "2016_01": ("train", "CS stratum train (BOB ROANU, 32 obs, Phase 3B.1 pilot)"),
    "2022_11": ("train", "CS stratum train (BOB Sitrang, 4 obs)"),
    "2024_12": ("train", "CS stratum train (BOB Fengal, 7 obs)"),
    "2025_14": ("train", "CS stratum train (BOB SENYAR, 17 obs)"),
    "2025_15": ("val", "CS stratum val (BOB Ditwah, 41 obs, INSAT-3DR Phase 3B.1 pilot)"),
    "2019_10": ("test", "CS stratum test (AS PAWAN, 32 obs)"),
    # DD (7 cyclones: 4 train / 1 val / 2 test)
    "2016_05": ("train", "DD stratum train (BOB UNKNOWN, 22 obs)"),
    "2022_02": ("train", "DD stratum train (BOB UNKNOWN, 4 obs)"),
    "2024_06": ("train", "DD stratum train (BOB UNKNOWN, 3 obs)"),
    "2025_02": ("train", "DD stratum train (BOB UNKNOWN, 8 obs, 2025 pilot cyclone)"),
    "2019_11": ("val", "DD stratum val (AS UNKNOWN, 9 obs)"),
    "2022_09": ("test", "DD stratum test (BOB UNKNOWN, 5 obs)"),
    "2023_04": ("test", "DD stratum test (BOB UNKNOWN, 13 obs)"),
    # D (11 cyclones: 7 train / 2 val / 2 test)
    "2016_07": ("train", "D stratum train (BOB UNKNOWN, 20 obs)"),
    "2018_05": ("train", "D stratum train (BOB UNKNOWN, 3 obs)"),
    "2018_07": ("train", "D stratum train (BOB UNKNOWN, 4 obs)"),
    "2021_08": ("train", "D stratum train (BOB UNKNOWN, 2 obs)"),
    "2022_04": ("train", "D stratum train (BOB UNKNOWN, 1 obs)"),
    "2024_13": ("train", "D stratum train (BOB UNKNOWN, 2 obs)"),
    "2025_09": ("train", "D stratum train (BOB UNKNOWN, 8 obs)"),
    "2022_05": ("val", "D stratum val (AS UNKNOWN, 2 obs)"),
    "2024_09": ("val", "D stratum val (AS UNKNOWN, 3 obs, INSAT-3DR Phase 3B.1 pilot)"),
    "2016_02": ("test", "D stratum test (ARB UNKNOWN, 9 obs)"),
    "2025_12": ("test", "D stratum test (AS UNKNOWN, 50 obs, INSAT-3DR Phase 3B.1 pilot)"),
}


def map_imd_grade_to_class(raw_grade: Any) -> tuple[str, str, int]:
    """Map raw IMD grade strictly preserving raw string while merging SuCS/SUCS/ESCS -> ESCS+."""
    if raw_grade is None or pd.isna(raw_grade) or str(raw_grade).strip() == "":
        return "UNKNOWN", "UNKNOWN", -1

    raw_str = str(raw_grade).strip()
    norm = raw_str.upper().replace(" ", "")
    if norm in {"D", "DD", "CS", "SCS", "VSCS"}:
        return raw_str, norm, CLASS_TO_ID[norm]
    if norm in {"ESCS", "SUCS"}:
        return raw_str, "ESCS+", CLASS_TO_ID["ESCS+"]
    return raw_str, "UNKNOWN", -1


def make_deterministic_sample_id(
    cyclone_id: str,
    imd_source_row_id: str,
    granule_role: str,
    satellite_granule_id: str | int,
) -> str:
    """Create a deterministic, unique sample_id from immutable IMD + satellite keys."""
    role_code_map = {
        "primary_nearest": "N00",
        "earlier_minus15": "M15",
        "later_plus15": "P15",
    }
    role_code = role_code_map.get(str(granule_role).strip(), "UNK")
    return f"CYC_{cyclone_id}_{imd_source_row_id}_{role_code}_{satellite_granule_id}"


def assign_temporal_role(
    signed_offset_minutes: float | None,
    scan_start_utc: str | None,
    scan_end_utc: str | None,
    target_utc: str | None,
) -> str:
    """Classify satellite-to-IMD timing strictly from actual scan window vs target time T0."""
    if not scan_start_utc or not scan_end_utc or not target_utc or signed_offset_minutes is None:
        return "UNKNOWN_TEMPORAL_ROLE"

    start_dt = pd.to_datetime(scan_start_utc, utc=True, errors="coerce")
    end_dt = pd.to_datetime(scan_end_utc, utc=True, errors="coerce")
    t0_dt = pd.to_datetime(target_utc, utc=True, errors="coerce")
    if pd.isna(start_dt) or pd.isna(end_dt) or pd.isna(t0_dt):
        return "UNKNOWN_TEMPORAL_ROLE"

    if abs(float(signed_offset_minutes)) <= 5.0 and start_dt >= t0_dt - pd.Timedelta(minutes=5):
        return "EXACT_OR_NEAR_TARGET"
    if start_dt <= t0_dt <= end_dt:
        return "BRACKETS_TARGET_TIME"
    if start_dt > t0_dt:
        return "POST_TARGET"
    return "UNKNOWN_TEMPORAL_ROLE"


def compute_scan_midpoint_utc(scan_start_utc: str | None, scan_end_utc: str | None) -> str | None:
    """Compute physical scan midpoint timestamp reliably from verified scan start and end."""
    if not scan_start_utc or not scan_end_utc:
        return None
    s_dt = pd.to_datetime(scan_start_utc, utc=True, errors="coerce")
    e_dt = pd.to_datetime(scan_end_utc, utc=True, errors="coerce")
    if pd.isna(s_dt) or pd.isna(e_dt):
        return None
    mid = s_dt + (e_dt - s_dt) / 2
    return mid.round("s").strftime("%Y-%m-%d %H:%M:%S UTC")


def build_proposed_group_splits(
    selection_csv: Path = SELECTION_CSV,
    full_manifest_csv: Path = FULL_MANIFEST_CSV,
    phase3b1_queue_csv: Path = QUEUE_CSV,
    out_csv: Path = OUT_SPLITS_CSV,
) -> pd.DataFrame:
    """Create 37-cyclone stratified group split plan without modifying the 37-cyclone pool."""
    sel_df = pd.read_csv(selection_csv)
    manifest_df = pd.read_csv(full_manifest_csv)
    queue_df = pd.read_csv(phase3b1_queue_csv)
    pilot_cids = set(queue_df["cyclone_id"].astype(str))

    if set(sel_df["cyclone_id"].astype(str)) != set(PROPOSED_CYCLONE_SPLIT_MAP.keys()):
        raise ValueError("PROPOSED_CYCLONE_SPLIT_MAP must match the exact 37-cyclone pool.")

    manifest_df["cls"] = manifest_df["imd_grade"].map(lambda g: map_imd_grade_to_class(g)[1])
    cls_counts = manifest_df.groupby(["cyclone_id", "cls"]).size().unstack(fill_value=0)

    rows: list[dict[str, Any]] = []
    for _, r in sel_df.iterrows():
        cid = str(r["cyclone_id"])
        split_name, rationale = PROPOSED_CYCLONE_SPLIT_MAP[cid]
        _, max_cls, _ = map_imd_grade_to_class(r["max_stage"])
        c_row = cls_counts.loc[cid] if cid in cls_counts.index else {}

        rows.append(
            {
                "cyclone_id": cid,
                "cyclone_name": extract_clean_cyclone_name(r["validated_name"]),
                "year": int(r["year"]),
                "basin": str(r["basin"]),
                "identity_status": str(r["identity_status"]),
                "max_grade_raw": str(r["max_stage"]),
                "max_class_merged": max_cls,
                "observation_count": int(r["observation_count"]),
                "obs_D": int(c_row.get("D", 0)),
                "obs_DD": int(c_row.get("DD", 0)),
                "obs_CS": int(c_row.get("CS", 0)),
                "obs_SCS": int(c_row.get("SCS", 0)),
                "obs_VSCS": int(c_row.get("VSCS", 0)),
                "obs_ESCS_plus": int(c_row.get("ESCS+", 0)),
                "in_phase3b1_pilot": cid in pilot_cids,
                "has_unresolved_imd_ambiguity": cid == "2023_09",
                "split_strategy": "stratified_group_by_cyclone_max_class",
                "proposed_split": split_name,
                "split_rationale": rationale,
            }
        )

    splits_df = pd.DataFrame(rows).sort_values(["proposed_split", "cyclone_id"]).reset_index(drop=True)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    splits_df.to_csv(out_csv, index=False)
    logger.info("Saved 37-cyclone proposed group split table -> %s", out_csv)
    return splits_df


def build_pilot_dataset_index(
    out_index_csv: Path = OUT_INDEX_CSV,
    out_label_dist_csv: Path = OUT_LABEL_DIST_CSV,
    out_splits_csv: Path = OUT_SPLITS_CSV,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Assemble the validated 12-row metadata-only Phase 3B.1 pilot training index."""
    splits_df = build_proposed_group_splits(out_csv=out_splits_csv)
    split_by_cid = {str(r["cyclone_id"]): str(r["proposed_split"]) for _, r in splits_df.iterrows()}
    id_status_by_cid = {str(r["cyclone_id"]): str(r["identity_status"]) for _, r in splits_df.iterrows()}

    best_track_df = pd.read_csv(BEST_TRACK_CSV)
    full_manifest_df = pd.read_csv(FULL_MANIFEST_CSV)
    queue_df = pd.read_csv(QUEUE_CSV)
    dl_log_df = pd.read_csv(DOWNLOAD_LOG_CSV)
    cal_df = pd.read_csv(CAL_VER_CSV)
    geo_df = pd.read_csv(GEO_VER_CSV)
    crops_df = pd.read_csv(CROPS_META_CSV)

    m_by_rec = {str(r["imd_source_record_id"]): r for _, r in full_manifest_df.iterrows()}
    q_by_qid = {str(r["queue_id"]): r for _, r in queue_df.iterrows()}
    log_by_fn = {str(r["actual_filename"]): r for _, r in dl_log_df.iterrows()}
    geo_by_fn = {str(r["hdf5_filename"]): r for _, r in geo_df.iterrows()}
    cal_by_fn = cal_df.groupby("hdf5_filename")

    bt_rows_by_id = {f"bt_row_{int(idx)}": row for idx, row in best_track_df.iterrows()}

    index_rows: list[dict[str, Any]] = []
    for _, crow in crops_df.iterrows():
        fname = str(crow["original_hdf5_filename"])
        lrow = log_by_fn[fname]
        qid = str(lrow["queue_id"])
        qrow = q_by_qid[qid]
        grow = geo_by_fn[fname]
        c_grp = cal_by_fn.get_group(fname)

        rec_id = str(lrow["imd_source_record_id"])
        cid = str(lrow["cyclone_id"])
        mrow = m_by_rec[rec_id]
        bt_src = bt_rows_by_id[rec_id]
        raw_grade = bt_src["imd_grade"]
        orig_grade_str, cls_label, cls_id = map_imd_grade_to_class(raw_grade)

        granule_id = str(lrow["mosdac_metaid"])
        granule_role = str(lrow["granule_role"])
        sample_id = make_deterministic_sample_id(cid, rec_id, granule_role, granule_id)

        crop_path = Path(str(crow["crop_npz_path"]))
        npz = np.load(crop_path)
        lat_1d = npz["lat_1d"]
        lon_1d = npz["lon_1d"]
        c_lat = float(mrow["imd_latitude"])
        c_lon = float(mrow["imd_longitude"])
        center_row_crop = int(np.argmin(np.abs(lat_1d - c_lat)))
        center_col_crop = int(np.argmin(np.abs(lon_1d - c_lon)))

        signed_off = float(qrow["signed_offset_minutes"])
        imd_time_utc = str(mrow["imd_timestamp_utc"])
        sat_nom_utc = str(lrow["verified_nominal_utc"])
        scan_start_utc = str(lrow["scan_start_utc"])
        scan_end_utc = str(lrow["scan_end_utc"])
        scan_mid_utc = compute_scan_midpoint_utc(scan_start_utc, scan_end_utc)
        t_role = assign_temporal_role(signed_off, scan_start_utc, scan_end_utc, imd_time_utc)

        t_match_status = (
            "MATCHED_WITHIN_30M_POLICY_C_TIE_RETAINED"
            if str(lrow["product_identifier"]) == "3RIMG_L1C_SGP"
            else "MATCHED_WITHIN_30M_UNAMBIGUOUS"
        )

        cal_all_pass = bool((c_grp["verification_status"] == "PASS").all())
        cal_status = "VERIFIED_LUT_KELVIN_NO_DOUBLE_CAL" if cal_all_pass else "FAILED_CALIBRATION_CHECK"

        index_rows.append(
            {
                # A. Identity and provenance
                "sample_id": sample_id,
                "cyclone_id": cid,
                "cyclone_name": str(mrow["cyclone_name"]),
                "cyclone_identity_status": id_status_by_cid[cid],
                "imd_source_row_id": rec_id,
                "satellite_granule_id": granule_id,
                "satellite_filename": fname,
                "satellite_product_id": str(lrow["product_identifier"]),
                "satellite_name": str(crow["satellite"]),
                "source_file_path": (RAW_PHASE3B_DIR / fname).as_posix(),
                "crop_file_path": crop_path.as_posix(),
                "source_manifest_id": f"mosdac_phase3b1_manifest:{qid}",
                # B. Temporal metadata
                "imd_observation_time_utc": imd_time_utc,
                "satellite_nominal_time_utc": sat_nom_utc,
                "satellite_scan_start_utc": scan_start_utc,
                "satellite_scan_end_utc": scan_end_utc,
                "satellite_scan_midpoint_utc": scan_mid_utc,
                "temporal_offset_minutes": signed_off,
                "temporal_role": t_role,
                "time_matching_status": t_match_status,
                # C. Geographic metadata
                "imd_latitude": c_lat,
                "imd_longitude": c_lon,
                "crop_latitude_min": float(grow["lat_min_deg"]),
                "crop_latitude_max": float(grow["lat_max_deg"]),
                "crop_longitude_min": float(grow["lon_min_deg"]),
                "crop_longitude_max": float(grow["lon_max_deg"]),
                "storm_center_pixel_row": center_row_crop,
                "storm_center_pixel_col": center_col_crop,
                "geolocation_method": str(grow["projection"]),
                "center_alignment_error": round(
                    max(float(grow["nearest_pixel_err_lat_deg"]), float(grow["nearest_pixel_err_lon_deg"])),
                    6,
                ),
                # D. Satellite feature metadata
                "channel_names": str(crow["channel_names"]),
                "channel_units": "K",
                "crop_height": int(crow["crop_height_px"]),
                "crop_width": int(crow["crop_width_px"]),
                "data_type": str(c_grp["crop_dtype"].iloc[0]),
                "valid_pixel_percentage": float(crow["valid_pct"]),
                "fill_value_policy": "raw_uint16_1023_and_lut_999.0_mapped_to_NaN_with_valid_mask",
                "calibration_method": "IMG_*_uint16_to_IMG_*_TEMP_float32_Kelvin_LUT",
                "calibration_status": cal_status,
                "geolocation_status": f"{str(crow['validation_status'])} (CF1.6_MERCATOR_CORNER_ERR_0.0_DEG)",
                # E. IMD labels and targets
                "imd_grade_original": orig_grade_str,
                "classification_label": cls_label,
                "classification_label_id": cls_id,
                "wind_speed": float(mrow["imd_wind_kmh"]),
                "central_pressure": float(mrow["imd_pressure_hpa"]),
                "intensity_change_target": np.nan,
                "target_horizon_hours": np.nan,
                "intensity_change_feasibility": "NOT_YET_FEASIBLE_IN_PILOT_MIXED_CADENCE_AND_POST_T0",
                # F. Proposed split assignment (grouped strictly by cyclone_id)
                "proposed_split": split_by_cid[cid],
            }
        )

    index_df = pd.DataFrame(index_rows).sort_values(["sample_id"]).reset_index(drop=True)
    out_index_csv.parent.mkdir(parents=True, exist_ok=True)
    index_df.to_csv(out_index_csv, index=False)

    # Generate normalized label distribution summary (12 pilot samples, 8 pilot targets, 825 full 37 pool)
    unique_targets_df = index_df.drop_duplicates(subset=["imd_source_row_id"]).copy()
    full_37_mapped = full_manifest_df["imd_grade_raw"].map(lambda g: map_imd_grade_to_class(g)[1])

    dist_rows: list[dict[str, Any]] = []
    for cls_name in CLASS_ORDER + ["UNKNOWN"]:
        p12_cnt = int((index_df["classification_label"] == cls_name).sum())
        p8_cnt = int((unique_targets_df["classification_label"] == cls_name).sum())
        f37_cnt = int((full_37_mapped == cls_name).sum())
        f37_cyc = int(full_manifest_df.loc[full_37_mapped == cls_name, "cyclone_id"].nunique())
        dist_rows.append(
            {
                "classification_label": cls_name,
                "classification_label_id": CLASS_TO_ID.get(cls_name, -1),
                "pilot_12_crop_count": p12_cnt,
                "pilot_12_crop_pct": round(100.0 * p12_cnt / len(index_df), 2),
                "pilot_8_unique_target_count": p8_cnt,
                "pilot_8_unique_target_pct": round(100.0 * p8_cnt / len(unique_targets_df), 2),
                "full_37_cyclone_obs_count": f37_cnt,
                "full_37_cyclone_obs_pct": round(100.0 * f37_cnt / len(full_manifest_df), 2),
                "full_37_unique_cyclones_with_class": f37_cyc,
            }
        )

    label_dist_df = pd.DataFrame(dist_rows)
    out_label_dist_csv.parent.mkdir(parents=True, exist_ok=True)
    label_dist_df.to_csv(out_label_dist_csv, index=False)
    logger.info("Built 12-row pilot index (%s) and label distribution (%s).", out_index_csv, out_label_dist_csv)
    return index_df, label_dist_df, splits_df


def main() -> None:
    idx_df, dist_df, splits_df = build_pilot_dataset_index()
    print(f"Indexed {len(idx_df)} pilot samples across {idx_df['imd_source_row_id'].nunique()} IMD targets and {len(splits_df)} split cyclones.")


if __name__ == "__main__":
    main()
