"""ML-Powered Multi-Unit NILM Disaggregation Engine.

Uses a trained scikit-learn MultiOutputRegressor(RandomForestRegressor) model
saved at `backend/models/nilm_disaggregator.joblib`, combined with:
- Temporal context features (cyclical hour, peak window, weekend, rolling stats)
- Step-change (delta_kw) edge matching
- Smart-plug observed telemetry priority
- Physical power-balance refinement so inferred appliance counts sum closely
  to the observed aggregate meter reading.
"""

from __future__ import annotations

import math
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.multioutput import MultiOutputRegressor
from sklearn.preprocessing import StandardScaler

MODEL_CANDIDATES = [
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "models", "nilm_disaggregator.joblib")),
    os.path.abspath("backend/models/nilm_disaggregator.joblib"),
    os.path.abspath("models/nilm_disaggregator.joblib"),
]

_CACHED_NILM_BUNDLE: Optional[Dict[str, Any]] = None


def _get_signatures() -> List[Dict[str, Any]]:
    from services.personalisation.appliance_nilm import APPLIANCE_SIGNATURES
    return APPLIANCE_SIGNATURES


def get_nilm_model_bundle() -> Optional[Dict[str, Any]]:
    """Lazy-load and cache the trained ML NILM disaggregator bundle."""
    global _CACHED_NILM_BUNDLE
    if _CACHED_NILM_BUNDLE is not None:
        return _CACHED_NILM_BUNDLE
    for path in MODEL_CANDIDATES:
        if os.path.exists(path):
            try:
                _CACHED_NILM_BUNDLE = joblib.load(path)
                return _CACHED_NILM_BUNDLE
            except Exception as exc:
                print(f"[ML-NILM] Warning: could not load {path}: {exc}")
    return None


def build_nilm_feature_vector(
    aggregate_kw: float,
    delta_kw: float,
    hour: int,
    is_weekend: int,
    rolling_mean_kw: float,
    rolling_std_kw: float,
    has_ac: int = 1,
    has_geyser: int = 1,
    has_ev: int = 1,
) -> np.ndarray:
    """Build deterministic feature vector for ML NILM inference."""
    hr = int(hour) % 24
    hour_sin = math.sin(2.0 * math.pi * hr / 24.0)
    hour_cos = math.cos(2.0 * math.pi * hr / 24.0)
    is_peak = 1.0 if 18 <= hr <= 22 else 0.0
    is_night = 1.0 if (hr >= 22 or hr <= 5) else 0.0
    is_morning = 1.0 if 6 <= hr <= 9 else 0.0
    is_afternoon = 1.0 if 12 <= hr <= 17 else 0.0

    return np.array(
        [
            float(aggregate_kw),
            float(delta_kw),
            abs(float(delta_kw)),
            hour_sin,
            hour_cos,
            float(is_weekend),
            is_peak,
            is_night,
            is_morning,
            is_afternoon,
            float(rolling_mean_kw),
            float(rolling_std_kw),
            float(has_ac),
            float(has_geyser),
            float(has_ev),
        ],
        dtype=np.float64,
    )


def generate_nilm_training_data(
    n_samples: int = 16000,
    seed: int = 42,
) -> Tuple[np.ndarray, np.ndarray, List[str]]:
    """Generate realistic multi-appliance household load combinations for training."""
    rng = np.random.default_rng(seed)
    sigs = _get_signatures()
    app_ids = [s["id"] for s in sigs]

    X_rows: List[np.ndarray] = []
    Y_rows: List[np.ndarray] = []

    for _ in range(n_samples):
        hr = int(rng.integers(0, 24))
        is_weekend = int(rng.random() < 0.28)
        has_ac = int(rng.random() < 0.85)
        has_geyser = int(rng.random() < 0.85)
        has_ev = int(rng.random() < 0.55)

        counts = np.zeros(len(sigs), dtype=np.float64)
        total_kw = 0.0

        for idx, spec in enumerate(sigs):
            aid = spec["id"]
            qty = int(spec.get("default_quantity", 1))
            rated = float(spec["typical_kw"])
            cand_hours = spec.get("candidate_hours", list(range(24)))
            in_window = hr in cand_hours

            # Ownership gate
            req = spec.get("requires_flag")
            if req == "has_ac" and not has_ac:
                continue
            if req == "has_geyser" and not has_geyser:
                continue
            if req == "has_ev" and not has_ev:
                continue

            if aid == "baseload_fridge_router":
                active = 1 if rng.random() < 0.98 else 0
            elif aid == "ceiling_fan":
                p = 0.65 if in_window else 0.25
                active = int(rng.binomial(qty, p))
            elif aid == "led_lights":
                if 18 <= hr <= 23 or 5 <= hr <= 7:
                    p = 0.55
                elif 8 <= hr <= 17:
                    p = 0.12
                else:
                    p = 0.08
                active = int(rng.binomial(qty, p))
            elif aid == "air_conditioner":
                p = 0.45 if in_window else 0.12
                active = int(rng.binomial(qty, p))
            elif aid == "ev_charger_home":
                p = 0.25 if in_window else 0.05
                active = 1 if rng.random() < p else 0
            else:
                p = 0.35 if in_window else 0.07
                active = int(rng.binomial(qty, p))

            counts[idx] = active / max(1, qty)
            total_kw += active * rated

        noise = float(rng.normal(0.0, 0.025))
        agg_kw = max(0.0, total_kw + noise)

        # Simulate realistic step change delta_kw (either 0, or one appliance/unit switching)
        if rng.random() < 0.65:
            pick = int(rng.integers(0, len(sigs)))
            sign = 1.0 if counts[pick] > 0 and rng.random() < 0.6 else -1.0
            delta_kw = sign * float(sigs[pick]["typical_kw"]) + float(rng.normal(0.0, 0.015))
        else:
            delta_kw = float(rng.normal(0.0, 0.02))

        rolling_mean = max(0.05, agg_kw * float(rng.uniform(0.65, 1.25)))
        rolling_std = float(rng.uniform(0.08, 0.65))

        feat = build_nilm_feature_vector(
            aggregate_kw=agg_kw,
            delta_kw=delta_kw,
            hour=hr,
            is_weekend=is_weekend,
            rolling_mean_kw=rolling_mean,
            rolling_std_kw=rolling_std,
            has_ac=has_ac,
            has_geyser=has_geyser,
            has_ev=has_ev,
        )
        X_rows.append(feat)
        Y_rows.append(counts)

    return np.vstack(X_rows), np.vstack(Y_rows), app_ids


