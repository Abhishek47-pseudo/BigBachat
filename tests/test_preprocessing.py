import os
import tempfile
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from preprocessing import DataPreprocessor


@pytest.fixture
def sample_raw_data_file():
    """Create a temporary CSV file with sample hourly smart meter data."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        dates = pd.date_range("2024-01-01 00:00:00", periods=48, freq="1h")
        records = []
        for d in dates:
            # Leave out hour 10 and 25 to test missing gap detection
            if d.hour in [10] and d.day == 1:
                continue
            if d.hour in [1] and d.day == 2:
                continue
            records.append({
                "timestamp": d.strftime("%Y-%m-%d %H:%M:%S"),
                "kwh": round(0.40 + 0.1 * np.sin(d.hour), 4),
                "meter_id": "MH_001"
            })
        df = pd.DataFrame(records)
        df.to_csv(f.name, index=False)
        temp_path = f.name

    yield temp_path

    if os.path.exists(temp_path):
        os.remove(temp_path)


def test_load_and_aggregate(sample_raw_data_file):
    """Test raw data ingestion, schema parsing, and hourly aggregation."""
    preprocessor = DataPreprocessor(raw_path=sample_raw_data_file)
    df = preprocessor.load_and_aggregate()

    assert not df.empty
    assert "timestamp" in df.columns
    assert "mean_kwh" in df.columns
    assert "total_kwh" in df.columns
    assert pd.api.types.is_datetime64_any_dtype(df["timestamp"])
    # Verify missing hours exist in raw data
    assert len(df) == 46


def test_handle_missing_and_interpolate(sample_raw_data_file):
    """Test reindexing to strict 1-hour uniform cadence and gap interpolation."""
    preprocessor = DataPreprocessor(raw_path=sample_raw_data_file)
    raw_df = preprocessor.load_and_aggregate()
    clean_df = preprocessor.handle_missing_and_interpolate(raw_df)

    # 48 hours continuous index
    assert len(clean_df) == 48
    assert clean_df["mean_kwh"].isna().sum() == 0
    assert "demand_mw" in clean_df.columns
    assert "demand_kwh" in clean_df.columns
    # Check that demand_mw scaling produces expected MW scale (~6000-8000 MW)
    assert clean_df["demand_mw"].min() > 1000.0


def test_preprocessor_end_to_end(sample_raw_data_file):
    """Test full execution of DataPreprocessor pipeline and file generation."""
    with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as out_f:
        out_path = out_f.name

    try:
        preprocessor = DataPreprocessor(raw_path=sample_raw_data_file, output_path=out_path)
        result_df = preprocessor.run()

        assert os.path.exists(out_path)
        saved_df = pd.read_csv(out_path)
        assert len(saved_df) == 48
        assert len(result_df) == 48
    finally:
        if os.path.exists(out_path):
            os.remove(out_path)


def test_preprocessor_invalid_path():
    """Test error handling when raw file does not exist."""
    preprocessor = DataPreprocessor(raw_path="non_existent_file.csv")
    with pytest.raises(FileNotFoundError):
        preprocessor.load_and_aggregate()
