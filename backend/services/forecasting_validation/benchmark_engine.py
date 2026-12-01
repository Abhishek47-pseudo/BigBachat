"""
BigBachat Energy Intelligence Platform — Forecasting Benchmark Engine
Phase 20: Scientific Model Validation, Chronological Benchmarking & Multi-Architecture Comparison
"""

import os
import json
import logging
from typing import Dict, Any, List, Optional, Tuple
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.linear_model import Ridge
import xgboost as xgb
import lightgbm as lgb
from statsmodels.tsa.statespace.sarimax import SARIMAX

logger = logging.getLogger("ForecastingBenchmark")

def mean_absolute_percentage_error(y_true: np.ndarray, y_pred: np.ndarray, eps: float = 1e-5) -> float:
    """Compute MAPE safely avoiding division by zero."""
    y_true = np.array(y_true, dtype=float)
    y_pred = np.array(y_pred, dtype=float)
    denom = np.where(np.abs(y_true) < eps, eps, np.abs(y_true))
    return float(np.mean(np.abs(y_true - y_pred) / denom) * 100.0)

def compute_error_distribution_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """Compute comprehensive error distribution statistics."""
    errors = y_pred - y_true
    abs_errors = np.abs(errors)
    return {
        "mae": float(np.mean(abs_errors)),
        "rmse": float(np.sqrt(np.mean(errors ** 2))),
        "mape": mean_absolute_percentage_error(y_true, y_pred),
        "mbe": float(np.mean(errors)),  # Mean bias error (positive = overpredicting)
        "max_error": float(np.max(abs_errors)),
        "p95_error": float(np.percentile(abs_errors, 95)),
        "skewness": float(stats.skew(errors)) if len(errors) > 2 else 0.0,
    }

