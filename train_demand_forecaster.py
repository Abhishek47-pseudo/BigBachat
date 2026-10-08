import os
import json
import joblib
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import xgboost as xgb
from sklearn.metrics import mean_absolute_error, mean_squared_error

def mean_absolute_percentage_error(y_true, y_pred, eps=1e-5):
    """Compute Mean Absolute Percentage Error (MAPE) safely."""
    y_true = np.array(y_true, dtype=float)
    y_pred = np.array(y_pred, dtype=float)
    safe_true = np.where(np.abs(y_true) < eps, eps, y_true)
    return float(np.mean(np.abs((y_true - y_pred) / safe_true)) * 100.0)

def prepare_feature_matrix(df: pd.DataFrame):
    """Generate engineering features and delta targets for forecasting."""
    data = df.copy()
    
    # Lag differences capturing recent intraday velocity
    data["diff_1_2"] = data["demand_t-1"] - data["demand_t-2"]
    data["diff_1_24"] = data["demand_t-1"] - data["demand_t-24"]

    # Target: 24-hour diurnal delta relative to persistence baseline
    data["delta_24"] = data["demand_mw"] - data["demand_t-24"]

    feature_cols = [
        # Calendar & Intraday Periodicity
        "hour", "day_of_week", "day_of_month", "month", "is_weekend", "is_peak_hour",
        "sin_hour", "cos_hour", "sin_month", "cos_month", "sin_dow", "cos_dow",
        # Autoregressive Lags
        "demand_t-1", "demand_t-2", "demand_t-24", "demand_t-48", "demand_t-168",
        # Velocity & Momentum
        "diff_1_2", "diff_1_24",
        # Rolling Windows
        "rolling_mean_24h", "rolling_std_24h", "rolling_min_24h", "rolling_max_24h",
        "rolling_mean_7d"
    ]

    return data, feature_cols

