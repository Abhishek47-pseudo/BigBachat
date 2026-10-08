import os
import argparse
import pandas as pd
import numpy as np

class FeatureEngineer:
    """
    Feature Engineering Pipeline for Electricity Demand Modeling.
    Generates temporal, calendar, cyclical, lag, and rolling statistical features.
    """

    def __init__(self, input_path: str = "data/cleaned_hourly_demand.csv", output_path: str = "data/processed_data.csv"):
        self.input_path = input_path
        self.output_path = output_path

    def add_temporal_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add calendar and intraday temporal features."""
        df = df.copy()
        ts = df["timestamp"]

        df["hour"] = ts.dt.hour
        df["day"] = ts.dt.day
        df["day_of_week"] = ts.dt.dayofweek          # Monday=0, Sunday=6
        df["day_of_month"] = ts.dt.day
        df["month"] = ts.dt.month
        # ISO calendar week
        df["week_of_year"] = ts.dt.isocalendar().week.astype(int)
        df["is_weekend"] = df["day_of_week"].isin([5, 6]).astype(int)

        # Indian Tariff / ToD (Time-of-Day) Peak window: 18:00 - 22:00
        df["is_peak_hour"] = df["hour"].between(18, 22).astype(int)

        # Cyclical transformations for periodicity
        df["sin_hour"] = np.sin(2 * np.pi * df["hour"] / 24.0)
        df["cos_hour"] = np.cos(2 * np.pi * df["hour"] / 24.0)
        df["sin_month"] = np.sin(2 * np.pi * df["month"] / 12.0)
        df["cos_month"] = np.cos(2 * np.pi * df["month"] / 12.0)
        df["sin_dow"] = np.sin(2 * np.pi * df["day_of_week"] / 7.0)
        df["cos_dow"] = np.cos(2 * np.pi * df["day_of_week"] / 7.0)

        return df

    def add_lag_features(self, df: pd.DataFrame, target_col: str = "demand_mw") -> pd.DataFrame:
        """
        Add autoregressive lag features:
        - demand_t-1 (previous hour)
        - demand_t-2 (2 hours ago)
        - demand_t-24 (previous day same hour)
        - demand_t-48 (2 days ago same hour)
        - demand_t-168 (previous week same hour)
        """
        df = df.copy()
        lags = [1, 2, 24, 48, 168]
        for lag in lags:
            df[f"demand_t-{lag}"] = df[target_col].shift(lag)

        # Also provide lags for per-meter kwh if present
        if "demand_kwh" in df.columns:
            for lag in [1, 24, 168]:
                df[f"kwh_t-{lag}"] = df["demand_kwh"].shift(lag)

        return df

    def add_rolling_features(self, df: pd.DataFrame, target_col: str = "demand_mw") -> pd.DataFrame:
        """
        Add rolling statistical aggregations:
        - rolling_mean_24h: 24-hour moving average
        - rolling_std_24h: 24-hour moving standard deviation
        - rolling_mean_7d: 168-hour moving average (7 days)
        - rolling_min_24h, rolling_max_24h: 24-hour extremes
        """
        df = df.copy()

        # Shift by 1 step so rolling statistics do not leak current-hour target
        shifted = df[target_col].shift(1)

        df["rolling_mean_24h"] = shifted.rolling(window=24, min_periods=1).mean()
        df["rolling_std_24h"] = shifted.rolling(window=24, min_periods=1).std().fillna(0.0)
        df["rolling_min_24h"] = shifted.rolling(window=24, min_periods=1).min()
        df["rolling_max_24h"] = shifted.rolling(window=24, min_periods=1).max()

        # 7-day rolling window (168 hours)
        df["rolling_mean_7d"] = shifted.rolling(window=168, min_periods=24).mean()
        # Backfill initial warm-up period of 7-day window with 24h rolling mean
        df["rolling_mean_7d"] = df["rolling_mean_7d"].fillna(df["rolling_mean_24h"])

        # Deviation from moving average
        df["deviation_from_rolling_mean"] = df[target_col] - df["rolling_mean_24h"]
        df["deviation_pct"] = ((df[target_col] - df["rolling_mean_24h"]) / df["rolling_mean_24h"].replace(0, np.nan)) * 100.0
        df["deviation_pct"] = df["deviation_pct"].fillna(0.0)

        # Statistical rolling Z-score
        safe_std = df["rolling_std_24h"].replace(0, np.nan).fillna(1.0)
        df["z_score"] = (df[target_col] - df["rolling_mean_24h"]) / safe_std

        return df

    def run(self) -> pd.DataFrame:
        """Execute full feature engineering pipeline and save processed data."""
        if not os.path.exists(self.input_path):
            raise FileNotFoundError(f"Input file not found: {self.input_path}")

        print(f"[Feature Engineering] Reading cleaned series: {self.input_path}")
        df = pd.read_csv(self.input_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])

        df = self.add_temporal_features(df)
        df = self.add_lag_features(df, target_col="demand_mw")
        df = self.add_rolling_features(df, target_col="demand_mw")

        # Trim warm-up period (first 168 hours = 7 days) where t-168 lag is NaN
        initial_len = len(df)
        df_model_ready = df.dropna().reset_index(drop=True)
        dropped_warmup = initial_len - len(df_model_ready)
        print(f"[Feature Engineering] Dropped {dropped_warmup} initial warm-up hours for 168h lags.")
        print(f"[Feature Engineering] Final model-ready rows: {len(df_model_ready)}")

        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        df_model_ready.to_csv(self.output_path, index=False)
        print(f"[Feature Engineering] Successfully exported to: {self.output_path}")

        return df_model_ready


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generate features for electricity demand modeling.")
    parser.add_argument(
        "--input",
        type=str,
        default="data/cleaned_hourly_demand.csv",
        help="Path to cleaned hourly demand data"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/processed_data.csv",
        help="Path to save processed feature dataset"
    )
    args = parser.parse_args()

    engineer = FeatureEngineer(input_path=args.input, output_path=args.output)
    engineer.run()
