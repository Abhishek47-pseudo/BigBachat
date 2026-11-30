"""
Comprehensive Test Suite for BigBachat Phase 18:
Data Integrity, Unit Validation & Pipeline Reliability.
"""

import os
import sys
import tempfile
import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

# Ensure backend directory is in python path
sys.path.insert(0, os.path.abspath("backend"))

from schemas.canonical_data import (
    CanonicalMeterReading,
    CanonicalHourlyDemand,
    RecordOrigin,
    DataQualityMetrics,
    DatasetProvenanceRecord
)
from validation.unit_validation import (
    UnitValidator,
    DimensionalMismatchError,
    InvalidMeasurementError
)
from validation.data_quality import DataQualityEngine
from services.ingestion_service import IngestionService
from services.dataset_registry import DatasetRegistry
from services.multi_region_service import MultiRegionService
from services.data_quality_reporter import DataQualityReporter


# ----------------------------------------------------------------------
# 1. Unit & Dimensional Validation Tests
# ----------------------------------------------------------------------

def test_energy_to_average_power():
    # 0.5 kWh over 1 hour is 0.5 kW
    power = UnitValidator.energy_to_average_power(0.5, interval_hours=1.0)
    assert power == 0.5

    # 0.25 kWh over 15 minutes (0.25 hours) is 1.0 kW
    power_15m = UnitValidator.energy_to_average_power(0.25, interval_hours=0.25)
    assert power_15m == 1.0

    # Negative energy raises InvalidMeasurementError
    with pytest.raises(InvalidMeasurementError):
        UnitValidator.energy_to_average_power(-0.1, 1.0)

    # Zero or negative interval duration raises DimensionalMismatchError
    with pytest.raises(DimensionalMismatchError):
        UnitValidator.energy_to_average_power(1.0, interval_hours=0.0)


def test_power_to_energy():
    # 2.0 kW for 3 hours is 6.0 kWh
    energy = UnitValidator.power_to_energy(2.0, duration_hours=3.0)
    assert energy == 6.0


def test_mw_kw_conversions():
    assert UnitValidator.kw_to_mw(2500.0) == 2.5
    assert UnitValidator.mw_to_kw(4.2) == 4200.0


def test_sample_to_feeder_demand():
    # 0.4 kWh mean household, 10,000 customers, 1.0 hr interval, 500 MW baseload
    # Feeder energy = 0.4 * 10,000 / 1000 = 4.0 MWh
    # Feeder power = 4.0 / 1.0 + 500 = 504.0 MW
    energy_mwh, power_mw = UnitValidator.sample_to_feeder_demand(
        mean_household_kwh=0.4,
        feeder_customer_count=10000.0,
        interval_hours=1.0,
        baseload_mw=500.0
    )
    assert energy_mwh == 4.0
    assert power_mw == 504.0


def test_dimensional_consistency_check():
    assert UnitValidator.validate_dimensional_consistency(10.5, "kWh", "energy")
    assert UnitValidator.validate_dimensional_consistency(5000.0, "MW", "power")

    with pytest.raises(DimensionalMismatchError):
        # Conflating MW with energy
        UnitValidator.validate_dimensional_consistency(100.0, "MW", "energy")


# ----------------------------------------------------------------------
# 2. Canonical Schema Tests
# ----------------------------------------------------------------------

def test_canonical_meter_reading_auto_power():
    reading = CanonicalMeterReading(
        meter_id="MH01",
        timestamp=datetime(2024, 1, 1, 12, 0, 0),
        energy_kwh=0.6,
        interval_minutes=30  # 0.5 hr -> 1.2 kW
    )
    assert reading.avg_power_kw == 1.2
    assert reading.origin == RecordOrigin.OBSERVED


