import pandas as pd
import numpy as np

# Set seed for reproducibility
np.random.seed(42)

# Date range: 3 years, hourly frequency
date_range = pd.date_range(start='2020-01-01', end='2022-12-31 23:00:00', freq='h')

# Create a DataFrame
df = pd.DataFrame({'datetime': date_range})

# Base demand + trend
df['base_demand'] = 120000 + np.arange(len(df)) * 0.5  # Base demand around 120,000 MW, slight upward trend

# Seasonal patterns (Summer peaks, winter drops)
df['month'] = df['datetime'].dt.month
# sine wave with peak in July (month 7)
df['seasonal_effect'] = np.sin((df['month'] - 4) * np.pi / 6) * 15000 

# Weekly pattern (lower on weekends)
df['dayofweek'] = df['datetime'].dt.dayofweek
# Weekend drop
df['weekly_effect'] = np.where(df['dayofweek'] >= 5, -8000, 0)

# Daily pattern (peaks in evening and morning)
df['hour'] = df['datetime'].dt.hour
# Morning peak around 10 AM, evening peak around 8 PM (20)
df['daily_effect'] = np.sin((df['hour'] - 6) * np.pi / 12) * 5000 + np.sin((df['hour'] - 14) * np.pi / 12) * 12000

# Noise
df['noise'] = np.random.normal(0, 2000, len(df))

# Calculate final demand
df['demand_MW'] = df['base_demand'] + df['seasonal_effect'] + df['weekly_effect'] + df['daily_effect'] + df['noise']

# --- Add defects for EDA ---

# 1. Missing values
missing_indices = np.random.choice(df.index, size=int(len(df) * 0.02), replace=False)
df.loc[missing_indices, 'demand_MW'] = np.nan

# 2. Outliers
outlier_indices = np.random.choice(df.index, size=int(len(df) * 0.001), replace=False)
df.loc[outlier_indices, 'demand_MW'] = df.loc[outlier_indices, 'demand_MW'] * np.random.uniform(1.5, 2.5, size=len(outlier_indices))

# 3. Duplicate timestamps
# Select a random day to duplicate
dup_start = np.random.choice(df.index[:-168])
dup_slice = df.iloc[dup_start:dup_start+24].copy()
df = pd.concat([df, dup_slice], ignore_index=True)

# Sort
df = df.sort_values('datetime').reset_index(drop=True)

# Drop helper columns
df = df[['datetime', 'demand_MW']]

# Save to CSV
df.to_csv('electricity_demand_india.csv', index=False)
print("Dataset generated successfully: electricity_demand_india.csv")
