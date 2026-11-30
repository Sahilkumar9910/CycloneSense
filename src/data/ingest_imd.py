import os
import pandas as pd
import numpy as np

def clean_and_ingest():
    excel_file = '78b4b0_Best_Tracks__Data__1982-2026_.xlsx'
    xl = pd.ExcelFile(excel_file)
    
    all_rows = []
    
    for sheet in xl.sheet_names:
        if not sheet.isdigit():
            continue
            
        year = int(sheet)
        
        # Determine header row
        # Read first few rows to check if header is pushed down
        df_temp = pd.read_excel(excel_file, sheet_name=sheet, nrows=10)
        header_idx = 0
        for i, row in df_temp.iterrows():
            row_str = ' '.join([str(val).lower() for val in row.values])
            if 'basin' in row_str and ('lat' in row_str or 'lon' in row_str):
                header_idx = i + 1
                break
        
        if header_idx > 0:
            df = pd.read_excel(excel_file, sheet_name=sheet, header=header_idx)
        else:
            df = pd.read_excel(excel_file, sheet_name=sheet)
            if any('best track' in str(col).lower() for col in df.columns):
                df = pd.read_excel(excel_file, sheet_name=sheet, header=1)
            
        # Standardize column names mapping
        col_mapping = {}
        for col in df.columns:
            c = str(col).lower().replace('\n', ' ').strip()
            if 'serial' in c:
                col_mapping[col] = 'serial_num'
            elif 'basin' in c:
                col_mapping[col] = 'basin'
            elif 'name' in c:
                col_mapping[col] = 'name'
            elif 'date' in c:
                col_mapping[col] = 'date'
            elif 'time' in c and 'utc' in c:
                col_mapping[col] = 'time_utc'
            elif 'lat' in c:
                col_mapping[col] = 'lat'
            elif 'lon' in c:
                col_mapping[col] = 'lon'
            elif 'sustained' in c and 'wind' in c:
                col_mapping[col] = 'wind_kt'
            elif 'central pressure' in c:
                col_mapping[col] = 'pressure_hpa'
            elif 'pressure drop' in c:
                col_mapping[col] = 'pressure_drop'
            elif 'grade' in c:
                col_mapping[col] = 'grade'

        df.rename(columns=col_mapping, inplace=True)
        
        # Check required columns
        required = ['serial_num', 'date', 'time_utc', 'lat', 'lon']
        missing = [r for r in required if r not in df.columns]
        if missing:
            print(f"Year {year} missing columns: {missing}")
            continue
            
        # Forward fill serial number, basin, name (strictly within the same cyclone/serial_num)
        df['serial_num'] = df['serial_num'].ffill()
        if 'basin' in df.columns:
            df['basin'] = df.groupby('serial_num')['basin'].ffill()
        else:
            df['basin'] = 'UNKNOWN'
            
        if 'name' in df.columns:
            df['name'] = df.groupby('serial_num')['name'].ffill()
            df['name'] = df['name'].fillna('UNKNOWN') # If still missing (e.g. no name for this cyclone at all)
        else:
            df['name'] = 'UNKNOWN'
            
        # Filter out rows without date
        df = df.dropna(subset=['date', 'lat', 'lon'])
        
        for _, row in df.iterrows():
            try:
                # Parse date and time
                date_val = row['date']
                time_val = row['time_utc']
                
                # Handle time formatting
                time_str = str(time_val).replace('.0', '').strip()
                if time_str == 'nan' or time_str == '':
                    continue
                time_str = time_str.zfill(4)
                
                if isinstance(date_val, pd.Timestamp):
                    dt = date_val
                elif isinstance(date_val, str):
                    date_val = date_val.split()[0]
                    # Format is DD/MM/YYYY or DD-MM-YYYY
                    date_val = date_val.replace('/', '-')
                    dt = pd.to_datetime(date_val, format='%d-%m-%Y', errors='coerce')
                    if pd.isna(dt):
                        dt = pd.to_datetime(date_val, errors='coerce')
                else:
                    import datetime
                    if isinstance(date_val, datetime.datetime):
                        dt = pd.Timestamp(date_val)
                    else:
                        continue
                
                if pd.isna(dt):
                    continue
                    
                hour = int(time_str[:2]) if len(time_str) >= 2 else 0
                minute = int(time_str[2:]) if len(time_str) == 4 else 0
                
                timestamp = dt.replace(hour=hour, minute=minute)
                
                # Format IDs
                snum = int(float(row['serial_num'])) if pd.notna(row['serial_num']) else 0
                cyclone_id = f"{year}_{snum:02d}"
                
                basin = str(row['basin']).strip()
                if basin == 'nan': basin = 'UNKNOWN'
                
                name = str(row['name']).strip()
                if name == 'nan': name = 'UNKNOWN'
                
                lat = float(row['lat'])
                lon = float(row['lon'])
                
                wind_kt = float(row.get('wind_kt', np.nan))
                wind_kmh = wind_kt * 1.852 if pd.notna(wind_kt) else np.nan
                
                pressure_hpa = float(row.get('pressure_hpa', np.nan))
                pressure_drop = float(row.get('pressure_drop', np.nan))
                
                grade = str(row.get('grade', 'UNKNOWN')).strip()
                if grade == 'nan': grade = 'UNKNOWN'
                
                all_rows.append({
                    'cyclone_id': cyclone_id,
                    'name': name,
                    'year': year,
                    'basin': basin,
                    'timestamp_utc': timestamp,
                    'latitude': lat,
                    'longitude': lon,
                    'wind_original': wind_kt,
                    'wind_kmh': wind_kmh,
                    'pressure_hpa': pressure_hpa,
                    'pressure_drop_hpa': pressure_drop,
                    'imd_grade': grade,
                    'source_file': excel_file
                })
            except Exception as e:
                # ignore malformed rows like footers
                pass
                
    best_track_df = pd.DataFrame(all_rows)
    best_track_df = best_track_df.sort_values(by=['cyclone_id', 'timestamp_utc'])
    
    # Save best_track.csv
    best_track_df.to_csv('data/processed/best_track.csv', index=False)
    
    # Generate cyclone_master.csv
    master_rows = []
    
    # Define intensity taxonomy mapping for simplification
    # D: Depression, DD: Deep Depression, CS: Cyclonic Storm, SCS: Severe Cyclonic Storm,
    # VSCS: Very Severe Cyclonic Storm, ESCS: Extremely Severe Cyclonic Storm, SuCS: Super Cyclonic Storm
    stage_order = {'UNKNOWN': 0, 'D': 1, 'DD': 2, 'CS': 3, 'SCS': 4, 'VSCS': 5, 'ESCS': 6, 'SUCS': 7, 'SU CS': 7, 'SuCS': 7}
    
    for cid, group in best_track_df.groupby('cyclone_id'):
        name = group['name'].iloc[0]
        year = group['year'].iloc[0]
        basin = group['basin'].iloc[0]
        start_time = group['timestamp_utc'].min()
        end_time = group['timestamp_utc'].max()
        duration_hours = (end_time - start_time).total_seconds() / 3600
        obs_count = len(group)
        max_wind = group['wind_kmh'].max()
        max_pressure = group['pressure_hpa'].max()
        
        grades = group['imd_grade'].str.upper().tolist()
        max_stage = 'UNKNOWN'
        max_val = -1
        for g in grades:
            val = stage_order.get(g, 0)
            if val > max_val:
                max_val = val
                max_stage = g
                
        # Intensification / weakening events (simplified)
        wind_diff = group['wind_kmh'].diff().dropna()
        intensifying_events = (wind_diff > 0).sum()
        weakening_events = (wind_diff < 0).sum()
                
        master_rows.append({
            'cyclone_id': cid,
            'name': name,
            'year': year,
            'basin': basin,
            'start_time_utc': start_time,
            'end_time_utc': end_time,
            'duration_hours': duration_hours,
            'observation_count': obs_count,
            'max_wind_kmh': max_wind,
            'max_pressure_hpa': max_pressure,
            'max_stage': max_stage,
            'stages_observed': ','.join(sorted(set(grades))),
            'intensification_events': intensifying_events,
            'weakening_events': weakening_events
        })
        
    master_df = pd.DataFrame(master_rows)
    master_df.to_csv('data/processed/cyclone_master.csv', index=False)
    
    print("Ingestion complete!")
    print(f"Total best track observations: {len(best_track_df)}")
    print(f"Total cyclones found: {len(master_df)}")

if __name__ == '__main__':
    clean_and_ingest()