def train_and_save_nilm_model(
    output_path: Optional[str] = None,
    n_samples: int = 16000,
) -> Dict[str, Any]:
    """Train the MultiOutput RandomForest NILM model and save to disk."""
    global _CACHED_NILM_BUNDLE
    target_path = output_path or MODEL_CANDIDATES[0]
    os.makedirs(os.path.dirname(target_path), exist_ok=True)

    X, Y, app_ids = generate_nilm_training_data(n_samples=n_samples)
    split = int(len(X) * 0.85)
    X_train, X_test = X[:split], X[split:]
    Y_train, Y_test = Y[:split], Y[split:]

    scaler = StandardScaler()
    X_train_s = scaler.fit_transform(X_train)
    X_test_s = scaler.transform(X_test)

    base_rf = RandomForestRegressor(
        n_estimators=60,
        max_depth=14,
        min_samples_leaf=3,
        random_state=42,
        n_jobs=-1,
    )
    model = MultiOutputRegressor(base_rf)
    model.fit(X_train_s, Y_train)

    preds = np.clip(model.predict(X_test_s), 0.0, 1.0)
    mae = float(np.mean(np.abs(preds - Y_test)))
    binary_acc = float(np.mean((preds >= 0.35) == (Y_test > 0.0)))

    bundle = {
        "model": model,
        "scaler": scaler,
        "appliance_ids": app_ids,
        "method": "ml_random_forest_nilm_v2",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "test_mae_ratio": round(mae, 4),
            "test_on_off_accuracy": round(binary_acc, 4),
            "n_samples": n_samples,
        },
    }
    joblib.dump(bundle, target_path, compress=3)
    _CACHED_NILM_BUNDLE = bundle
    return {
        "model_path": target_path,
        "metrics": bundle["metrics"],
        "appliance_count": len(app_ids),
    }


