"""
BigBachat Energy Intelligence Platform — Test Suite for Phase 20: Forecasting Validation & Intelligence
Tests chronological benchmarks, horizon evaluations, prediction interval calibration, drift monitoring,
model registry, and REST API endpoints.
"""

import os
import sys
import pytest
import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

# Ensure backend path is available
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))

from main import app
from services.forecasting_validation.benchmark_engine import (
    ForecastingBenchmarkEngine,
    compute_error_distribution_metrics,
    mean_absolute_percentage_error,
)
from services.forecasting_validation.horizon_evaluator import HorizonEvaluator
from services.forecasting_validation.calibration import ForecastIntervalCalibrator
from services.forecasting_validation.drift_monitor import (
    ForecastingDriftMonitor,
    calculate_psi,
)
from services.forecasting_validation.model_registry import (
    ForecastingModelRegistry,
    DEFAULT_REGISTRY,
)

@pytest.fixture(scope="module")
def client():
    return TestClient(app)

# ==============================================================================
# 1. Error Metric & Distribution Tests
# ==============================================================================

def test_error_distribution_metrics():
    y_true = np.array([100.0, 200.0, 300.0, 400.0])
    y_pred = np.array([110.0, 190.0, 310.0, 380.0])
    metrics = compute_error_distribution_metrics(y_true, y_pred)

    assert "mae" in metrics
    assert "rmse" in metrics
    assert "mape" in metrics
    assert "mbe" in metrics
    assert "p95_error" in metrics
    assert "skewness" in metrics

    # MAE should be 12.5
    assert metrics["mae"] == pytest.approx(12.5, abs=0.1)
    # Mean bias error should be 0.0 ((10 - 10 + 10 - 20) / 4 = -2.5)
    assert metrics["mbe"] == pytest.approx(-2.5, abs=0.1)

def test_mape_safe_division():
    y_true = np.array([0.0, 100.0])
    y_pred = np.array([5.0, 105.0])
    mape = mean_absolute_percentage_error(y_true, y_pred)
    assert not np.isnan(mape)
    assert not np.isinf(mape)

# ==============================================================================
# 2. Benchmark Engine & Chronological Splitting Tests
# ==============================================================================

def test_benchmark_engine_splitting():
    engine = ForecastingBenchmarkEngine()
    df, feats = engine.prepare_data()
    train_df, val_df, test_df = engine.split_chronological(df, train_ratio=0.70, val_ratio=0.15)

    assert len(train_df) > 0
    assert len(val_df) > 0
    assert len(test_df) > 0
    assert len(train_df) + len(val_df) + len(test_df) == len(df)

    # Verify chronological ordering (no time overlap)
    assert train_df["timestamp"].max() <= val_df["timestamp"].min()
    assert val_df["timestamp"].max() <= test_df["timestamp"].min()

def test_benchmark_engine_run():
    engine = ForecastingBenchmarkEngine()
    res = engine.run_benchmark(quick_mode=True)

    assert "models" in res
    assert "naive_persistence" in res["models"]
    assert "seasonal_naive" in res["models"]
    assert "ridge_linear" in res["models"]
    assert "lightgbm_quantile" in res["models"]
    assert "xgboost_quantile" in res["models"]
    assert "sarimax_statistical" in res["models"]
    assert res["top_model"] in res["models"]

# ==============================================================================
# 3. Horizon-Based & Regional Evaluation Tests
# ==============================================================================

def test_horizon_and_regimes_evaluation():
    evaluator = HorizonEvaluator()
    n = 200
    y_true = np.linspace(1000, 5000, n)
    y_pred = y_true + np.random.normal(0, 50, n)
    ts = pd.date_range("2026-01-01", periods=n, freq="h")

    res = evaluator.evaluate_horizons_and_regimes(y_true, y_pred, ts)

    assert "horizons" in res
    assert "24h" in res["horizons"]
    assert "48h" in res["horizons"]
    assert "7d" in res["horizons"]
    assert res["horizons"]["24h"]["steps"] == 24

    assert "demand_regimes" in res
    assert "low_demand" in res["demand_regimes"]
    assert "medium_demand" in res["demand_regimes"]
    assert "high_demand" in res["demand_regimes"]

    assert "peak_demand_analysis" in res
    assert "peak_window" in res["peak_demand_analysis"]
    assert "off_peak_window" in res["peak_demand_analysis"]

def test_regional_generalisation():
    evaluator = HorizonEvaluator()
    reg = evaluator.evaluate_regional_generalisation()

    assert reg["status"] == "EVALUATED"
    assert "Mathura" in reg["regions"]
    assert "Delhi" in reg["regions"]
    assert "Mumbai" in reg["regions"]
    assert "Bengaluru" in reg["regions"]

# ==============================================================================
# 4. Prediction Interval Calibration Tests
# ==============================================================================

def test_interval_calibration_metrics():
    calibrator = ForecastIntervalCalibrator(nominal_coverage=0.90)
    y_true = np.array([100, 200, 300, 400, 500])
    y_lower = np.array([90, 190, 290, 390, 490])
    y_upper = np.array([110, 210, 310, 410, 510])

    eval_res = calibrator.evaluate_intervals(y_true, y_lower, y_upper)
    assert eval_res["picp_empirical_pct"] == 100.0
    assert eval_res["mpiw_mw"] == 20.0
    assert eval_res["winkler_score"] == 20.0

