# Exploratory Data Analysis: Indian Household Electricity Bill

Based on your provided Kaggle dataset, here is the initial data inspection and analysis.

> [!NOTE] 
> **Time-Series Constraint:** The dataset contains a `Month` column (1-12) but does not have granular daily/hourly timestamps. Therefore, specific metrics like daily patterns, weekly patterns, date range, and frequency inference cannot be directly computed. We are using `ElectricityBill` as the primary proxy for "Demand".

## 1. Data Inspection

**Shape:** 45,345 rows, 12 columns
**Columns:** `['Fan', 'Refrigerator', 'AirConditioner', 'Television', 'Monitor', 'MotorPump', 'Month', 'City', 'Company', 'MonthlyHours', 'TariffRate', 'ElectricityBill']`

* **Missing Values:** `0` (The dataset is completely clean of null values).
* **Duplicate Rows:** `45,333` duplicates. (Since the features are simple integers like number of fans and month, many households share the exact same configuration, leading to identical rows).
* **Outliers (IQR Method):**
  * `Refrigerator`: 8,274
  * `Monitor`: 8,971
  * `MonthlyHours`: 115
  * `ElectricityBill`: 161

## 2. Demand Distribution (Electricity Bill)

The average monthly electricity bill (demand proxy) is **₹4,311** with a standard deviation of **₹1,073**. The minimum bill is ₹807 and the maximum is ₹8,286.

![Demand Distribution](C:/Users/HP/.gemini/antigravity-ide/brain/c428e139-d0b3-4905-9c5c-1d4452ce0d40/demand_distribution.png)

## 3. Monthly/Seasonal Patterns

Since we only have monthly data, we can observe the variance in bills across different months. 

![Monthly Patterns](C:/Users/HP/.gemini/antigravity-ide/brain/c428e139-d0b3-4905-9c5c-1d4452ce0d40/monthly_patterns.png)

## 4. Usage vs. Bill

There is a clear expected relationship between the total `MonthlyHours` of appliance usage and the final `ElectricityBill`.

![Usage vs Bill](C:/Users/HP/.gemini/antigravity-ide/brain/c428e139-d0b3-4905-9c5c-1d4452ce0d40/hours_vs_bill.png)

## Forecasting Horizon Determination

Since this dataset lacks granular time-series data (like hourly or daily timestamps) and instead focuses on appliance counts and aggregated monthly metrics, it is **not suitable for short-term load forecasting (STLF)**. 

Instead, this data is best suited for:
1. **Regression Modeling:** Predicting the `ElectricityBill` based on the household's appliance configuration and city.
2. **Long-Term Planning:** Estimating average monthly consumption profiles.

If your goal is to build an hourly or daily forecasting model, we would need to source a different dataset with explicit datetime indices.
