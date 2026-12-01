"""
BigBachat Energy Intelligence Platform — Forecasting Model Drift & Performance Monitor
Phase 20: Residual Tracking, Feature Drift (PSI), Sustained Degradation & Retraining Triggers
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
import numpy as np
import pandas as pd

logger = logging.getLogger("DriftMonitor")

def calculate_psi(expected: np.ndarray, actual: np.ndarray, num_buckets: int = 10) -> float:
    """
    Calculate Population Stability Index (PSI) between baseline and recent distributions.
    PSI < 0.10: No significant change / stable
    0.10 <= PSI < 0.25: Moderate change / warning
    PSI >= 0.25: Significant drift / action needed
    """
    expected = np.asarray(expected, dtype=float)
    actual = np.asarray(actual, dtype=float)

    # Remove NaNs
    expected = expected[~np.isnan(expected)]
    actual = actual[~np.isnan(actual)]

    if len(expected) == 0 or len(actual) == 0:
        return 0.0

    # Determine quantile bins based on reference (expected) distribution
    percentiles = np.linspace(0, 100, num_buckets + 1)
    bins = np.percentile(expected, percentiles)
    bins[0] = -np.inf
    bins[-1] = np.inf

    # Bucket counts
    exp_counts, _ = np.histogram(expected, bins=bins)
    act_counts, _ = np.histogram(actual, bins=bins)

    # Fractions with Laplace smoothing
    eps = 1e-4
    exp_pct = (exp_counts + eps) / (len(expected) + eps * num_buckets)
    act_pct = (act_counts + eps) / (len(actual) + eps * num_buckets)

    psi_val = np.sum((act_pct - exp_pct) * np.log(act_pct / exp_pct))
    return float(max(0.0, psi_val))

class ForecastingDriftMonitor:
    """
    Monitors model drift, residual distributions, and feature stability.
    """

    def __init__(
        self,
        psi_threshold: float = 0.25,
        mae_threshold: float = 450.0,
        history_path: Optional[str] = None,
    ):
        self.psi_threshold = float(os.getenv("FORECAST_DRIFT_THRESHOLD_PSI", str(psi_threshold)))
        self.mae_threshold = float(os.getenv("FORECAST_RESIDUAL_ALERT_MAE", str(mae_threshold)))
        self.history_path = history_path or self._resolve_path("data/forecasting/drift_history.json")

    def _resolve_path(self, rel_path: str) -> str:
        candidates = [
            os.path.abspath(rel_path),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../", rel_path)),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../", rel_path)),
        ]
        for c in candidates:
            if os.path.exists(os.path.dirname(c)):
                return c
        return rel_path

    def evaluate_drift(
        self,
        ref_df: pd.DataFrame,
        cur_df: pd.DataFrame,
        features: Optional[List[str]] = None,
        y_true: Optional[np.ndarray] = None,
        y_pred: Optional[np.ndarray] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate feature drift, residual distribution drift, and retraining signals.
        """
        if features is None:
            features = [
                "demand_t-1", "demand_t-24", "demand_t-168",
                "rolling_mean_24h", "rolling_std_24h"
            ]

        # 1. Feature Drift via PSI
        feature_psi_results = {}
        high_drift_features = []
        for feat in features:
            if feat in ref_df.columns and feat in cur_df.columns:
                psi_score = calculate_psi(ref_df[feat].values, cur_df[feat].values)
                status = "NORMAL" if psi_score < 0.10 else "WARNING" if psi_score < self.psi_threshold else "DRIFT_DETECTED"
                feature_psi_results[feat] = {
                    "psi": round(psi_score, 4),
                    "status": status,
                }
                if status == "DRIFT_DETECTED":
                    high_drift_features.append(feat)

        # 2. Residual Distribution Tracking
        residual_metrics = {}
        mae_current = 0.0
        if y_true is not None and y_pred is not None and len(y_true) > 0:
            errors = y_pred - y_true
            abs_errors = np.abs(errors)
            mae_current = float(np.mean(abs_errors))
            residual_metrics = {
                "rolling_mae": round(mae_current, 2),
                "rolling_rmse": round(float(np.sqrt(np.mean(errors ** 2))), 2),
                "rolling_mbe": round(float(np.mean(errors)), 2),
                "max_residual": round(float(np.max(abs_errors)), 2),
                "p95_residual": round(float(np.percentile(abs_errors, 95)), 2),
            }

        # 3. Overall System Degradation Assessment
        has_severe_feature_drift = len(high_drift_features) >= 2
        has_residual_degradation = mae_current > self.mae_threshold

        if has_severe_feature_drift and has_residual_degradation:
            system_status = "DEGRADED"
            recommend_retrain = True
            action_reason = f"Severe feature drift in {high_drift_features} and MAE ({mae_current:.1f} MW) exceeds threshold ({self.mae_threshold:.1f} MW)."
        elif has_severe_feature_drift or has_residual_degradation:
            system_status = "WARNING"
            recommend_retrain = False
            action_reason = "Moderate performance shift observed. Monitor subsequent 24-hour cycle before retraining."
        else:
            system_status = "NORMAL"
            recommend_retrain = False
            action_reason = "Forecasting model residuals and feature distributions are operating within nominal thresholds."

        drift_report = {
            "timestamp": datetime.now().isoformat(),
            "system_status": system_status,
            "trigger_retraining": recommend_retrain,
            "action_reason": action_reason,
            "thresholds": {
                "psi_threshold": self.psi_threshold,
                "mae_threshold_mw": self.mae_threshold,
            },
            "feature_drift": feature_psi_results,
            "residual_metrics": residual_metrics,
            "drifted_features_count": len(high_drift_features),
        }

        # Append to drift history
        self._record_history(drift_report)
        return drift_report

    def _record_history(self, report: Dict[str, Any]) -> None:
        """Append drift run to persisted history."""
        try:
            history = []
            if os.path.exists(self.history_path):
                with open(self.history_path, "r", encoding="utf-8") as f:
                    history = json.load(f)
            history.append(report)
            # Keep last 50 evaluation logs
            history = history[-50:]
            os.makedirs(os.path.dirname(self.history_path), exist_ok=True)
            with open(self.history_path, "w", encoding="utf-8") as f:
                json.dump(history, f, indent=2)
        except Exception as e:
            logger.warning(f"Could not write drift history: {e}")

    def get_drift_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Retrieve recent drift logs."""
        try:
            if os.path.exists(self.history_path):
                with open(self.history_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data[-limit:]
        except Exception as e:
            logger.warning(f"Error reading drift history: {e}")
        return []
