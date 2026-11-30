"""
Multi-Region Dataset Expansion & Covariates Service for BigBachat.
Provides multi-region electricity demand profiles with regional covariates:
ambient temperature, holidays, and Time-of-Day (ToD) tariff windows.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date
import pandas as pd
import numpy as np


class MultiRegionService:
    """Manages regional profiles, weather covariates, and holiday calendars."""

    REGIONAL_CONFIGS = {
        "Mathura": {
            "state": "Uttar Pradesh",
            "discom": "DVVNL",
            "base_load_mw": 1200.0,
            "feeder_customers": 14500.0,
            "peak_hours": [18, 19, 20, 21, 22, 23],
            "summer_avg_temp": 38.0,
            "winter_avg_temp": 14.0,
        },
        "Delhi": {
            "state": "Delhi",
            "discom": "BSES Rajdhani",
            "base_load_mw": 2500.0,
            "feeder_customers": 22000.0,
            "peak_hours": [14, 15, 21, 22, 23, 0],
            "summer_avg_temp": 41.0,
            "winter_avg_temp": 12.0,
        },
        "Mumbai": {
            "state": "Maharashtra",
            "discom": "MSEDCL / Adani Electricity",
            "base_load_mw": 3200.0,
            "feeder_customers": 28000.0,
            "peak_hours": [9, 10, 11, 18, 19, 20],
            "summer_avg_temp": 34.0,
            "winter_avg_temp": 24.0,
        },
        "Bengaluru": {
            "state": "Karnataka",
            "discom": "BESCOM",
            "base_load_mw": 2100.0,
            "feeder_customers": 19000.0,
            "peak_hours": [8, 9, 10, 18, 19, 20, 21],
            "summer_avg_temp": 31.0,
            "winter_avg_temp": 18.0,
        }
    }

    # Standard national & regional gazetted holidays (samples for calendar lookup)
    INDIAN_HOLIDAYS_2019_2024 = {
        "2019-01-26", "2019-03-21", "2019-08-15", "2019-10-02", "2019-10-27",
        "2024-01-26", "2024-03-25", "2024-08-15", "2024-10-02", "2024-11-01"
    }

    @classmethod
    def get_supported_regions(cls) -> List[str]:
        return list(cls.REGIONAL_CONFIGS.keys())

    @classmethod
    def get_region_config(cls, region: str) -> Dict[str, Any]:
        return cls.REGIONAL_CONFIGS.get(region, cls.REGIONAL_CONFIGS["Mathura"])

    @classmethod
    def enrich_with_covariates(cls, df: pd.DataFrame, region: str = "Mathura") -> pd.DataFrame:
        """
        Enrich hourly demand dataframe with temperature, holiday, and ToD peak flags.
        """
        enriched = df.copy()
        config = cls.get_region_config(region)

        if not pd.api.types.is_datetime64_any_dtype(enriched["timestamp"]):
            enriched["timestamp"] = pd.to_datetime(enriched["timestamp"])

        hours = enriched["timestamp"].dt.hour
        months = enriched["timestamp"].dt.month
        dates = enriched["timestamp"].dt.strftime("%Y-%m-%d")

        # 1. Temperature model (sinusoidal diurnal + seasonal cycle)
        summer_temp = config["summer_avg_temp"]
        winter_temp = config["winter_avg_temp"]
        # seasonal base
        seasonal_temp = winter_temp + (summer_temp - winter_temp) * np.sin(np.pi * (months - 1) / 11.0)
        # diurnal swing (coolest at 5 AM, warmest at 2 PM)
        diurnal_swing = 5.0 * np.sin(2 * np.pi * (hours - 5) / 24.0)
        enriched["temperature_c"] = np.round(seasonal_temp + diurnal_swing, 1)

        # 2. Holiday indicator
        enriched["is_holiday"] = dates.isin(cls.INDIAN_HOLIDAYS_2019_2024) | (enriched["timestamp"].dt.dayofweek == 6)

        # 3. Peak ToD window indicator
        peak_hours = set(config["peak_hours"])
        enriched["is_peak_window"] = hours.isin(peak_hours)

        enriched["region"] = region
        return enriched

    @classmethod
    def generate_regional_synthetic_series(
        cls,
        region: str,
        start_date: str = "2024-01-01",
        periods: int = 168  # 1 week of hourly data
    ) -> pd.DataFrame:
        """Generate scientifically grounded regional demand profile for cross-region validation."""
        config = cls.get_region_config(region)
        timestamps = pd.date_range(start=start_date, periods=periods, freq="1h")
        
        hours = timestamps.hour
        day_of_week = timestamps.dayofweek
        
        # Diurnal pattern
        diurnal = 0.35 + 0.15 * np.sin(2 * np.pi * (hours - 6) / 24.0)
        # Evening peak boost
        evening_boost = np.where(np.isin(hours, config["peak_hours"]), 0.12, 0.0)
        # Weekend reduction
        weekend_factor = np.where(day_of_week >= 5, 0.92, 1.0)
        
        mean_kwh = np.round((diurnal + evening_boost) * weekend_factor, 4)
        active_meters = int(config["feeder_customers"] / 500.0)
        total_kwh = np.round(mean_kwh * active_meters, 2)
        
        # Scaled feeder power MW
        feeder_energy_mwh = np.round((mean_kwh * config["feeder_customers"]) / 1000.0, 3)
        demand_mw = np.round(feeder_energy_mwh + config["base_load_mw"], 1)
        
        df = pd.DataFrame({
            "timestamp": timestamps,
            "region": region,
            "sample_active_meters": active_meters,
            "sample_mean_kwh": mean_kwh,
            "sample_total_kwh": total_kwh,
            "feeder_scaling_factor": config["feeder_customers"],
            "demand_mw": demand_mw,
            "demand_kwh": mean_kwh,
            "is_interpolated": False,
            "origin": "simulated"
        })
        
        return cls.enrich_with_covariates(df, region=region)