def predict_appliance_states_ml(
    aggregate_kw: float,
    delta_kw: float = 0.0,
    timestamp_iso: Optional[str] = None,
    rolling_mean_kw: Optional[float] = None,
    rolling_std_kw: float = 0.25,
    ratings_kw: Optional[Dict[str, float]] = None,
    quantities: Optional[Dict[str, int]] = None,
    smart_plug_states: Optional[Dict[str, Dict[str, Any]]] = None,
    profile_flags: Optional[Dict[str, bool]] = None,
) -> Dict[str, Any]:
    """Infer multi-unit appliance states from an aggregate reading using ML + power balance."""
    sigs = _get_signatures()
    ratings = dict(ratings_kw or {})
    qtys = dict(quantities or {})
    plugs = dict(smart_plug_states or {})
    flags = dict(profile_flags or {})

    # Parse timestamp for temporal features
    dt = datetime.now(timezone.utc)
    if timestamp_iso:
        try:
            dt = datetime.fromisoformat(str(timestamp_iso).replace("Z", "+00:00"))
        except Exception:
            pass
    hr = dt.hour
    is_weekend = 1 if dt.weekday() >= 5 else 0

    # Subtract smart-plug observed load first so ML disaggregates the remaining load
    observed_kw = 0.0
    for aid, plug in plugs.items():
        observed_kw += float(plug.get("power_kw", 0.0))
    remaining_agg_kw = max(0.0, float(aggregate_kw) - observed_kw)

    bundle = get_nilm_model_bundle()
    ml_scores: Dict[str, float] = {}
    ml_method = "ml_random_forest_nilm_v2"

    if bundle is not None:
        feat = build_nilm_feature_vector(
            aggregate_kw=remaining_agg_kw,
            delta_kw=delta_kw,
            hour=hr,
            is_weekend=is_weekend,
            rolling_mean_kw=rolling_mean_kw if rolling_mean_kw is not None else remaining_agg_kw,
            rolling_std_kw=rolling_std_kw,
            has_ac=int(flags.get("has_ac", True)),
            has_geyser=int(flags.get("has_geyser", True)),
            has_ev=int(flags.get("has_ev", True)),
        ).reshape(1, -1)
        feat_s = bundle["scaler"].transform(feat)
        raw_pred = np.clip(bundle["model"].predict(feat_s)[0], 0.0, 1.0)
        for idx, aid in enumerate(bundle["appliance_ids"]):
            ml_scores[aid] = float(raw_pred[idx])
    else:
        ml_method = "heuristic_power_balance_fallback"
        for spec in sigs:
            ml_scores[spec["id"]] = 0.25

    # Build candidate list for non-smart-plug appliances
    pred_counts: Dict[str, int] = {}
    pred_conf: Dict[str, float] = {}

    # 1. Baseload anchor
    baseload_rated = float(ratings.get("baseload_fridge_router", 0.16))
    if "baseload_fridge_router" not in plugs:
        if remaining_agg_kw >= 0.04:
            pred_counts["baseload_fridge_router"] = 1
            pred_conf["baseload_fridge_router"] = 0.90 if remaining_agg_kw >= baseload_rated * 0.7 else 0.72
            target_residual = max(0.0, remaining_agg_kw - min(remaining_agg_kw, baseload_rated))
        else:
            pred_counts["baseload_fridge_router"] = 0
            pred_conf["baseload_fridge_router"] = 0.85
            target_residual = 0.0
    else:
        target_residual = remaining_agg_kw

    # 2. Score controllable appliances using ML prediction + edge delta affinity
    controllable = [
        s for s in sigs
        if s["id"] != "baseload_fridge_router" and s["id"] not in plugs
    ]
    for s in controllable:
        aid = s["id"]
        pred_counts[aid] = 0
        pred_conf[aid] = 0.72

    # Sort by ML score * unit alignment so high-confidence ML appliances get allocated first
    def _priority_key(spec: Dict[str, Any]) -> Tuple[float, float]:
        aid = spec["id"]
        rated = float(ratings.get(aid, spec["typical_kw"]))
        score = ml_scores.get(aid, 0.1)
        # Edge delta affinity bonus
        if abs(delta_kw) >= 0.015:
            rel_err = abs(abs(delta_kw) - rated) / max(0.05, rated)
            if rel_err <= 0.25:
                score += 0.35
        return (score, rated)

    ranked = sorted(controllable, key=_priority_key, reverse=True)

    # First pass: allocate heavy/medium appliances suggested by ML when residual supports them
    residual = target_residual
    for spec in ranked:
        aid = spec["id"]
        rated = float(ratings.get(aid, spec["typical_kw"]))
        qty = max(1, int(qtys.get(aid, spec.get("default_quantity", 1))))
        score = ml_scores.get(aid, 0.0)

        # Skip if residual is smaller than 65% of a single unit
        if residual < rated * 0.65:
            continue

        # Desired units from ML ratio
        desired = int(round(score * qty))
        if desired == 0 and score >= 0.18 and residual >= rated * 0.85:
            desired = 1
        if desired == 0:
            continue

        max_fit = int(math.floor((residual + rated * 0.20) / rated))
        chosen = max(0, min(qty, desired, max_fit))
        if chosen > 0:
            pred_counts[aid] = chosen
            pred_conf[aid] = round(min(0.95, 0.62 + score * 0.32), 3)
            residual = max(0.0, residual - chosen * rated)

    # Second pass: greedy power-balance fill for any remaining unexplained kW
    # Sort descending by rated kW so larger appliances explain large residuals,
    # and fans/lights explain small residuals (0.02 - 0.30 kW).
    if residual >= 0.015:
        for spec in sorted(controllable, key=lambda s: float(ratings.get(s["id"], s["typical_kw"])), reverse=True):
            aid = spec["id"]
            rated = float(ratings.get(aid, spec["typical_kw"]))
            qty = max(1, int(qtys.get(aid, spec.get("default_quantity", 1))))
            avail = qty - pred_counts[aid]
            if avail <= 0 or residual < rated * 0.72:
                continue
            add_units = min(avail, int(math.floor((residual + rated * 0.15) / rated)))
            if add_units > 0:
                pred_counts[aid] += add_units
                score = ml_scores.get(aid, 0.2)
                pred_conf[aid] = round(max(0.56, min(0.88, 0.58 + score * 0.25)), 3)
                residual = max(0.0, residual - add_units * rated)

    return {
        "method": ml_method,
        "predicted_counts": pred_counts,
        "predicted_confidence": pred_conf,
        "ml_raw_scores": {k: round(v, 3) for k, v in ml_scores.items()},
        "unexplained_kw": round(residual, 3),
    }
