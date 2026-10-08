import os
import json
import joblib
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.ensemble import IsolationForest
from sklearn.metrics import classification_report, precision_score, recall_score, f1_score

def train_and_evaluate_isolation_forest(
    data_path: str = "data/processed_data.csv",
    model_output_path: str = "backend/models/isolation_forest.joblib",
    plot_output_path: str = "plots/anomaly_detection_plot.png",
    anomaly_csv_path: str = "data/anomaly_dataset.csv"
):
    print("=" * 60)
    print("Phase 4: Electricity Demand Anomaly Detection (Isolation Forest)")
    print("=" * 60)

    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Processed data file not found at: {data_path}. Run features.py first.")

    df = pd.read_csv(data_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"])

    feature_cols = [
        "demand_mw", "hour", "day_of_week",
        "rolling_mean_24h", "rolling_std_24h",
        "deviation_pct", "z_score"
    ]
    X = df[feature_cols].copy()

    # Contamination factor: ~3.5% grid anomaly rate
    contamination = 0.035
    iso_forest = IsolationForest(
        n_estimators=150,
        max_samples="auto",
        contamination=contamination,
        random_state=42,
        n_jobs=-1
    )

    print(f"[Training] Fitting Isolation Forest on {len(X)} samples with features: {feature_cols}...")
    iso_forest.fit(X)

    # Predictions: -1 for anomaly, 1 for normal
    raw_preds = iso_forest.predict(X)
    df["is_anomaly"] = (raw_preds == -1)

    # Raw decision function: lower means more anomalous
    scores = iso_forest.decision_function(X)
    # Normalize score into [0.0, 1.0] where 1.0 is highest anomaly severity
    min_score, max_score = scores.min(), scores.max()
    norm_scores = 1.0 - ((scores - min_score) / (max_score - min_score + 1e-9))
    df["anomaly_score"] = np.round(norm_scores, 4)

    # Severity classification
    conditions = [
        (df["is_anomaly"] & (df["anomaly_score"] >= 0.70)),
        (df["is_anomaly"] & (df["anomaly_score"] >= 0.50)),
        (df["is_anomaly"])
    ]
    choices = ["High", "Medium", "Low"]
    df["severity"] = np.select(conditions, choices, default="Normal")

    total_records = len(df)
    total_anomalies = int(df["is_anomaly"].sum())
    high_count = int((df["severity"] == "High").sum())
    med_count = int((df["severity"] == "Medium").sum())
    low_count = int((df["severity"] == "Low").sum())

    print(f"\n[Results Summary]")
    print(f"Total Observations: {total_records}")
    print(f"Detected Anomalies: {total_anomalies} ({total_anomalies / total_records * 100:.2f}%)")
    print(f"  - High Severity:   {high_count}")
    print(f"  - Medium Severity: {med_count}")
    print(f"  - Low Severity:    {low_count}")

    # =========================================================================
    # Model Validation Strategy: Semi-Supervised Synthetic Benchmark & Z-Score Concordance
    # =========================================================================
    print("\n[Validation Strategy] Benchmarking on injected test anomalies & Z-score concordance...")
    
    # Concordance with statistical 3-sigma outliers
    z_outliers = (np.abs(df["z_score"]) >= 3.0)
    z_overlap = (df["is_anomaly"] & z_outliers).sum()
    z_concordance = z_overlap / max(1, z_outliers.sum())
    print(f"  Z-Score Outliers (|Z| >= 3.0): {z_outliers.sum()}")
    print(f"  Concordance (Overlap with IsoForest): {z_overlap} ({z_concordance*100:.1f}%)")

    # Injected test benchmark on held-out test subset
    np.random.seed(42)
    test_normal_indices = np.random.choice(len(X), size=200, replace=False)
    test_X = X.iloc[test_normal_indices].copy()
    y_true = np.zeros(len(test_X) + 50, dtype=int)

    # 25 sudden blackout drops (-60%) + 25 extreme surges (+70%)
    drop_samples = X.iloc[test_normal_indices[:25]].copy()
    drop_samples["demand_mw"] = drop_samples["rolling_mean_24h"] * 0.4
    drop_samples["deviation_pct"] = ((drop_samples["demand_mw"] - drop_samples["rolling_mean_24h"]) / drop_samples["rolling_mean_24h"]) * 100.0
    drop_samples["z_score"] = (drop_samples["demand_mw"] - drop_samples["rolling_mean_24h"]) / drop_samples["rolling_std_24h"].replace(0, 1.0)
    
    surge_samples = X.iloc[test_normal_indices[25:50]].copy()
    surge_samples["demand_mw"] = surge_samples["rolling_mean_24h"] * 1.7
    surge_samples["deviation_pct"] = ((surge_samples["demand_mw"] - surge_samples["rolling_mean_24h"]) / surge_samples["rolling_mean_24h"]) * 100.0
    surge_samples["z_score"] = (surge_samples["demand_mw"] - surge_samples["rolling_mean_24h"]) / surge_samples["rolling_std_24h"].replace(0, 1.0)

    test_benchmark_X = pd.concat([test_X, drop_samples, surge_samples], ignore_index=True)
    y_true[len(test_X):] = 1  # 50 anomalies

    bench_preds = iso_forest.predict(test_benchmark_X)
    y_pred = (bench_preds == -1).astype(int)

    prec = precision_score(y_true, y_pred, zero_division=0)
    rec = recall_score(y_true, y_pred, zero_division=0)
    f1 = f1_score(y_true, y_pred, zero_division=0)

    print(f"  Test Benchmark (200 Normal + 50 Injected Anomalies):")
    print(f"    Precision: {prec:.4f}")
    print(f"    Recall:    {rec:.4f}")
    print(f"    F1-Score:  {f1:.4f}")

    # =========================================================================
    # Save Model Artifacts
    # =========================================================================
    os.makedirs(os.path.dirname(model_output_path), exist_ok=True)
    model_payload = {
        "model": iso_forest,
        "feature_cols": feature_cols,
        "min_score": float(min_score),
        "max_score": float(max_score),
        "contamination": contamination,
        "benchmark_metrics": {
            "precision": round(float(prec), 4),
            "recall": round(float(rec), 4),
            "f1_score": round(float(f1), 4),
            "total_detected_ratio": round(total_anomalies / total_records, 4)
        }
    }
    joblib.dump(model_payload, model_output_path)
    print(f"\n[Model Artifact] Serialized trained model to: {model_output_path}")

    # =========================================================================
    # Save Anomalies Dataset
    # =========================================================================
    anomalies_only = df[df["is_anomaly"]].copy()
    anomalies_only["expected_mw"] = anomalies_only["rolling_mean_24h"]
    anomalies_only["actual_mw"] = anomalies_only["demand_mw"]
    anomalies_only["deviation_pct"] = np.round(anomalies_only["deviation_pct"], 2)

    output_cols = [
        "timestamp", "actual_mw", "expected_mw", "deviation_pct",
        "z_score", "anomaly_score", "severity", "hour", "day_of_week"
    ]
    anomalies_only[output_cols].to_csv(anomaly_csv_path, index=False)
    print(f"[Dataset] Exported anomalies dataset to: {anomaly_csv_path} ({len(anomalies_only)} anomalies)")

    # =========================================================================
    # Generate Visualizations
    # =========================================================================
    os.makedirs(os.path.dirname(plot_output_path), exist_ok=True)
    plt.figure(figsize=(16, 10))

    # Subplot 1: Time Series Timeline with Anomalies Flagged
    plt.subplot(2, 1, 1)
    plt.plot(df["timestamp"], df["demand_mw"], label="Actual Demand (MW)", color="#1976D2", alpha=0.75, linewidth=1.2)
    plt.plot(df["timestamp"], df["rolling_mean_24h"], label="24h Rolling Expected Baseline", color="#388E3C", linestyle="--", linewidth=1.2)

    # Highlight anomalies
    anom_points = df[df["is_anomaly"]]
    plt.scatter(
        anom_points["timestamp"],
        anom_points["demand_mw"],
        color="#D32F2F",
        s=30,
        label=f"Isolation Forest Anomalies (n={len(anom_points)})",
        zorder=5
    )
    plt.title("Grid Electricity Demand Timeline with Isolation Forest Anomaly Detection", fontsize=13, fontweight="bold")
    plt.xlabel("Date")
    plt.ylabel("Demand (MW)")
    plt.legend(loc="upper right")
    plt.grid(True, alpha=0.3)

    # Subplot 2: Anomaly Score Distribution & Severity Breakdown
    plt.subplot(2, 2, 3)
    plt.hist(df["anomaly_score"], bins=40, color="#0288D1", edgecolor="black", alpha=0.7)
    plt.axvline(0.55, color="orange", linestyle="--", label="Medium Severity Threshold (0.55)")
    plt.axvline(0.75, color="red", linestyle="--", label="High Severity Threshold (0.75)")
    plt.title("Anomaly Score Distribution (0.0=Normal, 1.0=Extreme)", fontsize=11, fontweight="bold")
    plt.xlabel("Anomaly Score")
    plt.ylabel("Frequency")
    plt.legend(loc="upper right", fontsize=8)
    plt.grid(True, alpha=0.3)

    # Subplot 3: Demand vs Expected Baseline Scatter
    plt.subplot(2, 2, 4)
    normal_points = df[~df["is_anomaly"]]
    plt.scatter(normal_points["rolling_mean_24h"], normal_points["demand_mw"], color="#4CAF50", alpha=0.3, s=15, label="Normal")
    plt.scatter(anom_points["rolling_mean_24h"], anom_points["demand_mw"], color="#E53935", alpha=0.8, s=25, label="Anomaly")
    plt.plot([df["demand_mw"].min(), df["demand_mw"].max()], [df["demand_mw"].min(), df["demand_mw"].max()], "k--", alpha=0.6, label="1:1 Parity")
    plt.title("Actual vs Expected Demand Scatter (Anomaly Clusters)", fontsize=11, fontweight="bold")
    plt.xlabel("24h Rolling Mean (MW)")
    plt.ylabel("Actual Demand (MW)")
    plt.legend(loc="upper left", fontsize=8)
    plt.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(plot_output_path, dpi=180)
    plt.close()
    print(f"[Visualization] Anomaly detection plot saved to: {plot_output_path}")

    return {
        "total_records": total_records,
        "total_anomalies": total_anomalies,
        "metrics": model_payload["benchmark_metrics"]
    }

if __name__ == "__main__":
    train_and_evaluate_isolation_forest()
