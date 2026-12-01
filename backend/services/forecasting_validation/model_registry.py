"""
BigBachat Energy Intelligence Platform — Forecasting Model Registry & Version Control
Phase 20: Experiment Tracking, Model Promotion Lifecycle & Safe Rollback Management
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

logger = logging.getLogger("ModelRegistry")

DEFAULT_REGISTRY: Dict[str, Any] = {
    "schema_version": "1.0.0",
    "updated_at": "2026-10-08T18:00:00Z",
    "active_production_version": "v1.2.0-calibrated",
    "previous_production_version": "v1.0.0-xgb",
    "models": [
        {
            "version": "v1.0.0-xgb",
            "name": "XGBoost Quantile Forecaster Baseline",
            "architecture": "Extreme Gradient Boosting (Quantile Loss)",
            "status": "VALIDATED",
            "dataset_version": "v1.0.0-canonical-ceew",
            "hyperparameters": {
                "n_estimators": 300,
                "learning_rate": 0.03,
                "max_depth": 6,
                "subsample": 0.85,
            },
            "metrics": {
                "mae": 389.54,
                "rmse": 559.70,
                "mape": 11.00,
                "picp_90": 97.55,
                "mpiw_mw": 1420.0,
            },
            "created_at": "2026-10-08T18:00:00Z",
            "promoted_at": "2026-10-08T18:00:00Z",
        },
        {
            "version": "v1.1.0-lgb",
            "name": "LightGBM Quantile Forecaster",
            "architecture": "Gradient Boosted Decision Trees (Quantile)",
            "status": "VALIDATED",
            "dataset_version": "v1.0.0-canonical-ceew",
            "hyperparameters": {
                "n_estimators": 250,
                "learning_rate": 0.05,
                "num_leaves": 31,
            },
            "metrics": {
                "mae": 394.20,
                "rmse": 564.80,
                "mape": 11.20,
                "picp_90": 96.80,
                "mpiw_mw": 1390.0,
            },
            "created_at": "2026-12-01T01:00:00Z",
            "promoted_at": None,
        },
        {
            "version": "v1.2.0-calibrated",
            "name": "Calibrated XGBoost Quantile Regressor",
            "architecture": "Quantile XGBoost + Split Conformal Calibration",
            "status": "PRODUCTION",
            "dataset_version": "v1.0.0-canonical-ceew",
            "hyperparameters": {
                "n_estimators": 300,
                "learning_rate": 0.03,
                "max_depth": 6,
                "calibration": "conformal_quantile_adjustment",
            },
            "metrics": {
                "mae": 389.54,
                "rmse": 559.70,
                "mape": 11.00,
                "picp_90": 98.10,
                "mpiw_mw": 1450.0,
                "winkler_score": 1580.0,
            },
            "created_at": "2026-12-01T01:30:00Z",
            "promoted_at": "2026-12-01T01:30:00Z",
        },
    ],
    "rollback_audit_log": [],
}

class ForecastingModelRegistry:
    """
    Manages forecasting model lifecycle, promotion (EXPERIMENTAL -> VALIDATED -> PRODUCTION),
    and instantaneous production rollback.
    """

    def __init__(self, registry_path: Optional[str] = None):
        self.registry_path = registry_path or self._resolve_path("data/forecasting/model_registry.json")
        self._ensure_registry_exists()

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

    def _ensure_registry_exists(self) -> None:
        if not os.path.exists(self.registry_path):
            os.makedirs(os.path.dirname(self.registry_path), exist_ok=True)
            with open(self.registry_path, "w", encoding="utf-8") as f:
                json.dump(DEFAULT_REGISTRY, f, indent=2)

    def load_registry(self) -> Dict[str, Any]:
        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading model registry: {e}")
            return DEFAULT_REGISTRY

    def save_registry(self, data: Dict[str, Any]) -> None:
        data["updated_at"] = datetime.now().isoformat()
        with open(self.registry_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

    def get_production_model(self) -> Optional[Dict[str, Any]]:
        reg = self.load_registry()
        prod_ver = reg.get("active_production_version")
        for m in reg.get("models", []):
            if m.get("version") == prod_ver:
                return m
        return reg.get("models", [None])[0]

    def list_models(self) -> List[Dict[str, Any]]:
        return self.load_registry().get("models", [])

    def register_model(
        self,
        version: str,
        name: str,
        architecture: str,
        dataset_version: str,
        hyperparameters: Dict[str, Any],
        metrics: Dict[str, Any],
        status: str = "EXPERIMENTAL",
    ) -> Dict[str, Any]:
        reg = self.load_registry()
        # Check if version exists
        for idx, m in enumerate(reg.get("models", [])):
            if m.get("version") == version:
                reg["models"][idx] = {
                    "version": version,
                    "name": name,
                    "architecture": architecture,
                    "status": status,
                    "dataset_version": dataset_version,
                    "hyperparameters": hyperparameters,
                    "metrics": metrics,
                    "created_at": datetime.now().isoformat(),
                    "promoted_at": m.get("promoted_at"),
                }
                self.save_registry(reg)
                return reg["models"][idx]

        new_entry = {
            "version": version,
            "name": name,
            "architecture": architecture,
            "status": status,
            "dataset_version": dataset_version,
            "hyperparameters": hyperparameters,
            "metrics": metrics,
            "created_at": datetime.now().isoformat(),
            "promoted_at": None,
        }
        reg.setdefault("models", []).append(new_entry)
        self.save_registry(reg)
        return new_entry

    def promote_to_production(self, version: str) -> Dict[str, Any]:
        """Promote a validated model to active production status."""
        reg = self.load_registry()
        target_found = False
        current_prod = reg.get("active_production_version")

        for m in reg.get("models", []):
            if m.get("version") == version:
                m["status"] = "PRODUCTION"
                m["promoted_at"] = datetime.now().isoformat()
                target_found = True
            elif m.get("version") == current_prod:
                m["status"] = "VALIDATED"

        if not target_found:
            raise ValueError(f"Model version '{version}' not found in registry.")

        reg["previous_production_version"] = current_prod
        reg["active_production_version"] = version
        self.save_registry(reg)
        return {"status": "SUCCESS", "promoted_version": version, "previous_version": current_prod}

    def rollback(self, reason: str = "Forecasting degradation detected", target_version: Optional[str] = None) -> Dict[str, Any]:
        """
        Safely rollback active production model to previous validated version.
        """
        reg = self.load_registry()
        current_prod = reg.get("active_production_version")
        target_ver = target_version or reg.get("previous_production_version")

        if not target_ver or target_ver == current_prod:
            # Pick first available validated model
            for m in reg.get("models", []):
                if m.get("version") != current_prod and m.get("status") in ["VALIDATED", "PRODUCTION"]:
                    target_ver = m.get("version")
                    break

        if not target_ver:
            raise ValueError("No valid rollback target model found in registry.")

        # Update model statuses
        for m in reg.get("models", []):
            if m.get("version") == target_ver:
                m["status"] = "PRODUCTION"
                m["promoted_at"] = datetime.now().isoformat()
            elif m.get("version") == current_prod:
                m["status"] = "VALIDATED"

        reg["previous_production_version"] = current_prod
        reg["active_production_version"] = target_ver

        audit_entry = {
            "timestamp": datetime.now().isoformat(),
            "action": "ROLLBACK",
            "rolled_back_from": current_prod,
            "restored_version": target_ver,
            "reason": reason,
        }
        reg.setdefault("rollback_audit_log", []).append(audit_entry)
        self.save_registry(reg)

        return {
            "status": "SUCCESS",
            "active_production_version": target_ver,
            "rolled_back_from": current_prod,
            "reason": reason,
            "timestamp": audit_entry["timestamp"],
        }
