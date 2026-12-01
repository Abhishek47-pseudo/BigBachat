"""
BigBachat Energy Intelligence Platform — Prediction Interval Calibration Module
Phase 20: PICP, MPIW, Winkler Interval Score & Conformal Uncertainty Recalibration
"""

import logging
from typing import Dict, Any, List, Optional, Tuple
import numpy as np

logger = logging.getLogger("ForecastCalibration")

class ForecastIntervalCalibrator:
    """
    Evaluates and calibrates prediction intervals for probabilistic forecasting:
    - PICP: Prediction Interval Coverage Probability (%)
    - MPIW: Mean Prediction Interval Width (MW)
    - Winkler Score: Evaluates sharpness and interval penalty together
    - Conformal Recalibration: Guaranteed empirical coverage calibration
    """

    def __init__(self, nominal_coverage: float = 0.90):
        self.nominal_coverage = nominal_coverage
        self.alpha = 1.0 - nominal_coverage
        self.conformal_margin: float = 0.0
        self.calibration_factor: float = 1.0

    @staticmethod
    def compute_picp(y_true: np.ndarray, y_lower: np.ndarray, y_upper: np.ndarray) -> float:
        """
        Prediction Interval Coverage Probability (PICP).
        Percentage of true observations falling within [y_lower, y_upper].
        """
        y_true = np.asarray(y_true, dtype=float)
        y_lower = np.asarray(y_lower, dtype=float)
        y_upper = np.asarray(y_upper, dtype=float)
        in_bounds = (y_true >= y_lower) & (y_true <= y_upper)
        return float(np.mean(in_bounds) * 100.0)

    @staticmethod
    def compute_mpiw(y_lower: np.ndarray, y_upper: np.ndarray) -> float:
        """
        Mean Prediction Interval Width (MPIW).
        Average span of prediction intervals in measurement units (MW).
        """
        y_lower = np.asarray(y_lower, dtype=float)
        y_upper = np.asarray(y_upper, dtype=float)
        return float(np.mean(y_upper - y_lower))

    @staticmethod
    def compute_winkler_score(
        y_true: np.ndarray, y_lower: np.ndarray, y_upper: np.ndarray, alpha: float = 0.10
    ) -> float:
        """
        Winkler Interval Score (Interval Score):
        Rewards sharpness (narrow intervals) while penalizing intervals where y_true falls outside.
        IS_alpha = (u - l) + (2/alpha)*(l - y)*I(y < l) + (2/alpha)*(y - u)*I(y > u)
        Lower is better.
        """
        y_true = np.asarray(y_true, dtype=float)
        y_lower = np.asarray(y_lower, dtype=float)
        y_upper = np.asarray(y_upper, dtype=float)

        width = y_upper - y_lower
        penalty_low = np.maximum(0.0, y_lower - y_true) * (2.0 / alpha)
        penalty_high = np.maximum(0.0, y_true - y_upper) * (2.0 / alpha)
        scores = width + penalty_low + penalty_high
        return float(np.mean(scores))

    def evaluate_intervals(
        self, y_true: np.ndarray, y_lower: np.ndarray, y_upper: np.ndarray
    ) -> Dict[str, Any]:
        """
        Comprehensive assessment of interval coverage and quality.
        """
        picp = self.compute_picp(y_true, y_lower, y_upper)
        mpiw = self.compute_mpiw(y_lower, y_upper)
        winkler = self.compute_winkler_score(y_true, y_lower, y_upper, alpha=self.alpha)
        nominal_pct = self.nominal_coverage * 100.0
        gap = picp - nominal_pct

        return {
            "nominal_coverage_pct": nominal_pct,
            "picp_empirical_pct": round(picp, 2),
            "mpiw_mw": round(mpiw, 2),
            "winkler_score": round(winkler, 2),
            "coverage_gap_pct": round(gap, 2),
            "status": "WELL_CALIBRATED" if abs(gap) <= 4.0 or gap >= 0 else "UNDER_COVERED" if gap < -4.0 else "OVER_CONSERVATIVE",
            "sample_count": len(y_true),
        }

    def fit_conformal(
        self, y_val: np.ndarray, y_val_lower: np.ndarray, y_val_upper: np.ndarray
    ) -> Dict[str, Any]:
        """
        Calibrate prediction intervals using Split Conformal Prediction.
        Finds the smallest margin q such that [y_lower - q, y_upper + q] guarantees nominal coverage.
        """
        y_val = np.asarray(y_val, dtype=float)
        y_val_lower = np.asarray(y_val_lower, dtype=float)
        y_val_upper = np.asarray(y_val_upper, dtype=float)
        n = len(y_val)

        # Nonconformity scores: distance beyond interval boundaries
        nonconformity = np.maximum(y_val_lower - y_val, y_val - y_val_upper)
        
        # Conformal quantile: ceiling((n + 1) * (1 - alpha)) / n
        level = min(1.0, (np.ceil((n + 1) * (1.0 - self.alpha))) / n)
        self.conformal_margin = float(np.quantile(nonconformity, level, method="higher"))

        # Evaluate calibrated performance on validation set
        cal_lower = np.maximum(0.0, y_val_lower - self.conformal_margin)
        cal_upper = y_val_upper + self.conformal_margin
        cal_metrics = self.evaluate_intervals(y_val, cal_lower, cal_upper)

        return {
            "method": "conformal_quantile_adjustment",
            "conformal_margin_mw": round(self.conformal_margin, 2),
            "calibrated_validation_metrics": cal_metrics,
            "is_calibrated": cal_metrics["picp_empirical_pct"] >= (self.nominal_coverage * 100.0 - 1.0),
        }

    def apply_calibration(
        self, y_lower: np.ndarray, y_upper: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Apply fitted conformal margin to adjust intervals."""
        y_lower = np.asarray(y_lower, dtype=float)
        y_upper = np.asarray(y_upper, dtype=float)
        adj_lower = np.maximum(0.0, y_lower - self.conformal_margin)
        adj_upper = y_upper + self.conformal_margin
        return adj_lower, adj_upper

    def evaluate_horizons(
        self,
        y_true: np.ndarray,
        y_lower: np.ndarray,
        y_upper: np.ndarray,
        horizons: Optional[Dict[str, int]] = None,
    ) -> Dict[str, Any]:
        """
        Evaluate prediction interval calibration across independent forecast horizons.
        """
        if horizons is None:
            horizons = {"24h": 24, "48h": 48, "7d": 168}

        results = {}
        n = len(y_true)
        for h_label, h_len in horizons.items():
            steps = min(h_len, n)
            if steps > 0:
                h_true = y_true[:steps]
                h_low = y_lower[:steps]
                h_up = y_upper[:steps]
                results[h_label] = self.evaluate_intervals(h_true, h_low, h_up)
                results[h_label]["steps"] = steps

        return results
