import os
import pandas as pd

# Create directories
directories = [
    'data/raw/imd',
    'data/interim/matched_observations',
    'data/interim/cyclone_crops',
    'data/interim/extracted_features',
    'data/processed',
    'src/data',
    'src/preprocessing',
    'src/features',
    'src/models',
    'src/evaluation',
    'src/visualization',
    'notebooks',
    'models',
    'dashboard',
    'configs',
    'docs',
    'tests'
]

for d in directories:
    os.makedirs(d, exist_ok=True)

# Inspect excel
excel_file = '78b4b0_Best_Tracks__Data__1982-2026_.xlsx'
try:
    xl = pd.ExcelFile(excel_file)
    print("Sheets in the workbook:")
    for sheet in xl.sheet_names:
        print(f" - {sheet}")
        
    print("\nReading a few sheets to inspect columns...")
    for sheet in xl.sheet_names[:5] + xl.sheet_names[-5:]:
        df = pd.read_excel(excel_file, sheet_name=sheet)
        print(f"\nSheet: {sheet}")
        print("Columns:", list(df.columns))
        print("First row:", df.iloc[0].to_dict() if len(df) > 0 else "Empty")
except Exception as e:
    print("Error:", e)
