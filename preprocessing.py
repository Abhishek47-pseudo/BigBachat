"""
Data Preprocessing Pipeline for Electricity Demand Time Series (Phase 18 Enhanced).
Handles timestamp parsing, frequency alignment, missing gap detection,
preservation of missingness indicators, dimensional scaling, and clean export.
"""

import os
import argparse
import pandas as pd
import numpy as np


class DataPreprocessor:
    """
    Data Preprocessing Pipeline for Electricity Demand Time Series.
    Enforces canonical units, missingness tracking, and feeder scaling.
    """

    def __init__(
        self,
        raw_path: str,
        output_path: str = "data/cleaned_hourly_demand.csv",
        feeder_customers: float = 14500.0,
        baseload_mw: float = 1200.0,
        region: str = "Mathura"
    ):
        self.raw_path = raw_path
        self.output_path = output_path
        self.feeder_customers = feeder_customers
        self.baseload_mw = baseload_mw
        self.region = region

    def load_and_aggregate(self) -> pd.DataFrame:
        """Load raw smart meter data and aggregate to hourly system-level series."""
        if not os.path.exists(self.raw_path):
            raise FileNotFoundError(f"Raw data file not found at: {self.raw_path}")

        print(f"[Preprocessing] Loading raw file: {self.raw_path}")
        df = pd.read_csv(self.raw_path)

        # Check schema
        if "h" in df.columns and "sum" in df.columns:
            # Hourly per-meter format from CEEW cache
            df["timestamp"] = pd.to_datetime(df["h"])
            grouped = df.groupby("timestamp").agg(
                mean_kwh=("sum", "mean"),
                total_kwh=("sum", "sum"),
                active_meters=("meter", "nunique")
            ).reset_index()
        elif "timestamp" in df.columns and "kwh" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            grouped = df.groupby("timestamp").agg(
                mean_kwh=("kwh", "mean"),
                total_kwh=("kwh", "sum"),
                active_meters=("meter_id", "nunique" if "meter_id" in df.columns else lambda x: 1)
            ).reset_index()
        else:
            # Generic timestamp / demand column fallback
            ts_col = [c for c in df.columns if "time" in c.lower() or "date" in c.lower()][0]
            val_col = [c for c in df.columns if "demand" in c.lower() or "kwh" in c.lower() or "val" in c.lower()][0]
            df["timestamp"] = pd.to_datetime(df[ts_col])
            grouped = df.groupby("timestamp").agg(
                mean_kwh=(val_col, "mean"),
                total_kwh=(val_col, "sum"),
                active_meters=(val_col, lambda x: 1)
            ).reset_index()

        grouped = grouped.sort_values("timestamp").reset_index(drop=True)
        return grouped

    def handle_missing_and_interpolate(self, df: pd.DataFrame) -> pd.DataFrame:
        """Ensure strict 1-hour uniform cadence, record missingness indicators, and interpolate missing gaps."""
        df = df.set_index("timestamp")
        min_ts, max_ts = df.index.min(), df.index.max()
        print(f"[Preprocessing] Timeline range: {min_ts} to {max_ts}")

        full_index = pd.date_range(start=min_ts, end=max_ts, freq="1h")
        missing_count = len(full_index) - len(df)
        print(f"[Preprocessing] Missing hourly timestamps in index: {missing_count} ({(missing_count/len(full_index))*100:.2f}%)")

        # Reindex to full uniform timeline
        df_reindexed = df.reindex(full_index)
        df_reindexed.index.name = "timestamp"

        # Explicitly preserve missingness indicators before interpolation
        is_missing = df_reindexed["mean_kwh"].isna()
        df_reindexed["is_interpolated"] = is_missing
        df_reindexed["origin"] = np.where(is_missing, "interpolated", "observed")

        # Time-based interpolation for gaps
        df_clean = df_reindexed.copy()
        df_clean["mean_kwh"] = df_clean["mean_kwh"].interpolate(method="time").bfill().ffill()
        if "total_kwh" in df_clean.columns:
            df_clean["total_kwh"] = df_clean["total_kwh"].interpolate(method="time").bfill().ffill()
        if "active_meters" in df_clean.columns:
            df_clean["active_meters"] = df_clean["active_meters"].ffill().bfill()

        # Add scaled system grid demand in Megawatts (MW) with formal provenance:
        # Feeder active power in MW = (mean_household_kwh * feeder_customers) + baseload_mw
        df_clean["demand_mw"] = (df_clean["mean_kwh"] * self.feeder_customers) + self.baseload_mw
        df_clean["demand_kwh"] = df_clean["mean_kwh"]
        df_clean["feeder_scaling_factor"] = self.feeder_customers
        df_clean["region"] = self.region
        df_clean["unit_demand_mw"] = "MW"
        df_clean["unit_demand_kwh"] = "kWh"

        df_clean = df_clean.reset_index()
        return df_clean

    def run(self) -> pd.DataFrame:
        """Execute full preprocessing pipeline and save to disk."""
        os.makedirs(os.path.dirname(self.output_path), exist_ok=True)
        raw_df = self.load_and_aggregate()
        clean_df = self.handle_missing_and_interpolate(raw_df)

        clean_df.to_csv(self.output_path, index=False)
        print(f"[Preprocessing] Cleaned dataset saved to: {self.output_path} ({len(clean_df)} records)")
        return clean_df


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Clean raw electricity demand time series data.")
    parser.add_argument(
        "--raw",
        type=str,
        default="plots/india/hourly_mathura2019.csv",
        help="Path to raw or aggregated input file"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/cleaned_hourly_demand.csv",
        help="Destination path for cleaned hourly demand"
    )
    args = parser.parse_args()

    preprocessor = DataPreprocessor(raw_path=args.raw, output_path=args.output)
    preprocessor.run()