def test_canonical_hourly_demand_model():
    record = CanonicalHourlyDemand(
        timestamp=datetime(2024, 1, 1, 12, 0, 0),
        region="Mathura",
        sample_active_meters=35,
        sample_mean_kwh=0.38,
        sample_total_kwh=13.3,
        feeder_scaling_factor=14500.0,
        demand_mw=6710.0,
        demand_kwh=0.38
    )
    assert record.demand_mw == 6710.0
    assert record.is_interpolated is False


# ----------------------------------------------------------------------
# 3. Data Quality Engine & Missingness Preservation Tests
# ----------------------------------------------------------------------

def test_quality_engine_gap_detection_and_preservation():
    engine = DataQualityEngine()

    # 6 hours series with hour 2 and 4 missing
    timestamps = [
        datetime(2024, 1, 1, 0, 0),
        datetime(2024, 1, 1, 1, 0),
        datetime(2024, 1, 1, 3, 0),
        datetime(2024, 1, 1, 5, 0),
    ]
    df = pd.DataFrame({
        "timestamp": timestamps,
        "mean_kwh": [0.4, 0.5, 0.7, 0.9]
    })

    val_df, metrics, warnings = engine.validate_dataframe(df, timestamp_col="timestamp", value_col="mean_kwh")

    assert len(val_df) == 6  # Full 0 to 5 hours index
    assert metrics.missing_records == 2
    assert metrics.interpolated_records == 2

    # Check that missingness was preserved
    interp_mask = val_df["is_interpolated"] == True
    assert interp_mask.sum() == 2
    assert val_df.loc[interp_mask, "origin"].iloc[0] == RecordOrigin.INTERPOLATED.value


def test_quality_engine_duplicate_handling():
    engine = DataQualityEngine()

    timestamps = [
        datetime(2024, 1, 1, 0, 0),
        datetime(2024, 1, 1, 0, 0),  # Duplicate
        datetime(2024, 1, 1, 1, 0),
    ]
    df = pd.DataFrame({
        "timestamp": timestamps,
        "mean_kwh": [0.4, 0.45, 0.5]
    })

    val_df, metrics, warnings = engine.validate_dataframe(df)
    assert len(val_df) == 2
    assert any("duplicate" in w.lower() for w in warnings)


def test_quality_engine_bounds_clipping():
    engine = DataQualityEngine(min_household_kwh=0.0, max_household_kwh=10.0)

    df = pd.DataFrame({
        "timestamp": [datetime(2024, 1, 1, 0, 0), datetime(2024, 1, 1, 1, 0)],
        "mean_kwh": [-0.5, 99.0]  # Out of bounds
    })

    val_df, metrics, warnings = engine.validate_dataframe(df)
    assert val_df["mean_kwh"].iloc[0] == 0.0
    assert val_df["mean_kwh"].iloc[1] == 10.0
    assert metrics.anomalous_or_out_of_bounds == 2


# ----------------------------------------------------------------------
# 4. Ingestion Service & Snapshotting Tests
# ----------------------------------------------------------------------

def test_ingestion_service_snapshot_and_csv():
    with tempfile.TemporaryDirectory() as tmp_dir:
        ingestion = IngestionService(snapshot_dir=tmp_dir)

        # Create temporary sample CSV
        csv_path = os.path.join(tmp_dir, "sample.csv")
        sample_df = pd.DataFrame({
            "timestamp": pd.date_range("2024-01-01", periods=24, freq="1h"),
            "mean_kwh": np.random.uniform(0.3, 0.8, 24)
        })
        sample_df.to_csv(csv_path, index=False)

        val_df, provenance, report = ingestion.ingest_csv(
            filepath=csv_path,
            region="Mathura",
            feeder_customer_count=10000.0,
            baseload_mw=500.0
        )

        assert len(val_df) == 24
        assert "demand_mw" in val_df.columns
        assert provenance.sha256_hash is not None
        assert os.path.exists(report["snapshot_path"])
        assert report["status"] == "success"


