import pandas as pd
import numpy as np

def analyze_and_select():
    master_df = pd.read_csv('data/processed/cyclone_master.csv')
    best_track_df = pd.read_csv('data/processed/best_track.csv')
    
    # Analyze 2016-2025 candidates
    candidates = master_df[(master_df['year'] >= 2016) & (master_df['year'] <= 2025)].copy()
    
    # We want ~25-35 cyclones. Let's select based on:
    # 1. Has non-zero observations
    candidates = candidates[candidates['observation_count'] > 0]
    
    # Sort to prioritize longer, more intense storms, but ensure diversity
    candidates = candidates.sort_values(by=['max_wind_kmh', 'observation_count'], ascending=[False, False])
    
    selected_cyclones = []
    
    # Keep track of counts to ensure diversity
    bob_count = 0
    as_count = 0
    
    for _, row in candidates.iterrows():
        if len(selected_cyclones) >= 30:
            break
            
        basin = str(row['basin']).strip().upper()
        if 'BOB' in basin or 'BB' in basin:
            basin = 'BOB'
        elif 'AS' in basin or 'ARB' in basin:
            basin = 'AS'
            
        # Try to balance BoB and AS if possible
        if basin == 'AS' and as_count >= 15:
            # Maybe skip if we already have many AS and want more BoB?
            pass
            
        selected_cyclones.append(row['cyclone_id'])
        if basin == 'BOB':
            bob_count += 1
        elif basin == 'AS':
            as_count += 1
            
    print(f"Selected {len(selected_cyclones)} cyclones ({bob_count} BOB, {as_count} AS).")
    
    # Generate MOSDAC manifest
    manifest_rows = []
    products = ['TIR', 'WV', 'SST', 'OLR']
    tolerance = '±30 minutes'
    
    selected_obs = best_track_df[best_track_df['cyclone_id'].isin(selected_cyclones)]
    
    for _, obs in selected_obs.iterrows():
        for prod in products:
            manifest_rows.append({
                'cyclone_id': obs['cyclone_id'],
                'cyclone_name': obs['name'],
                'timestamp_utc': obs['timestamp_utc'],
                'latitude': obs['latitude'],
                'longitude': obs['longitude'],
                'required_satellite_product': prod,
                'time_matching_tolerance': tolerance,
                'acquisition_status': 'PENDING'
            })
            
    manifest_df = pd.DataFrame(manifest_rows)
    manifest_df.to_csv('data/interim/mosdac_manifest.csv', index=False)
    
    # Generate a simple report
    with open('data/processed/data_quality_report.md', 'w') as f:
        f.write("# CycloneAI Data Quality Report\n\n")
        f.write(f"Total cyclones processed: {len(master_df)}\n")
        f.write(f"Total observations: {len(best_track_df)}\n\n")
        f.write("## Candidate Selection (2016-2025)\n")
        f.write(f"Candidate cyclones in 2016-2025: {len(candidates)}\n")
        f.write(f"Selected for ML: {len(selected_cyclones)}\n")
        f.write(f"- Bay of Bengal (BOB): {bob_count}\n")
        f.write(f"- Arabian Sea (AS): {as_count}\n\n")
        
        stages = best_track_df['imd_grade'].value_counts()
        f.write("## Class Distribution (All Data)\n")
        for stage, count in stages.items():
            f.write(f"- {stage}: {count}\n")
            
        f.write("\n## Known Data Issues Discovered\n")
        f.write("- Many early years have missing 'Name' values, relying on forward fill or serial number.\n")
        f.write("- Date formats vary across sheets (`DD/MM/YYYY` vs `DD-MM-YYYY` vs `datetime` objects).\n")
        f.write("- Timestamps occasionally missing or malformed (e.g., just 'nan' or empty string).\n")
        f.write("- Missing estimated central pressure and pressure drop values in some earlier records.\n")
        
    print("Analysis and manifest generation complete!")

if __name__ == '__main__':
    analyze_and_select()
