"""Train and persist the ML NILM Disaggregation model (backend/models/nilm_disaggregator.joblib)."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "backend")))

from services.personalisation.ml_nilm_model import train_and_save_nilm_model


if __name__ == "__main__":
    print("[Train NILM] Generating multi-appliance training dataset and fitting RandomForest...")
    result = train_and_save_nilm_model(n_samples=16000)
    print(f"[Train NILM] Saved model to: {result['model_path']}")
    print(f"[Train NILM] Appliances: {result['appliance_count']} | Metrics: {result['metrics']}")