def train_and_evaluate_forecaster(
    data_path: str = "data/processed_data.csv",
    model_output_path: str = "backend/models/demand_forecaster.joblib",
    plot_output_path: str = "plots/forecasting_evaluation_plot.png"
):
    print("=" * 70)
    print("Phase 3: Electricity Demand Forecasting (XGBoost Quantile Regressor)")
    print("=" * 70)

    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Processed dataset not found at: {data_path}. Run features.py first.")

    raw_df = pd.read_csv(data_path)
    raw_df["timestamp"] = pd.to_datetime(raw_df["timestamp"])
    raw_df = raw_df.sort_values("timestamp").reset_index(drop=True)

    df, feature_cols = prepare_feature_matrix(raw_df)
    target_col = "demand_mw"
    delta_col = "delta_24"

    # Chronological Split (80% Train, 20% Test) to prevent data leakage
    n_total = len(df)
    n_train = int(n_total * 0.80)
    train_df = df.iloc[:n_train].copy()
    test_df = df.iloc[n_train:].copy()

    X_train, y_train_delta = train_df[feature_cols], train_df[delta_col]
    X_test, y_test_actual = test_df[feature_cols], test_df[target_col]
    test_persistence = test_df["demand_t-24"].values

    print(f"\n[Dataset Summary]")
    print(f"Total Observations: {n_total} hourly records")
    print(f"Train Set: {len(train_df)} samples ({train_df['timestamp'].min()} -> {train_df['timestamp'].max()})")
    print(f"Test Set:  {len(test_df)} samples ({test_df['timestamp'].min()} -> {test_df['timestamp'].max()})")
    print(f"Features:  {len(feature_cols)} predictor variables")

    # =========================================================================
    # Step 3.1: Baseline Models
    # =========================================================================
    print("\n" + "-" * 50)
    print("Step 3.1: Evaluating Baseline Forecasting Models")
    print("-" * 50)

    # 1. Naive Persistence Baseline: y_t = y_{t-24}
    y_pred_naive = test_persistence
    mae_naive = mean_absolute_error(y_test_actual, y_pred_naive)
    rmse_naive = float(np.sqrt(mean_squared_error(y_test_actual, y_pred_naive)))
    mape_naive = mean_absolute_percentage_error(y_test_actual, y_pred_naive)

    print(f"1. Naive Persistence (Lag-24 Baseline):")
    print(f"   MAE:  {mae_naive:.2f} MW")
    print(f"   RMSE: {rmse_naive:.2f} MW")
    print(f"   MAPE: {mape_naive:.2f}%")

    # 2. Seasonal Profile Baseline: Historical mean per (day_of_week, hour)
    seasonal_lookup = train_df.groupby(["day_of_week", "hour"])[target_col].mean().to_dict()
    y_pred_seasonal = np.array([
        seasonal_lookup.get((dow, hr), train_df[target_col].mean())
        for dow, hr in zip(test_df["day_of_week"], test_df["hour"])
    ])
    mae_seasonal = mean_absolute_error(y_test_actual, y_pred_seasonal)
    rmse_seasonal = float(np.sqrt(mean_squared_error(y_test_actual, y_pred_seasonal)))
    mape_seasonal = mean_absolute_percentage_error(y_test_actual, y_pred_seasonal)

    print(f"\n2. Seasonal Profile Baseline (Day-of-Week x Hour):")
    print(f"   MAE:  {mae_seasonal:.2f} MW")
    print(f"   RMSE: {rmse_seasonal:.2f} MW")
    print(f"   MAPE: {mape_seasonal:.2f}%")

    # =========================================================================
    # Step 3.2: Machine Learning Forecaster (XGBoost Quantile Regressors)
    # =========================================================================
    print("\n" + "-" * 50)
    print("Step 3.2: Training XGBoost Forecasters (Median + Quantiles)")
    print("-" * 50)

    # Point Forecast Model (Trained on 24h diurnal delta)
    print("Training Point / Median Forecaster (XGBoost Regressor)...")
    xgb_median = xgb.XGBRegressor(
        n_estimators=220,
        max_depth=5,
        learning_rate=0.035,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1
    )
    xgb_median.fit(X_train, y_train_delta)

    # Lower Quantile Forecaster (alpha = 0.05, 5th percentile)
    print("Training Lower Bound Forecaster (Quantile alpha=0.05)...")
    xgb_lower = xgb.XGBRegressor(
        objective="reg:quantileerror",
        quantile_alpha=0.05,
        n_estimators=200,
        max_depth=5,
        learning_rate=0.035,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1
    )
    xgb_lower.fit(X_train, y_train_delta)

    # Upper Quantile Forecaster (alpha = 0.95, 95th percentile)
    print("Training Upper Bound Forecaster (Quantile alpha=0.95)...")
    xgb_upper = xgb.XGBRegressor(
        objective="reg:quantileerror",
        quantile_alpha=0.95,
        n_estimators=200,
        max_depth=5,
        learning_rate=0.035,
        subsample=0.85,
        colsample_bytree=0.85,
        random_state=42,
        n_jobs=-1
    )
    xgb_upper.fit(X_train, y_train_delta)

    # =========================================================================
    # Step 3.3: Evaluation & Benchmarking
    # =========================================================================
    print("\n" + "-" * 50)
    print("Step 3.3: Comparative Academic Evaluation")
    print("-" * 50)

    delta_pred_median = xgb_median.predict(X_test)
    delta_pred_lower = xgb_lower.predict(X_test)
    delta_pred_upper = xgb_upper.predict(X_test)

    # Reconstruct actual demand in MW: y_pred = demand_t-24 + predicted_delta
    y_pred_median = test_persistence + delta_pred_median
    y_pred_lower = test_persistence + np.minimum(delta_pred_lower, delta_pred_median)
    y_pred_upper = test_persistence + np.maximum(delta_pred_upper, delta_pred_median)

    # Accuracy Metrics
    mae_xgb = mean_absolute_error(y_test_actual, y_pred_median)
    rmse_xgb = float(np.sqrt(mean_squared_error(y_test_actual, y_pred_median)))
    mape_xgb = mean_absolute_percentage_error(y_test_actual, y_pred_median)

    # Prediction Interval Coverage Probability (PICP) for nominal 90% confidence interval
    y_true_vals = y_test_actual.values
    in_interval = (y_true_vals >= y_pred_lower) & (y_true_vals <= y_pred_upper)
    picp = float(np.mean(in_interval) * 100.0)
    mpiw = float(np.mean(y_pred_upper - y_pred_lower))

    # Error Reductions vs Naive Baseline
    gain_mae = float(((mae_naive - mae_xgb) / mae_naive) * 100.0)
    gain_rmse = float(((rmse_naive - rmse_xgb) / rmse_naive) * 100.0)
    gain_mape = float(((mape_naive - mape_xgb) / mape_naive) * 100.0)

    print(f"XGBoost Demand Forecaster:")
    print(f"   MAE:  {mae_xgb:.2f} MW ({gain_mae:+.2f}% improvement vs Naive)")
    print(f"   RMSE: {rmse_xgb:.2f} MW ({gain_rmse:+.2f}% improvement vs Naive)")
    print(f"   MAPE: {mape_xgb:.2f}% ({gain_mape:+.2f}% improvement vs Naive)")
    print(f"\nUncertainty Quantification (90% Confidence Interval):")
    print(f"   PICP (Empirical Coverage): {picp:.2f}% (Target: 90.0%)")
    print(f"   MPIW (Mean Interval Width): {mpiw:.2f} MW")

    # Feature Importances
    importances = xgb_median.feature_importances_
    fi_df = pd.DataFrame({"feature": feature_cols, "importance": importances}).sort_values("importance", ascending=False)
    print("\nTop 7 Predictive Features:")
    for idx, row in fi_df.head(7).iterrows():
        print(f"   - {row['feature']:20s}: {row['importance'] * 100:.2f}%")

    # =========================================================================
    # Step 3.4: Plotting & Artifact Serialization
    # =========================================================================
    os.makedirs(os.path.dirname(plot_output_path), exist_ok=True)
    os.makedirs(os.path.dirname(model_output_path), exist_ok=True)

    fig, axes = plt.subplots(3, 1, figsize=(15, 12), gridspec_kw={"height_ratios": [2.2, 1.2, 1.2]})

    # Subplot 1: Forecast vs Actual on last 168 hours (7 days) of test set
    eval_slice = test_df.iloc[-168:].copy()
    slice_actual = eval_slice[target_col].values
    slice_pred = y_pred_median[-168:]
    slice_lower = y_pred_lower[-168:]
    slice_upper = y_pred_upper[-168:]
    slice_naive = eval_slice["demand_t-24"].values
    timestamps = eval_slice["timestamp"]

    ax1 = axes[0]
    ax1.plot(timestamps, slice_actual, label="Actual Grid Demand (CEEW)", color="#0f172a", linewidth=2.0)
    ax1.plot(timestamps, slice_pred, label=r"XGBoost Forecaster ($\hat{y}$)", color="#0284c7", linewidth=2.0)
    ax1.plot(timestamps, slice_naive, label="Naive Lag-24 Baseline", color="#94a3b8", linestyle="--", linewidth=1.2, alpha=0.7)
    ax1.fill_between(
        timestamps,
        slice_lower,
        slice_upper,
        color="#38bdf8",
        alpha=0.25,
        label=f"90% Prediction Interval [q0.05, q0.95] (PICP={picp:.1f}%)"
    )
    ax1.set_title("BigBachat Energy Intelligence: Demand Forecasting Benchmark (7-Day Horizon)", fontsize=13, fontweight="bold")
    ax1.set_ylabel("Grid Demand (MW)", fontsize=11)
    ax1.grid(True, linestyle=":", alpha=0.6)
    ax1.legend(loc="upper left", framealpha=0.9)

    # Subplot 2: Prediction Residuals & Error Distribution
    ax2 = axes[1]
    residuals = y_true_vals - y_pred_median
    ax2.plot(test_df["timestamp"].iloc[-168:], residuals[-168:], color="#ef4444", linewidth=1.2, label=r"Residual $(y - \hat{y})$")
    ax2.axhline(0, color="#64748b", linestyle="--", linewidth=1)
    ax2.axhline(mae_xgb, color="#f59e0b", linestyle=":", label=f"+MAE ({mae_xgb:.1f} MW)")
    ax2.axhline(-mae_xgb, color="#f59e0b", linestyle=":", label=f"-MAE (-{mae_xgb:.1f} MW)")
    ax2.set_title(f"Forecast Error Timeline on Held-Out Test Split (Mean Absolute Error = {mae_xgb:.1f} MW)", fontsize=11, fontweight="bold")
    ax2.set_ylabel("Error (MW)", fontsize=11)
    ax2.grid(True, linestyle=":", alpha=0.6)
    ax2.legend(loc="upper right", framealpha=0.9)

    # Subplot 3: Feature Importances
    ax3 = axes[2]
    top_fi = fi_df.head(10).iloc[::-1]
    ax3.barh(top_fi["feature"], top_fi["importance"] * 100, color="#3b82f6", edgecolor="#1d4ed8")
    ax3.set_title("Top 10 Feature Importances (XGBoost Regressor)", fontsize=11, fontweight="bold")
    ax3.set_xlabel("Relative Importance (%)", fontsize=11)
    ax3.grid(True, linestyle=":", alpha=0.6, axis="x")

    plt.tight_layout()
    plt.savefig(plot_output_path, dpi=300)
    plt.close()
    print(f"\n[Artifact] Saved evaluation figure to: {plot_output_path}")

    # Serialize Model Artifact
    model_bundle = {
        "model_median": xgb_median,
        "model_lower": xgb_lower,
        "model_upper": xgb_upper,
        "feature_cols": feature_cols,
        "target_col": target_col,
        "metrics": {
            "mae": round(float(mae_xgb), 2),
            "rmse": round(float(rmse_xgb), 2),
            "mape": round(float(mape_xgb), 2),
            "picp": round(float(picp), 2),
            "mpiw": round(float(mpiw), 2),
            "gain_mae_pct": round(float(gain_mae), 2),
            "gain_rmse_pct": round(float(gain_rmse), 2),
            "gain_mape_pct": round(float(gain_mape), 2),
        },
        "baseline_metrics": {
            "naive": {
                "name": "Lag-24 Persistence Baseline",
                "mae": round(float(mae_naive), 2),
                "rmse": round(float(rmse_naive), 2),
                "mape": round(float(mape_naive), 2),
            },
            "seasonal": {
                "name": "Day-of-Week x Hour Seasonal Baseline",
                "mae": round(float(mae_seasonal), 2),
                "rmse": round(float(rmse_seasonal), 2),
                "mape": round(float(mape_seasonal), 2),
            }
        },
        "seasonal_lookup": seasonal_lookup,
        "train_samples": len(train_df),
        "test_samples": len(test_df),
        "last_trained": pd.Timestamp.now().isoformat()
    }

    joblib.dump(model_bundle, model_output_path, compress=3)
    print(f"[Artifact] Serialized forecaster bundle to: {model_output_path}")

    return model_bundle

if __name__ == "__main__":
    train_and_evaluate_forecaster()