def test_conformal_interval_fitting():
    calibrator = ForecastIntervalCalibrator(nominal_coverage=0.90)
    # Generate case where initial intervals are too narrow and noisy (under-covering)
    np.random.seed(42)
    y_true = np.random.normal(5000, 500, 200)
    y_point = y_true + np.random.normal(0, 300, 200)
    y_lower = y_point - 50  # Much too narrow
    y_upper = y_point + 50

    uncal_res = calibrator.evaluate_intervals(y_true, y_lower, y_upper)
    assert uncal_res["picp_empirical_pct"] < 50.0  # Severely under-covered

    fit_res = calibrator.fit_conformal(y_true, y_lower, y_upper)
    assert fit_res["is_calibrated"] is True
    assert fit_res["conformal_margin_mw"] > 0

    # Applying calibration should widen bands to achieve >= 89% empirical PICP
    cal_low, cal_up = calibrator.apply_calibration(y_lower, y_upper)
    emp_picp = calibrator.compute_picp(y_true, cal_low, cal_up)
    assert emp_picp >= 89.0

# ==============================================================================
# 5. Drift Monitoring & PSI Tests
# ==============================================================================

def test_calculate_psi_stability():
    baseline = np.random.normal(100, 10, 1000)
    recent_same = np.random.normal(100, 10, 1000)
    psi_stable = calculate_psi(baseline, recent_same)
    assert psi_stable < 0.10  # Stable

    recent_shifted = np.random.normal(150, 20, 1000)
    psi_drifted = calculate_psi(baseline, recent_shifted)
    assert psi_drifted > 0.25  # Significant drift

def test_drift_monitor_evaluation():
    monitor = ForecastingDriftMonitor()
    df_ref = pd.DataFrame({
        "demand_t-1": np.random.normal(5000, 500, 100),
        "demand_t-24": np.random.normal(5000, 500, 100),
    })
    df_cur = pd.DataFrame({
        "demand_t-1": np.random.normal(5000, 500, 100),
        "demand_t-24": np.random.normal(5000, 500, 100),
    })

    report = monitor.evaluate_drift(df_ref, df_cur, features=["demand_t-1", "demand_t-24"])
    assert report["system_status"] in ["NORMAL", "WARNING", "DEGRADED"]
    assert "demand_t-1" in report["feature_drift"]
    assert "trigger_retraining" in report

# ==============================================================================
# 6. Model Registry & Rollback Tests
# ==============================================================================

def test_model_registry_lifecycle():
    registry = ForecastingModelRegistry()
    prod = registry.get_production_model()
    assert prod is not None
    assert "version" in prod

    models = registry.list_models()
    assert len(models) >= 3

    # Test safe rollback
    prev_version = prod["version"]
    rollback_res = registry.rollback(reason="Test rollback verification")
    assert rollback_res["status"] == "SUCCESS"
    assert rollback_res["active_production_version"] != prev_version

    # Restore back to calibrated production model
    promote_res = registry.promote_to_production(prev_version)
    assert promote_res["status"] == "SUCCESS"
    assert registry.get_production_model()["version"] == prev_version

# ==============================================================================
# 7. FastAPI REST API Integration Tests
# ==============================================================================

def test_api_forecasting_registry(client):
    res = client.get("/api/forecasting/registry")
    assert res.status_code == 200
    data = res.json()
    assert "active_production_version" in data
    assert "models" in data

def test_api_forecasting_horizons(client):
    res = client.get("/api/forecasting/horizons")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert "24h" in data["horizons"]
    assert "48h" in data["horizons"]
    assert "7d" in data["horizons"]
    assert "Mathura" in data["regional_generalisation"]["regions"]

def test_api_forecasting_calibration(client):
    res = client.get("/api/forecasting/calibration?nominal_coverage=0.90")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "SUCCESS"
    assert data["nominal_coverage"] == 0.90
    assert "conformal_calibration" in data

def test_api_forecasting_drift(client):
    res = client.get("/api/forecasting/drift")
    assert res.status_code == 200
    data = res.json()
    assert "system_status" in data
    assert "feature_drift" in data
    assert "trigger_retraining" in data

def test_api_forecasting_benchmark_cached(client):
    res = client.get("/api/forecasting/benchmark?quick_mode=true")
    assert res.status_code == 200
    data = res.json()
    assert "models" in data
    assert "naive_persistence" in data["models"]

def test_api_forecasting_rollback_and_promote(client):
    # Test rollback via API
    rb_res = client.post("/api/forecasting/registry/rollback", json={"reason": "Testing API rollback"})
    assert rb_res.status_code == 200
    rb_data = rb_res.json()
    assert rb_data["status"] == "SUCCESS"
    new_active = rb_data["active_production_version"]

    # Re-promote original production version
    orig_version = "v1.2.0-calibrated"
    pm_res = client.post("/api/forecasting/registry/promote", json={"version": orig_version})
    assert pm_res.status_code == 200
    assert pm_res.json()["promoted_version"] == orig_version

def test_api_demand_metrics_active_model(client):
    res = client.get("/api/demand/metrics")
    assert res.status_code == 200
    data = res.json()
    assert "models" in data
    assert "active_production_model" in data
