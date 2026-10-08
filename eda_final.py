import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import os

# Create figures directory
os.makedirs('plots', exist_ok=True)

# Path found from previous run
csv_path = r'C:\Users\HP\.cache\kagglehub\datasets\suraj520\indian-household-electricity-bill\versions\1\electricity_bill_dataset.csv'
df = pd.read_csv(csv_path)

sns.set_theme(style="whitegrid")

# 1. Demand/Bill distribution
plt.figure(figsize=(10, 6))
sns.histplot(df['ElectricityBill'], bins=50, kde=True, color='blue')
plt.title('Distribution of Electricity Bill (Demand proxy)')
plt.xlabel('Electricity Bill (INR)')
plt.ylabel('Frequency')
plt.savefig('plots/demand_distribution.png')
plt.close()

# 2. Monthly/Seasonal patterns
plt.figure(figsize=(12, 6))
sns.boxplot(x='Month', y='ElectricityBill', data=df, palette='viridis')
plt.title('Monthly Electricity Bill Patterns')
plt.xlabel('Month (1-12)')
plt.ylabel('Electricity Bill (INR)')
plt.savefig('plots/monthly_patterns.png')
plt.close()

# 3. Monthly Hours vs Bill
plt.figure(figsize=(10, 6))
sns.scatterplot(x='MonthlyHours', y='ElectricityBill', data=df, alpha=0.3, hue='Month', palette='tab10')
plt.title('Monthly Hours vs Electricity Bill')
plt.xlabel('Monthly Hours')
plt.ylabel('Electricity Bill (INR)')
plt.savefig('plots/hours_vs_bill.png')
plt.close()

print("Visualizations created in 'plots' folder.")