def test_ingestion_retry_mechanism():
    ingestion = IngestionService()
    attempts = [0]

    def flaky_task():
        attempts[0] += 1
        if attempts[0] < 3:
            raise ConnectionError("Temporary timeout")
        return "SUCCESS"

    result = ingestion.ingest_with_retry(flaky_task, max_retries=3, backoff_seconds=0.05)
    assert result == "SUCCESS"
    assert attempts[0] == 3


def test_ingest_json_records():
    ingestion = IngestionService()
    records = [
        {"meter_id": "MH01", "timestamp": "2024-01-01T00:00:00", "energy_kwh": 0.4},
        {"meter_id": "MH02", "timestamp": "2024-01-01T00:00:00", "energy_kwh": 0.5},
    ]
    parsed, report = ingestion.ingest_json_records(records)
    assert len(parsed) == 2
    assert report["successfully_parsed"] == 2
    assert report["status"] == "success"


# ----------------------------------------------------------------------
# 5. Dataset Registry & Provenance Tests
# ----------------------------------------------------------------------

def test_dataset_registry_lifecycle():
    with tempfile.TemporaryDirectory() as tmp_dir:
        reg_file = os.path.join(tmp_dir, "registry.json")
        registry = DatasetRegistry(registry_file=reg_file)

        prov = DatasetProvenanceRecord(
            dataset_version="v1.0-test",
            source_name="Test Feeder",
            source_file_or_uri="test.csv",
            sha256_hash="abc123hash",
            ingested_at=datetime.now(timezone.utc),
            transformations_applied=["unit_scaling"],
            total_rows=100,
            date_range_start="2024-01-01",
            date_range_end="2024-01-05"
        )

        ver = registry.register_dataset(prov, file_path="data/test.csv")
        assert ver == "v1.0-test"

        entry = registry.get_dataset("v1.0-test")
        assert entry["sha256_hash"] == "abc123hash"
        assert registry.verify_dataset_integrity("v1.0-test", "abc123hash") is True


# ----------------------------------------------------------------------
# 6. Multi-Region Service Tests
# ----------------------------------------------------------------------

def test_multi_region_service():
    regions = MultiRegionService.get_supported_regions()
    assert "Mathura" in regions
    assert "Delhi" in regions
    assert "Mumbai" in regions
    assert "Bengaluru" in regions

    df_synth = MultiRegionService.generate_regional_synthetic_series("Delhi", periods=48)
    assert len(df_synth) == 48
    assert "temperature_c" in df_synth.columns
    assert "is_holiday" in df_synth.columns
    assert "is_peak_window" in df_synth.columns
    assert df_synth["region"].iloc[0] == "Delhi"


# ----------------------------------------------------------------------
# 7. Data Quality Reporter Tests
# ----------------------------------------------------------------------

def test_data_quality_reporter():
    with tempfile.TemporaryDirectory() as tmp_dir:
        json_path = os.path.join(tmp_dir, "report.json")
        md_path = os.path.join(tmp_dir, "report.md")

        metrics = DataQualityMetrics(
            completeness_score=98.5,
            validity_score=100.0,
            freshness_score=90.0,
            provenance_score=95.0,
            overall_quality_score=96.5,
            total_records=100,
            missing_records=2,
            interpolated_records=2,
            anomalous_or_out_of_bounds=0,
            is_inference_ready=True
        )

        prov = DatasetProvenanceRecord(
            dataset_version="v1.0-report-test",
            source_name="Test Source",
            source_file_or_uri="test.csv",
            sha256_hash="hash999",
            ingested_at=datetime.now(timezone.utc),
            transformations_applied=["scaling"],
            total_rows=100,
            date_range_start="2024-01-01",
            date_range_end="2024-01-05"
        )

        report = DataQualityReporter.generate_report(
            metrics=metrics,
            provenance=prov,
            output_json_path=json_path,
            output_md_path=md_path
        )

        assert os.path.exists(json_path)
        assert os.path.exists(md_path)
        assert report["quality_scores"]["overall_quality_index"] == 96.5
        assert report["inference_ready"] is True
