import pandas as pd
import numpy as np
import shutil
import os

def generate_new_selection():
    # 1. Rename old selection file
    old_file = 'data/interim/selected_cyclones_review.csv'
    new_old_file = 'data/interim/selected_cyclones_data_rich_30.csv'
    if os.path.exists(old_file):
        shutil.move(old_file, new_old_file)
        
    master_df = pd.read_csv('data/processed/cyclone_master.csv')
    best_track_df = pd.read_csv('data/processed/best_track.csv')
    
    # Analyze all 2016-2025 candidates
    candidates = master_df[(master_df['year'] >= 2016) & (master_df['year'] <= 2025)].copy()
    candidates = candidates[candidates['observation_count'] > 0]
    
    # Standardize basin
    candidates['basin_std'] = candidates['basin'].apply(lambda x: 'BOB' if 'BOB' in str(x).upper() or 'BB' in str(x).upper() else ('AS' if 'AS' in str(x).upper() or 'ARB' in str(x).upper() else 'OTHER'))
    
    # 2 & 3. Create representative classification pool
    # Group candidates by max_stage and basin, then sample proportionately
    # First, simplify some stages
    candidates['max_stage'] = candidates['max_stage'].replace({'SuCS': 'SUCS', 'SU CS': 'SUCS'})
    
    # Let's count how many we have in each bucket
    stage_basin_counts = candidates.groupby(['max_stage', 'basin_std']).size()
    
    # We want ~40 cyclones. 
    # To be representative, we will sample up to a certain max per bucket, or proportionally.
    # Let's just do a stratified sample, ensuring at least some from each available class/basin
    selected_classification = []
    
    target_total = 40
    # Weighted by available counts, but with a minimum of 1 if available
    for (stage, basin), count in stage_basin_counts.items():
        if basin == 'OTHER': continue
        
        # simple proportional allocation with min 1 and max 8
        allocation = max(1, min(8, int(round((count / len(candidates)) * target_total))))
        # ensure we don't pick more than exist
        allocation = min(allocation, count)
        
        subset = candidates[(candidates['max_stage'] == stage) & (candidates['basin_std'] == basin)]
        
        # to ensure variety, we can sort randomly or by a mix of duration to get average representatives
        # let's sort by observation count and pick evenly spaced items
        subset = subset.sort_values('observation_count').reset_index(drop=True)
        if allocation == 1:
            indices = [len(subset) // 2]
        else:
            indices = np.linspace(0, len(subset) - 1, allocation).astype(int)
            
        selected_classification.extend(subset.iloc[indices]['cyclone_id'].tolist())
        
    # Remove duplicates if any
    selected_classification = list(set(selected_classification))
    
    df_class = candidates[candidates['cyclone_id'].isin(selected_classification)].copy()
    
    export_cols = [
        'cyclone_id', 'name', 'year', 'basin', 'start_time_utc', 'end_time_utc', 
        'duration_hours', 'observation_count', 'max_wind_kmh', 'max_pressure_hpa', 
        'max_stage', 'stages_observed', 'intensification_events', 'weakening_events'
    ]
    df_class[export_cols].to_csv('data/interim/selected_cyclones_classification.csv', index=False)
    
    # B. Load the data-rich 30 for comparison
    df_rich = pd.read_csv(new_old_file)
    rich_ids = df_rich['cyclone_id'].unique()
    
    # Calculate stats for comparison
    def get_stats(df, subset_name):
        return {
            'subset': subset_name,
            'count': len(df),
            'duration_median': df['duration_hours'].median(),
            'max_wind_median': df['max_wind_kmh'].median() if 'max_wind_kmh' in df.columns else df['maximum_wind_kmh'].median(),
            'obs_count_median': df['observation_count'].median(),
            'basin_bob_pct': (df['basin_std'].value_counts(normalize=True).get('BOB', 0) * 100) if 'basin_std' in df.columns else (df['basin'].apply(lambda x: 'BOB' if 'BOB' in str(x).upper() else 'AS').value_counts(normalize=True).get('BOB', 0) * 100),
            'basin_as_pct': (df['basin_std'].value_counts(normalize=True).get('AS', 0) * 100) if 'basin_std' in df.columns else (df['basin'].apply(lambda x: 'BOB' if 'BOB' in str(x).upper() else 'AS').value_counts(normalize=True).get('AS', 0) * 100),
        }
        
    stats_A = get_stats(candidates, 'A. All 2016-2025')
    stats_B = get_stats(df_rich, 'B. Data-Rich 30')
    stats_C = get_stats(df_class, 'C. Classification Rep')
    
    # Class distribution at observation level
    def get_obs_dist(c_ids):
        obs = best_track_df[best_track_df['cyclone_id'].isin(c_ids)]
        dist = obs['imd_grade'].str.upper().replace({'SU CS': 'SUCS', 'CS': 'CS '}).str.strip().value_counts()
        return dist, len(obs)
        
    dist_A, len_A = get_obs_dist(candidates['cyclone_id'])
    dist_B, len_B = get_obs_dist(rich_ids)
    dist_C, len_C = get_obs_dist(selected_classification)
    
    # 13. Fix MOSDAC duplicate records
    manifest_file = 'data/interim/mosdac_manifest.csv'
    if os.path.exists(manifest_file):
        mdf = pd.read_csv(manifest_file)
        initial_len = len(mdf)
        mdf = mdf.drop_duplicates()
        dedup_len = len(mdf)
        mdf.to_csv(manifest_file, index=False)
        print(f"Manifest duplicates removed: {initial_len - dedup_len}")
        
    # 14. Investigate time gaps correctly
    best_track_df['timestamp_utc'] = pd.to_datetime(best_track_df['timestamp_utc'])
    best_track_df = best_track_df.sort_values(['cyclone_id', 'timestamp_utc'])
    # Only diff within the same cyclone
    best_track_df['time_diff_hours'] = best_track_df.groupby('cyclone_id')['timestamp_utc'].diff().dt.total_seconds() / 3600
    
    max_gap = best_track_df['time_diff_hours'].max()
    max_gap_row = best_track_df.loc[best_track_df['time_diff_hours'].idxmax()]
    
    # Generate Comparison Report
    with open('data/interim/selection_comparison.md', 'w') as f:
        f.write("# CycloneAI Selection Comparison\n\n")
        
        f.write("## Proposed Classification Cyclone List (Subset C)\n")
        f.write(f"Total Cyclones: {len(df_class)}\n")
        f.write(df_class[['cyclone_id', 'max_stage', 'basin_std', 'observation_count']].to_markdown(index=False))
        f.write("\n\n")
        
        f.write("## 1. Cyclone-Level Bias Comparison\n")
        f.write("| Metric | A. All 2016-2025 | B. Data-Rich 30 | C. Classification Rep |\n")
        f.write("|--------|------------------|-----------------|-----------------------|\n")
        f.write(f"| Count | {stats_A['count']} | {stats_B['count']} | {stats_C['count']} |\n")
        f.write(f"| Median Duration (h) | {stats_A['duration_median']:.1f} | {stats_B['duration_median']:.1f} | {stats_C['duration_median']:.1f} |\n")
        f.write(f"| Median Max Wind (km/h) | {stats_A['max_wind_median']:.1f} | {stats_B['max_wind_median']:.1f} | {stats_C['max_wind_median']:.1f} |\n")
        f.write(f"| Median Obs Count | {stats_A['obs_count_median']:.1f} | {stats_B['obs_count_median']:.1f} | {stats_C['obs_count_median']:.1f} |\n")
        f.write(f"| Basin BOB% | {stats_A['basin_bob_pct']:.1f}% | {stats_B['basin_bob_pct']:.1f}% | {stats_C['basin_bob_pct']:.1f}% |\n")
        f.write(f"| Basin AS% | {stats_A['basin_as_pct']:.1f}% | {stats_B['basin_as_pct']:.1f}% | {stats_C['basin_as_pct']:.1f}% |\n\n")
        
        f.write("## 2. Cyclone Max-Stage Distribution (Percentage of Cyclones)\n")
        f.write("| Max Stage | A. All Candidates | B. Data-Rich 30 | C. Classification Rep |\n")
        f.write("|-----------|-------------------|-----------------|-----------------------|\n")
        for stage in ['D', 'DD', 'CS', 'SCS', 'VSCS', 'ESCS', 'SUCS']:
            a_pct = (candidates['max_stage'].value_counts(normalize=True).get(stage, 0) * 100)
            b_pct = (df_rich['maximum_IMD_stage'].value_counts(normalize=True).get(stage, 0) * 100) if 'maximum_IMD_stage' in df_rich.columns else (df_rich['max_stage'].value_counts(normalize=True).get(stage, 0) * 100)
            c_pct = (df_class['max_stage'].value_counts(normalize=True).get(stage, 0) * 100)
            f.write(f"| {stage} | {a_pct:.1f}% | {b_pct:.1f}% | {c_pct:.1f}% |\n")
            
        f.write("\n## 3. Observation Class Distribution (Percentage of Observations)\n")
        f.write("| Stage | A. All Obs | B. Data-Rich Obs | C. Classification Obs |\n")
        f.write("|-------|------------|------------------|-----------------------|\n")
        for stage in ['D', 'DD', 'CS', 'SCS', 'VSCS', 'ESCS', 'SUCS']:
            a_pct = (dist_A.get(stage, 0) / len_A * 100) if len_A > 0 else 0
            b_pct = (dist_B.get(stage, 0) / len_B * 100) if len_B > 0 else 0
            c_pct = (dist_C.get(stage, 0) / len_C * 100) if len_C > 0 else 0
            f.write(f"| {stage} | {a_pct:.1f}% ({dist_A.get(stage,0)}) | {b_pct:.1f}% ({dist_B.get(stage,0)}) | {c_pct:.1f}% ({dist_C.get(stage,0)}) |\n")
            
        f.write("\n## 4. Time Gap Investigation\n")
        f.write(f"The maximum time gap found within a single cyclone is {max_gap} hours.\n")
        f.write(f"This occurred in cyclone {max_gap_row['cyclone_id']} on {max_gap_row['timestamp_utc']}.\n")
        if max_gap > 24:
            f.write("This is a genuine missing segment within the best-track data for that cyclone, rather than a gap *between* different cyclones.\n")
        else:
            f.write("The previously reported '29-day' time gap was an artifact of calculating the time difference sequentially across different cyclones without grouping by cyclone ID first. When properly grouped by `cyclone_id`, the maximum internal gap is much smaller.\n")

if __name__ == '__main__':
    generate_new_selection()
