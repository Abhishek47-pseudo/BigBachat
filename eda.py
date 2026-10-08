import kagglehub
import os
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import json

# Set up matplotlib style
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_context("notebook", font_scale=1.2)

artifact_dir = r"C:\Users\HP\.gemini\antigravity-ide\brain\c2b375e9-eaf2-4f79-a537-868bcb6b255a"

# Download dataset
path = kagglehub.dataset_download("ziya07/smart-meter-electricity-consumption-dataset")
csv_files = [f for f in os.listdir(path) if f.endswith('.csv')]
csv_path = os.path.join(path, csv_files[0])

# Load data
df = pd.read_csv(csv_path)

# Convert Timestamp to datetime
df['Timestamp'] = pd.to_datetime(df['Timestamp'])

# 1. Date Range
start_date = df['Timestamp'].min()
end_date = df['Timestamp'].max()

# 2. Missing values
missing_values = df.isnull().sum().to_dict()

# 3. Duplicate timestamps
duplicate_timestamps = df['Timestamp'].duplicated().sum()

# Sort and set index
df = df.sort_values('Timestamp').set_index('Timestamp')

# 4. Frequency
# Infer frequency
inferred_freq = pd.infer_freq(df.index)
if inferred_freq is None:
    # try manual freq
    diffs = df.index.to_series().diff().value_counts()
    inferred_freq = str(diffs.index[0])

# 5. Outliers
# We can use IQR method for 'Electricity_Consumed'
Q1 = df['Electricity_Consumed'].quantile(0.25)
Q3 = df['Electricity_Consumed'].quantile(0.75)
IQR = Q3 - Q1
outliers = df[(df['Electricity_Consumed'] < (Q1 - 1.5 * IQR)) | (df['Electricity_Consumed'] > (Q3 + 1.5 * IQR))]
num_outliers = len(outliers)

# 6. Demand distribution
stats = df['Electricity_Consumed'].describe().to_dict()

print("--- INSPECTION RESULTS ---")
print(f"Date Range: {start_date} to {end_date}")
print(f"Missing Values: {missing_values}")
print(f"Duplicate Timestamps: {duplicate_timestamps}")
print(f"Inferred Frequency: {inferred_freq}")
print(f"Outliers (IQR method): {num_outliers}")
print(f"Demand Distribution Stats: {stats}")

# --- VISUALIZATIONS ---

# 1. Demand over time
plt.figure(figsize=(15, 6))
plt.plot(df.index, df['Electricity_Consumed'], alpha=0.8, color='teal', linewidth=0.5)
plt.title('Electricity Demand Over Time')
plt.xlabel('Time')
plt.ylabel('Electricity Consumed')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'demand_over_time.png'), dpi=150)
plt.close()

# Add time features for grouped plots
df['Hour'] = df.index.hour
df['DayOfWeek'] = df.index.dayofweek
df['DayName'] = df.index.day_name()
df['Month'] = df.index.month
df['MonthName'] = df.index.month_name()
df['Date'] = df.index.date

# 2. Daily patterns
plt.figure(figsize=(12, 6))
sns.boxplot(x='Hour', y='Electricity_Consumed', data=df, color='skyblue')
plt.title('Daily Electricity Demand Pattern (by Hour)')
plt.xlabel('Hour of Day')
plt.ylabel('Electricity Consumed')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'daily_pattern.png'), dpi=150)
plt.close()

# 3. Weekly patterns
plt.figure(figsize=(12, 6))
sns.boxplot(x='DayOfWeek', y='Electricity_Consumed', data=df, palette='Set2', hue='DayOfWeek', legend=False)
plt.xticks(ticks=range(7), labels=['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'])
plt.title('Weekly Electricity Demand Pattern (by Day of Week)')
plt.xlabel('Day of Week')
plt.ylabel('Electricity Consumed')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'weekly_pattern.png'), dpi=150)
plt.close()

# 4. Monthly/seasonal patterns
plt.figure(figsize=(12, 6))
sns.boxplot(x='Month', y='Electricity_Consumed', data=df, palette='Spectral', hue='Month', legend=False)
plt.title('Monthly Electricity Demand Pattern')
plt.xlabel('Month')
plt.ylabel('Electricity Consumed')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'monthly_pattern.png'), dpi=150)
plt.close()

# 5. Peak demand
# Daily peak demand
daily_peak = df.groupby('Date')['Electricity_Consumed'].max()
plt.figure(figsize=(15, 6))
plt.plot(daily_peak.index, daily_peak.values, color='crimson')
plt.title('Daily Peak Electricity Demand')
plt.xlabel('Date')
plt.ylabel('Peak Demand')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'peak_demand.png'), dpi=150)
plt.close()

# Demand Distribution Plot (Histogram)
plt.figure(figsize=(10, 6))
sns.histplot(df['Electricity_Consumed'], bins=50, kde=True, color='purple')
plt.title('Distribution of Electricity Demand')
plt.xlabel('Electricity Consumed')
plt.ylabel('Frequency')
plt.tight_layout()
plt.savefig(os.path.join(artifact_dir, 'demand_distribution.png'), dpi=150)
plt.close()

# Forecasting horizon recommendation
total_days = (end_date - start_date).days
print(f"Total days: {total_days}")
if total_days > 365:
    horizon = "Up to 1 month (Short-term), or 1 year (Long-term)"
else:
    horizon = "Up to 1-2 weeks (Short-term)"
print(f"Forecasting Horizon Recommendation: {horizon}")

results = {
    'start_date': str(start_date),
    'end_date': str(end_date),
    'missing_values': missing_values,
    'duplicate_timestamps': int(duplicate_timestamps),
    'inferred_freq': str(inferred_freq),
    'num_outliers': int(num_outliers),
    'total_points': len(df),
    'stats': {k: float(v) for k, v in stats.items()},
    'total_days': total_days,
    'horizon': horizon
}
with open(os.path.join(artifact_dir, 'inspection_results.json'), 'w') as f:
    json.dump(results, f, indent=4)

print("Analysis complete. Check artifact directory for images and results.")
