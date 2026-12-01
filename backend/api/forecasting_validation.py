"""
BigBachat Energy Intelligence Platform — Forecasting Validation & Intelligence API Router
Phase 20: Benchmarking, Horizon Evaluation, Calibration, Drift Monitoring & Model Registry Endpoints
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
import pandas as pd
import numpy as np

from services.forecasting_validation.benchmark_engine import ForecastingBenchmarkEngine
from services.forecasting_validation.horizon_evaluator import HorizonEvaluator
from services.forecasting_validation.calibration import ForecastIntervalCalibrator
from services.forecasting_validation.drift_monitor import ForecastingDriftMonitor
from services.forecasting_validation.model_registry import ForecastingModelRegistry

router = APIRouter(prefix="/api/forecasting", tags=["Forecasting Validation & Intelligence"])

# In-memory singletons for cached assessment
_BENCHMARK_ENGINE = ForecastingBenchmarkEngine()
_HORIZON_EVALUATOR = HorizonEvaluator()
_CALIBRATOR = ForecastIntervalCalibrator(nominal_coverage=0.90)
_DRIFT_MONITOR = ForecastingDriftMonitor()
_REGISTRY = ForecastingModelRegistry()

# Cached benchmark output to prevent unnecessary retraining on every request
_BENCHMARK_CACHE: Optional[Dict[str, Any]] = None

class RollbackRequest(BaseModel):
    reason: Optional[str] = Field(default="Forecasting residual degradation detected", description="Reason for rollback")
    target_version: Optional[str] = Field(default=None, description="Specific target version to restore")

class PromoteRequest(BaseModel):
    version: str = Field(..., description="Model version string to promote to active production")

@router.get("/benchmark")
def get_forecasting_benchmark(refresh: bool = False, quick_mode: bool = False):
    """
    Retrieve comprehensive model benchmarking results comparing:
    - Lag-24 Naive Persistence
    - Seasonal Naive (Diurnal & Weekly Profile)
    - Ridge Regularized Linear
    - LightGBM Quantile Forecaster
    - XGBoost Quantile Forecaster
    - SARIMAX Statistical State-Space
    """
    global _BENCHMARK_CACHE
    if _BENCHMARK_CACHE is None or refresh:
        _BENCHMARK_CACHE = _BENCHMARK_ENGINE.run_benchmark(quick_mode=quick_mode)
    return _BENCHMARK_CACHE

@router.get("/horizons")
def get_horizon_and_regime_evaluation():
    """
    Retrieve horizon-specific evaluation (24h, 48h, 7d),
    demand regime segmentation (low, medium, high terciles),
    peak-demand interval analysis (18:00 - 22:00 IST),
    and multi-region generalisation (Mathura, Delhi, Mumbai, Bengaluru).
    """
    try:
        # Load processed test evaluation
        df, feats = _BENCHMARK_ENGINE.prepare_data()
        train_df, val_df, test_df = _BENCHMARK_ENGINE.split_chronological(df)

        y_true = test_df[_BENCHMARK_ENGINE.target_col].values
        # Use persistence baseline for standardized evaluation
        y_pred = test_df["demand_t-24"].values
        ts = test_df["timestamp"]

        horizon_eval = _HORIZON_EVALUATOR.evaluate_horizons_and_regimes(y_true, y_pred, ts)
        regional_eval = _HORIZON_EVALUATOR.evaluate_regional_generalisation()

        return {
            "status": "SUCCESS",
            "eval_timestamp": pd.Timestamp.now().isoformat(),
            "horizons": horizon_eval["horizons"],
            "demand_regimes": horizon_eval["demand_regimes"],
            "peak_demand_analysis": horizon_eval["peak_demand_analysis"],
            "regional_generalisation": regional_eval,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Horizon evaluation failed: {str(e)}")

@router.get("/calibration")
def get_prediction_interval_calibration(nominal_coverage: float = Query(0.90, ge=0.50, le=0.99)):
    """
    Retrieve Prediction Interval Coverage Probability (PICP), Mean Prediction Interval Width (MPIW),
    Winkler Interval Score, and Conformal Uncertainty Recalibration status.
    """
    try:
        calibrator = ForecastIntervalCalibrator(nominal_coverage=nominal_coverage)
        df, feats = _BENCHMARK_ENGINE.prepare_data()
        train_df, val_df, test_df = _BENCHMARK_ENGINE.split_chronological(df)

        y_test = test_df[_BENCHMARK_ENGINE.target_col].values
        test_persistence = test_df["demand_t-24"].values

        # Nominal ±10% bands for baseline interval evaluation
        lower_nominal = test_persistence * 0.90
        upper_nominal = test_persistence * 1.10

        metrics = calibrator.evaluate_intervals(y_test, lower_nominal, upper_nominal)
        conformal_fit = calibrator.fit_conformal(y_test, lower_nominal, upper_nominal)
        horizon_intervals = calibrator.evaluate_horizons(y_test, lower_nominal, upper_nominal)

        return {
            "status": "SUCCESS",
            "nominal_coverage": nominal_coverage,
            "uncalibrated_test_metrics": metrics,
            "conformal_calibration": conformal_fit,
            "horizon_intervals": horizon_intervals,
            "guidelines": "Calibrated intervals guarantee empirical PICP matches nominal confidence target.",
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Calibration evaluation failed: {str(e)}")

@router.get("/drift")
def get_model_drift_status():
    """
    Retrieve model drift status, Population Stability Index (PSI) per feature,
    residual tracking metrics, and automated retraining triggers.
    """
    try:
        df, feats = _BENCHMARK_ENGINE.prepare_data()
        train_df, val_df, test_df = _BENCHMARK_ENGINE.split_chronological(df)

        y_true = test_df[_BENCHMARK_ENGINE.target_col].values
        y_pred = test_df["demand_t-24"].values

        # Reference window: training data; Current window: test data
        report = _DRIFT_MONITOR.evaluate_drift(
            ref_df=train_df,
            cur_df=test_df,
            features=["demand_t-1", "demand_t-24", "demand_t-168", "rolling_mean_24h", "rolling_std_24h"],
            y_true=y_true,
            y_pred=y_pred,
        )
        return report
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Drift assessment failed: {str(e)}")

@router.get("/registry")
def get_model_registry():
    """
    Retrieve full forecasting model registry including all model versions,
    active production model, metrics, and rollback audit logs.
    """
    return _REGISTRY.load_registry()

@router.post("/registry/rollback")
def rollback_production_model(payload: RollbackRequest):
    """
    Safely rollback active production model to previous validated version.
    """
    try:
        result = _REGISTRY.rollback(reason=payload.reason or "Manual rollback requested", target_version=payload.target_version)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Rollback failed: {str(e)}")

@router.post("/registry/promote")
def promote_model_to_production(payload: PromoteRequest):
    """
    Promote a validated model version to active production status.
    """
    try:
        result = _REGISTRY.promote_to_production(version=payload.version)
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Promotion failed: {str(e)}")