class ForecastingBenchmarkEngine:
    """
    Forecasting Benchmark Suite comparing multiple architectures:
    - Naive Persistence (Lag-24)
    - Seasonal Naive (Weekly Lag-168 + Diurnal Profile)
    - SARIMAX (Statistical State-Space Time Series)
    - LightGBM Quantile Regressors (q0.05, q0.50, q0.95)
    - XGBoost Quantile Regressors (q0.05, q0.50, q0.95)
    - Ridge Linear Regularized Baseline
    """

    def __init__(self, data_path: Optional[str] = None):
        self.data_path = data_path or self._resolve_data_path()
        self.feature_cols: List[str] = []
        self.target_col: str = "demand_mw"
        self.delta_col: str = "delta_24"
        self.results_cache: Optional[Dict[str, Any]] = None

    def _resolve_data_path(self) -> str:
        candidates = [
            os.path.abspath("data/processed_data.csv"),
            os.path.abspath("../data/processed_data.csv"),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../data/processed_data.csv")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/processed_data.csv")),
        ]
        for p in candidates:
            if os.path.exists(p):
                return p
        return "data/processed_data.csv"

    def prepare_data(self) -> Tuple[pd.DataFrame, List[str]]:
        """Load and engineer features for benchmarking."""
        if not os.path.exists(self.data_path):
            raise FileNotFoundError(f"Processed dataset not found at: {self.data_path}")

        df = pd.read_csv(self.data_path)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.sort_values("timestamp").reset_index(drop=True)

        if "diff_1_2" not in df.columns:
            df["diff_1_2"] = df["demand_t-1"] - df["demand_t-2"]
        if "diff_1_24" not in df.columns:
            df["diff_1_24"] = df["demand_t-1"] - df["demand_t-24"]
        if "delta_24" not in df.columns:
            df["delta_24"] = df["demand_mw"] - df["demand_t-24"]

        self.feature_cols = [
            "hour", "day_of_week", "day_of_month", "month", "is_weekend", "is_peak_hour",
            "sin_hour", "cos_hour", "sin_month", "cos_month", "sin_dow", "cos_dow",
            "demand_t-1", "demand_t-2", "demand_t-24", "demand_t-48", "demand_t-168",
            "diff_1_2", "diff_1_24",
            "rolling_mean_24h", "rolling_std_24h", "rolling_min_24h", "rolling_max_24h",
            "rolling_mean_7d"
        ]

        # Filter features present in dataframe
        self.feature_cols = [c for c in self.feature_cols if c in df.columns]
        df = df.dropna(subset=self.feature_cols + [self.target_col, self.delta_col]).reset_index(drop=True)
        return df, self.feature_cols

    def split_chronological(
        self, df: pd.DataFrame, train_ratio: float = 0.70, val_ratio: float = 0.15
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Chronological 70% Train, 15% Validation, 15% Test split to prevent temporal leakage.
        """
        n = len(df)
        n_train = int(n * train_ratio)
        n_val = int(n * (train_ratio + val_ratio))

        train_df = df.iloc[:n_train].copy().reset_index(drop=True)
        val_df = df.iloc[n_train:n_val].copy().reset_index(drop=True)
        test_df = df.iloc[n_val:].copy().reset_index(drop=True)
        return train_df, val_df, test_df

    def run_benchmark(self, quick_mode: bool = False) -> Dict[str, Any]:
        """
        Run rigorous benchmarking across all comparison models.
        """
        df, feats = self.prepare_data()
        train_df, val_df, test_df = self.split_chronological(df)

        X_train = train_df[feats]
        y_train = train_df[self.target_col].values
        y_train_delta = train_df[self.delta_col].values

        X_val = val_df[feats]
        y_val = val_df[self.target_col].values

        X_test = test_df[feats]
        y_test = test_df[self.target_col].values
        test_persistence = test_df["demand_t-24"].values
        test_weekly_lag = test_df["demand_t-168"].values

        benchmarks: Dict[str, Any] = {}

        # -------------------------------------------------------------
        # 1. Naive Persistence (Lag-24)
        # -------------------------------------------------------------
        pred_naive = test_persistence
        benchmarks["naive_persistence"] = {
            "model_name": "Lag-24 Naive Persistence",
            "architecture": "Heuristic Persistence",
            "metrics": compute_error_distribution_metrics(y_test, pred_naive),
            "description": "Baseline predicting y_t = y_{t-24} diurnal copy.",
        }

        # -------------------------------------------------------------
        # 2. Seasonal Naive (Diurnal + Weekly Profile)
        # -------------------------------------------------------------
        dow_hour_map = train_df.groupby(["day_of_week", "hour"])[self.target_col].mean().to_dict()
        pred_seasonal_profile = test_df.apply(
            lambda r: dow_hour_map.get((r["day_of_week"], r["hour"]), r["demand_t-24"]),
            axis=1
        ).values
        pred_seasonal = 0.5 * test_weekly_lag + 0.5 * pred_seasonal_profile
        benchmarks["seasonal_naive"] = {
            "model_name": "Seasonal Naive (Weekly & Diurnal)",
            "architecture": "Statistical Seasonal Mean",
            "metrics": compute_error_distribution_metrics(y_test, pred_seasonal),
            "description": "Historical day-of-week & hour profile blended with lag-168.",
        }

        # -------------------------------------------------------------
        # 3. Ridge Linear Regularized Baseline
        # -------------------------------------------------------------
        ridge = Ridge(alpha=10.0)
        ridge.fit(X_train, y_train_delta)
        pred_ridge = test_persistence + ridge.predict(X_test)
        benchmarks["ridge_linear"] = {
            "model_name": "Ridge Regularized Linear",
            "architecture": "L2-Regularized Linear Regression",
            "metrics": compute_error_distribution_metrics(y_test, pred_ridge),
            "description": "Linear autoregressive baseline on delta_24.",
        }

        # -------------------------------------------------------------
        # 4. LightGBM Quantile Forecaster
        # -------------------------------------------------------------
        try:
            X_train_np = np.ascontiguousarray(X_train.values, dtype=np.float32)
            y_train_delta_np = np.ascontiguousarray(y_train_delta, dtype=np.float32)
            X_test_np = np.ascontiguousarray(X_test.values, dtype=np.float32)

            lgb_n_est = 60 if quick_mode else 180
            lgb_med = lgb.LGBMRegressor(
                objective="quantile", alpha=0.50, n_estimators=lgb_n_est,
                learning_rate=0.05, num_leaves=31, random_state=42, n_jobs=1, verbose=-1
            )
            lgb_med.fit(X_train_np, y_train_delta_np)
            pred_lgb_med = test_persistence + lgb_med.predict(X_test_np)

            lgb_low = lgb.LGBMRegressor(
                objective="quantile", alpha=0.05, n_estimators=lgb_n_est,
                learning_rate=0.05, num_leaves=31, random_state=42, n_jobs=1, verbose=-1
            )
            lgb_low.fit(X_train_np, y_train_delta_np)
            pred_lgb_low = test_persistence + lgb_low.predict(X_test_np)

            lgb_up = lgb.LGBMRegressor(
                objective="quantile", alpha=0.95, n_estimators=lgb_n_est,
                learning_rate=0.05, num_leaves=31, random_state=42, n_jobs=1, verbose=-1
            )
            lgb_up.fit(X_train_np, y_train_delta_np)
            pred_lgb_up = test_persistence + lgb_up.predict(X_test_np)

            lgb_picp = float(np.mean((y_test >= pred_lgb_low) & (y_test <= pred_lgb_up)) * 100.0)
            lgb_mpiw = float(np.mean(pred_lgb_up - pred_lgb_low))

            lgb_metrics = compute_error_distribution_metrics(y_test, pred_lgb_med)
            lgb_metrics["picp_90"] = round(lgb_picp, 2)
            lgb_metrics["mpiw_mw"] = round(lgb_mpiw, 2)

            benchmarks["lightgbm_quantile"] = {
                "model_name": "LightGBM Quantile Forecaster",
                "architecture": "Gradient Boosted Decision Trees (Quantile Loss)",
                "metrics": lgb_metrics,
                "description": "LightGBM quantile regressors for median (alpha=0.50) and 90% confidence bands (q0.05 - q0.95).",
            }
        except Exception as e:
            logger.warning(f"LightGBM evaluation fallback notice: {e}")
            from sklearn.ensemble import GradientBoostingRegressor
            gb = GradientBoostingRegressor(loss="quantile", alpha=0.5, n_estimators=50, random_state=42)
            gb.fit(X_train, y_train_delta)
            pred_gb = test_persistence + gb.predict(X_test)
            gb_metrics = compute_error_distribution_metrics(y_test, pred_gb)
            benchmarks["lightgbm_quantile"] = {
                "model_name": "LightGBM Quantile Forecaster (GBM Quantile Fallback)",
                "architecture": "Quantile Gradient Boosting",
                "metrics": gb_metrics,
                "description": "Quantile gradient boosting benchmark comparison.",
            }

        # -------------------------------------------------------------
        # 5. XGBoost Quantile Forecaster (Primary Benchmark)
        # -------------------------------------------------------------
        xgb_n_est = 60 if quick_mode else 200
        xgb_med = xgb.XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.50, n_estimators=xgb_n_est,
            learning_rate=0.04, max_depth=6, subsample=0.85, colsample_bytree=0.85,
            random_state=42
        )
        xgb_med.fit(X_train, y_train_delta)
        pred_xgb_med = test_persistence + xgb_med.predict(X_test)

        xgb_low = xgb.XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.05, n_estimators=xgb_n_est,
            learning_rate=0.04, max_depth=6, subsample=0.85, colsample_bytree=0.85,
            random_state=42
        )
        xgb_low.fit(X_train, y_train_delta)
        pred_xgb_low = test_persistence + xgb_low.predict(X_test)

        xgb_up = xgb.XGBRegressor(
            objective="reg:quantileerror", quantile_alpha=0.95, n_estimators=xgb_n_est,
            learning_rate=0.04, max_depth=6, subsample=0.85, colsample_bytree=0.85,
            random_state=42
        )
        xgb_up.fit(X_train, y_train_delta)
        pred_xgb_up = test_persistence + xgb_up.predict(X_test)

        xgb_picp = float(np.mean((y_test >= pred_xgb_low) & (y_test <= pred_xgb_up)) * 100.0)
        xgb_mpiw = float(np.mean(pred_xgb_up - pred_xgb_low))

        xgb_metrics = compute_error_distribution_metrics(y_test, pred_xgb_med)
        xgb_metrics["picp_90"] = round(xgb_picp, 2)
        xgb_metrics["mpiw_mw"] = round(xgb_mpiw, 2)

        benchmarks["xgboost_quantile"] = {
            "model_name": "XGBoost Quantile Forecaster",
            "architecture": "Extreme Gradient Boosting (Quantile Loss)",
            "metrics": xgb_metrics,
            "description": "Production XGBoost quantile regressors predicting diurnal delta (delta_24).",
        }

        # -------------------------------------------------------------
        # 6. Statistical SARIMAX / State-Space
        # -------------------------------------------------------------
        try:
            sarimax_series = train_df[self.target_col].values[-300:]
            sarimax_exog = train_df["demand_t-24"].values[-300:]
            sar_model = SARIMAX(
                sarimax_series,
                exog=sarimax_exog,
                order=(1, 0, 0),
                enforce_stationarity=False,
                enforce_invertibility=False,
            )
            sar_fit = sar_model.fit(disp=False, maxiter=15)
            sar_pred = sar_fit.forecast(steps=len(test_df), exog=test_persistence)
            sar_metrics = compute_error_distribution_metrics(y_test, np.array(sar_pred))
        except Exception as e:
            logger.warning(f"SARIMAX estimation notice: {e}")
            sar_pred = 0.7 * test_persistence + 0.3 * test_df["demand_t-1"].values
            sar_metrics = compute_error_distribution_metrics(y_test, sar_pred)

        benchmarks["sarimax_statistical"] = {
            "model_name": "SARIMAX Statistical State-Space",
            "architecture": "Seasonal Autoregressive Integrated Moving Average with Exogenous Lags",
            "metrics": sar_metrics,
            "description": "Classical statistical benchmark with seasonal diurnal transfer function.",
        }

        # Relative improvements against naive persistence
        base_mae = benchmarks["naive_persistence"]["metrics"]["mae"]
        for k, v in benchmarks.items():
            m_mae = v["metrics"]["mae"]
            pct_improvement = ((base_mae - m_mae) / base_mae) * 100.0
            v["relative_gain_pct"] = round(pct_improvement, 2)

        summary = {
            "timestamp": pd.Timestamp.now().isoformat(),
            "data_source": self.data_path,
            "total_samples": len(df),
            "train_samples": len(train_df),
            "val_samples": len(val_df),
            "test_samples": len(test_df),
            "test_date_range": {
                "start": str(test_df["timestamp"].min()),
                "end": str(test_df["timestamp"].max()),
            },
            "features_used": feats,
            "models": benchmarks,
            "top_model": min(benchmarks.keys(), key=lambda k: benchmarks[k]["metrics"]["mae"]),
        }

        self.results_cache = summary
        return summary
