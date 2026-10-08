import kagglehub
import os
import pandas as pd
import glob
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns

print("Downloading dataset...")
# Download latest version
path = kagglehub.dataset_download("suraj520/indian-household-electricity-bill")

print("Path to dataset files:", path)

# Find the CSV file
csv_files = glob.glob(os.path.join(path, "*.csv"))
if not csv_files:
    print("No CSV files found in the downloaded dataset.")
    exit(1)

csv_path = csv_files[0]
print(f"Loading data from {csv_path}")

# Load into Pandas
df = pd.read_csv(csv_path)

print(f"\n--- DATASET OVERVIEW ---")
print(df.head())
print(f"Shape: {df.shape}")
print("\nColumns:", df.columns.tolist())

# Attempt to find datetime column and target demand column
# Usually datetime is 'date', 'time', 'timestamp', 'datetime' etc.
# Demand might be 'demand', 'consumption', 'power', 'units' etc.

print("\n--- EDA RESULTS ---")

# 1. Missing values
print("\n[Missing Values]")
print(df.isnull().sum())

# Determine the time column and sort
time_cols = [c for c in df.columns if 'date' in c.lower() or 'time' in c.lower() or 'month' in c.lower()]
demand_cols = [c for c in df.columns if 'bill' in c.lower() or 'amount' in c.lower() or 'unit' in c.lower() or 'consumption' in c.lower() or 'demand' in c.lower()]

print(f"Identified time columns: {time_cols}")
print(f"Identified demand/value columns: {demand_cols}")

# To perform the requested time series operations we need a datetime index.
if time_cols:
    time_col = time_cols[0]
    df['datetime'] = pd.to_datetime(df[time_col], errors='coerce')
    df = df.dropna(subset=['datetime'])
    df = df.sort_values('datetime')
    
    # 2. Duplicate timestamps
    print("\n[Duplicate Timestamps]")
    duplicates = df.duplicated(subset=['datetime']).sum()
    print(f"Duplicates found: {duplicates}")
    
    # 3. Frequency
    print("\n[Frequency]")
    freq = pd.infer_freq(df['datetime'].unique())
    print(f"Inferred Frequency: {freq}")
    
    # 4. Date range
    print("\n[Date Range]")
    print(f"Start: {df['datetime'].min()}")
    print(f"End: {df['datetime'].max()}")
else:
    print("\n[Warning] Could not clearly identify a datetime column to check duplicates/frequency/date range.")

# 5. Outliers
print("\n[Outliers (using IQR on numerical columns)]")
num_cols = df.select_dtypes(include=[np.number]).columns
for col in num_cols:
    Q1 = df[col].quantile(0.25)
    Q3 = df[col].quantile(0.75)
    IQR = Q3 - Q1
    lower = Q1 - 1.5 * IQR
    upper = Q3 + 1.5 * IQR
    outliers = df[(df[col] < lower) | (df[col] > upper)]
    print(f"  {col}: {len(outliers)} outliers")

# 6. Demand distribution
print("\n[Distribution Stats]")
if demand_cols:
    print(df[demand_cols[0]].describe())
else:
    print(df.describe())

print("\nData loaded and initial EDA completed. Visualizations will require column mapping.")
