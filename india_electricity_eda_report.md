# Smart Meter Electricity Consumption EDA (India - CEEW Dataset)

This document contains the exploratory data analysis for the **Electricity Smart Meter Data from India** (`pythonafroz/electricity-smart-meter-data-from-india`, CEEW Mathura & Bareilly) to understand the electricity demand patterns before predictive modeling.

---

## 1. Dataset Inspection

The dataset provides both granular high-frequency readings (~3-minute to 15-minute intervals across 38 smart meters in Mathura) and long-term daily aggregated readings across Mathura and Bareilly (2019–2021).

### A. Hourly System-Level Series (Mathura 2019)
The granular raw readings (3,588,874 records) were resampled to hourly system-level consumption (mean kWh per meter per hour):

- **Date Range**: `2019-05-01 00:00:00` to `2019-12-31 23:00:00`
- **Total Duration**: 245 Days (~8 months)
- **Total Data Points**: 5,880 hourly observations (5,808 active, 72 missing gaps)
- **Frequency**: Hourly (`1h`)
- **Missing Values / Gaps**: 72 missing hours (1.22% of timeline due to power cuts or telemetry downtime)
- **Duplicate Timestamps**: None (0 duplicates)
- **Outliers**: 12 outliers identified via the IQR method (0.21% of the dataset)
- **Peak Hourly Demand**: 1.179 kWh/meter recorded on `2019-05-10 00:00:00`
- **Average Peak Hour**: Hour 23 (11:00 PM)

#### Demand Distribution Statistics (Hourly kWh per meter)
- **Mean**: 0.3985 kWh
- **Standard Deviation**: 0.2224 kWh
- **Min**: 0.0291 kWh
- **25th Percentile**: 0.2237 kWh
- **Median (50%)**: 0.3511 kWh
- **75th Percentile**: 0.5357 kWh
- **Max**: 1.1794 kWh
- **Distribution Skewness**: +0.725 (moderately right-skewed)

### B. Multi-Year Daily Aggregated Series (Mathura & Bareilly 2019–2021)
- **Date Range**: `2019-05-01` to `2021-10-31`
- **Total Duration**: 906 days (~2.5 years)
- **Missing Values**: None (0 missing in cleaned aggregations)
- **Duplicate Timestamps**: None (0 duplicates per meter/date)

---

## 2. Visualizations

### Demand Over Time
Displays the full 8-month hourly demand timeline (Mathura 2019), showing seasonal transitions from scorching summer cooling peaks down to mild winter consumption.
![Demand Over Time](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/demand_over_time.png)

### Multi-Year Daily Consumption (2019–2021)
Presents the continuous daily mean electricity consumption across all meters in Bareilly and Mathura spanning 2.5 years, clearly highlighting recurring yearly cycles.
![Daily Mean Consumption (BR + MH)](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/daily_all.png)

### Demand Distribution
A histogram with Kernel Density Estimation (KDE) demonstrating that most hourly consumption values cluster between 0.20 and 0.55 kWh per meter, with a gentle right tail representing extreme peak events.
![Demand Distribution](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/distribution.png)

### Daily Peak Demand
Tracks the single highest hourly demand observed for each calendar day across 2019. High peak volatility occurs in May–July, followed by steady decline into autumn.
![Daily Peak Demand](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/peak_demand.png)

### Daily Patterns (Intraday by Hour)
Examines diurnal seasonality across the 24 hours of the day. Demand dips during midday working/school hours (around 10:00 AM – 1:00 PM at ~0.26 kWh) and ramps sharply through the evening, peaking late at night (22:00 – 23:00 at ~0.53 kWh) when residents are home using cooling appliances.
![Daily Pattern](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/daily_pattern.png)

### Weekly Patterns (by Day of Week)
Shows average electricity consumption grouped across days of the week. Unlike commercial grids that drop on weekends, residential Indian consumption remains remarkably consistent throughout the week (0.387 kWh on Monday to 0.410 kWh on Wednesday).
![Weekly Pattern](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/weekly_pattern.png)

### Monthly / Seasonal Patterns
Monthly averages clearly reveal North India's climate-driven demand cycle: June peaks highest at 0.584 kWh due to heatwaves and cooling loads, before declining by ~74% to 0.152 kWh in December.
![Monthly Pattern](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/monthly_pattern.png)

### Weekday vs. Hour Heatmap
A two-dimensional intensity map demonstrating that high evening/nighttime load is consistent across every day of the week, with little distinction between weekdays and weekends.
![Heatmap](C:/Users/HP/.gemini/antigravity-ide/brain/8d0cb841-b55a-4285-a077-50e84f3cc5e8/heatmap.png)

---

## 3. Forecasting Horizon Recommendation

Based on the temporal characteristics and resolution of this dataset:

1. **Primary Recommendation: Day-Ahead Hourly Forecast (Horizon = 24 Hours / 24 Steps)**
   - **Rationale**: The intraday cycle displays high predictability with consistent evening peaks. Day-ahead dispatch and peak-shaving are the most practical use cases for utility planning and consumer demand response.
   - **Recommended Models**: LightGBM / XGBoost with lag features, SARIMAX (seasonal period $m = 24$), or LSTM / N-BEATS.

2. **Secondary Recommendation: Week-Ahead Forecast (Horizon = 168 Hours / 7 Days)**
   - **Rationale**: Useful for weekly grid planning and storage management, capturing weekly rhythm with rolling averages.

3. **Long-Term Seasonal Planning (Horizon = 1 to 3 Months)**
   - **Rationale**: For predicting multi-month seasonal transitions (summer surge vs. winter drop), the multi-year daily aggregated dataset (906 days) should be utilized rather than the 8-month hourly slice to capture complete annual seasonality.

> [!TIP]
> **Preprocessing Requirement Before Training**:
> The 72 missing hourly timestamps should be imputed using forward-fill or linear interpolation before feeding into sequence models. Additionally, time-based features (`hour`, `day_of_week`, `month`, and cooling degree indicators) will serve as high-importance predictors.
