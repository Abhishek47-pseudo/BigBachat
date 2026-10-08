import os
import tempfile
import pytest
import pandas as pd
import numpy as np
from features import FeatureEngineer


@pytest.fixture
def sample_cleaned_series():
    """Create a synthetic 240-hour cleaned demand time series DataFrame."""
    dates = pd.date_range("2024-01-01 00:00:00", periods=240, freq="1h")
    # Base load curve with daily cycle and slight noise
    demand_mw = 6500.0 + 1000.0 * np.sin(2 * np.pi * dates.hour / 24.0) + np.random.normal(0, 50, len(dates))
    df = pd.DataFrame({
        "timestamp": dates,
        "mean_kwh": demand_mw / 14500.0,
        "demand_mw": demand_mw,
        "demand_kwh": demand_mw / 14500.0
    })
    return df


def test_temporal_features(sample_cleaned_series):
    """Test calendar and cyclical feature extraction."""
    engineer = FeatureEngineer()
    df = engineer.add_temporal_features(sample_cleaned_series)

    expected_cols = [
        "hour", "day", "day_of_week", "day_of_month", "month",
        "week_of_year", "is_weekend", "is_peak_hour",
        "sin_hour", "cos_hour", "sin_month", "cos_month", "sin_dow", "cos_dow"
    ]
    for col in expected_cols:
        assert col in df.columns, f"Missing feature: {col}"

    # Check bounds
    assert df["hour"].min() >= 0 and df["hour"].max() <= 23
    assert df["is_peak_hour"].isin([0, 1]).all()
    # Peak hour should be 1 between 18:00 and 22:00
    peak_hours = df[df["hour"].between(18, 22)]["is_peak_hour"]
    assert (peak_hours == 1).all()


def test_lag_features(sample_cleaned_series):
    """Test autoregressive lag generation."""
    engineer = FeatureEngineer()
    df = engineer.add_lag_features(sample_cleaned_series, target_col="demand_mw")

    lags = [1, 2, 24, 48, 168]
    for lag in lags:
        col = f"demand_t-{lag}"
        assert col in df.columns
        # Verify correctness at index 170
        assert np.isclose(df.loc[170, col], sample_cleaned_series.loc[170 - lag, "demand_mw"])


def test_rolling_features(sample_cleaned_series):
    """Test rolling window statistical aggregations and no-leakage shift."""
    engineer = FeatureEngineer()
    df = engineer.add_rolling_features(sample_cleaned_series, target_col="demand_mw")

    rolling_cols = [
        "rolling_mean_24h", "rolling_std_24h", "rolling_min_24h",
        "rolling_max_24h", "rolling_mean_7d", "deviation_from_rolling_mean",
        "deviation_pct", "z_score"
    ]
    for col in rolling_cols:
        assert col in df.columns

    # Verify no data leakage: rolling_mean_24h at index 25 should match mean of indices 1..24
    expected_mean = sample_cleaned_series.loc[1:24, "demand_mw"].mean()
    assert np.isclose(df.loc[25, "rolling_mean_24h"], expected_mean)


def test_feature_pipeline_run(sample_cleaned_series):
    """Test complete pipeline run and drop of warm-up hours."""
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as in_f, \
         tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as out_f:
        sample_cleaned_series.to_csv(in_f.name, index=False)
        in_path = in_f.name
        out_path = out_f.name

    try:
        engineer = FeatureEngineer(input_path=in_path, output_path=out_path)
        processed = engineer.run()

        # Initial length was 240, after dropping 168h warm-up, remaining is 72
        assert len(processed) == 240 - 168
        assert processed.isna().sum().sum() == 0
        assert os.path.exists(out_path)
    finally:
        if os.path.exists(in_path):
            os.remove(in_path)
        if os.path.exists(out_path):
            os.remove(out_path)
