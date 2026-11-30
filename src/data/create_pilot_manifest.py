import pandas as pd
import numpy as np
import sys

def create_pilot_manifest():
    # 1. Load data
    class_37 = pd.read_csv('data/interim/selected_cyclones_classification_identity_checked.csv')
    best_track = pd.read_csv('data/processed/best_track.csv')
    
    selected_ids = ['2023_03', '2025_02']
    
    selected_cyclones = class_37[class_37['cyclone_id'].isin(selected_ids)]
    if len(selected_cyclones) != 2:
        print(f"Error: Selected IDs not found in the 37-cyclone classification pool.")
        sys.exit(1)
        
    obs = best_track[best_track['cyclone_id'].isin(selected_ids)].copy()
    obs['timestamp_utc'] = pd.to_datetime(obs['timestamp_utc'])
    
    manifest_rows = []
    
    for cid in selected_ids:
        c_obs = obs[obs['cyclone_id'] == cid].sort_values('timestamp_utc').reset_index(drop=True)
        c_obs['wind_kmh_num'] = pd.to_numeric(c_obs['wind_kmh'], errors='coerce').fillna(0)
        
        idx1 = 0
        idx4 = len(c_obs) - 1
        
        max_idx_cands = c_obs['wind_kmh_num'].idxmax()
        if pd.isna(max_idx_cands):
            idx3 = len(c_obs) // 2
        else:
            idx3 = max_idx_cands
            
        idx2 = len(c_obs) // 2
        
        selected_indices = [idx1, idx2, idx3, idx4]
        unique_indices = list(dict.fromkeys(selected_indices))
        
        all_indices = set(range(len(c_obs)))
        unused = sorted(list(all_indices - set(unique_indices)))
        
        while len(unique_indices) < 4 and len(unused) > 0:
            pick = unused[len(unused)//2]
            unique_indices.append(pick)
            unused.remove(pick)
            
        unique_indices.sort()
        target_obs = c_obs.loc[unique_indices]
        
        for _, row in target_obs.iterrows():
            ts = row['timestamp_utc']
            time_str_date = ts.strftime('%d%b%Y').upper()
            time_str_hour = ts.strftime('%H%M')
            filename_pattern = f"3DIMG_{time_str_date}_{time_str_hour}_L1C_SGP.h5"
            
            # Base dictionary for both rows
            base_row = {
                'cyclone_id': cid,
                'name': row['name'],
                'imd_timestamp': ts.strftime("%Y-%m-%d %H:%M:%S"),
                'latitude': row['latitude'],
                'longitude': row['longitude'],
                'stage': row['imd_grade'],
                'requested_platform': 'INSAT-3D',
                'actual_platform': 'PENDING',
                'product_identifier': '3DIMG_L1C_SGP',
                'sensor': 'IMAGER',
                'channels_required': 'TIR1,TIR2,WV',
                'expected_filename_pattern': filename_pattern,
                'time_offset_minutes': 30,
                'acquisition_status': 'PENDING_MANUAL_DOWNLOAD',
                'file_openable': 'PENDING',
                'valid_hdf5': 'PENDING',
                'lat_lon_available': 'PENDING',
                '20x20_crop_feasible': 'PENDING'
            }
            
            # TIR Row
            tir_row = base_row.copy()
            tir_row['requested_product'] = 'TIR'
            manifest_rows.append(tir_row)
            
            # WV Row
            wv_row = base_row.copy()
            wv_row['requested_product'] = 'WV'
            manifest_rows.append(wv_row)
            
    manifest = pd.DataFrame(manifest_rows)
    
    # Assertions
    assert len(manifest) == 16, f"Final row count is {len(manifest)}, expected 16"
    assert not manifest.duplicated(subset=['cyclone_id', 'imd_timestamp', 'requested_product']).any(), "Duplicate keys exist"
    for cid in selected_ids:
        c_m = manifest[manifest['cyclone_id'] == cid]
        assert len(c_m['imd_timestamp'].unique()) == 4, f"Cyclone {cid} does not have exactly 4 distinct timestamps"
        
    manifest.to_csv('data/interim/mosdac_pilot_manifest.csv', index=False)
    print("Manifest created successfully:")
    print(manifest[['cyclone_id', 'imd_timestamp', 'requested_product', 'product_identifier']].to_markdown(index=False))
    
    # 5. Create Plan/Report MD
    biparjoy = class_37[class_37['cyclone_id'] == '2023_03'].iloc[0]
    unknown_sys = class_37[class_37['cyclone_id'] == '2025_02'].iloc[0]
    
    with open('data/interim/mosdac_pilot_plan.md', 'w', encoding='utf-8') as f:
        f.write("# MOSDAC Pilot Plan\n\n")
        f.write("## 1. Selected Cyclones\n")
        f.write(f"- **2023_03 (BIPARJOY)**: Max Stage {biparjoy['max_stage']}, Obs: {biparjoy['observation_count']}\n")
        f.write(f"- **2025_02 (UNKNOWN)**: Max Stage {unknown_sys['max_stage']}, Obs: {unknown_sys['observation_count']}\n\n")
        f.write("## 2. Acquisition Requirements\n")
        f.write("- **Requested Platform**: INSAT-3D (Actual platform pending file availability)\n")
        f.write("- **Product Identifiers**: `3DIMG_L1C_SGP` (for INSAT-3D) or `3RIMG_L1C_SGP` (if INSAT-3DR is acquired)\n")
        f.write("- **Sensor**: IMAGER\n")
        f.write("- **Channels Required**: TIR1, TIR2, WV (All included within the single HDF5 product)\n")
        f.write("- **Tolerance**: \u00b130 minutes from IMD observation\n")
        
    with open('data/interim/mosdac_pilot_report.md', 'w', encoding='utf-8') as f:
        f.write("# MOSDAC Pilot Report\n\n")
        f.write("## 1. Selected Cyclones & Validation\n")
        f.write(f"- **2023_03 (BIPARJOY)**: Max Stage {biparjoy['max_stage']}, Obs: {biparjoy['observation_count']}\n")
        f.write(f"- **2025_02 (UNKNOWN)**: Max Stage {unknown_sys['max_stage']}, Obs: {unknown_sys['observation_count']}\n\n")
        
        f.write("## 2. Official Product Identifiers Verified\n")
        f.write("The official MOSDAC identifiers for standard L1C Imager products have been verified as:\n")
        f.write("- INSAT-3D: `3DIMG_L1C_SGP`\n")
        f.write("- INSAT-3DR: `3RIMG_L1C_SGP`\n\n")
        f.write("A single HDF5 file corresponding to this identifier contains the TIR and WV channels. Therefore, TIR and WV do not require separate file acquisitions; the manifest uses the exact same filename pattern for both rows corresponding to a single timestamp.\n\n")
        
        f.write("## 3. Acquisition Success/Failure\n")
        f.write("**Status**: PENDING_MANUAL_DOWNLOAD\n")
        f.write("Automated downloading requires tokens/interactive login, preventing programmatic acquisition. Proceed with manual download.\n\n")
        
        f.write("## 4. Recommended Next Step (Manual Checklist)\n")
        f.write("1. Log in to the MOSDAC Data Portal.\n")
        f.write("2. Search for the IMAGER L1C SGP products (`3DIMG_L1C_SGP` or `3RIMG_L1C_SGP`).\n")
        f.write("3. Download the files closest to the 8 target timestamps in `mosdac_pilot_manifest.csv`.\n")
        f.write("4. Place the downloaded `.h5` files into `data/raw/satellite/`.\n")

if __name__ == '__main__':
    create_pilot_manifest()
