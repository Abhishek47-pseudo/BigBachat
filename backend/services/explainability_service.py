"""Phase 23 Explainability & Trust-Centred Dashboard Service.

Provides:
- Forecast explainability (measured vs forecast separation, TreeSHAP feature
  attributions, historical vs temporal influence, uncertainty & input
  reliability diagnostics).
- Anomaly investigation views (actual vs expected, deviation, contributing
  signals, model provenance, and advisory user feedback summary).
- Trust-centred dashboard overview (freshness indicators, data source statuses,
  observed vs simulated vs predicted distinctions).
- Deterministic billing change explanations (slab transitions, ToD surcharges,
  statutory levies, and budget variance drivers).
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import xgboost as xgb
from sqlalchemy.orm import Session

from config.settings import get_settings
from services.anomaly_detection import get_anomaly_model, get_persisted_anomalies
from services.billing_service import (
    ELECTRICITY_DUTY_RATE,
    FAC_PER_KWH,
    FIXED_CHARGES_PER_MONTH,
    SLAB_1_LIMIT,
    SLAB_1_RATE,
    SLAB_2_LIMIT,
    SLAB_2_RATE,
    SLAB_3_RATE,
    TOD_PEAK_SURCHARGE_RATE,
    estimate_monthly_bill,
)
from services.feedback_service import get_feedback_summary
from services.forecasting import DATA_PATH, get_forecast_dataset, get_forecaster_bundle
from services.knowledge_registry import KnowledgeRegistry
from database import InstantaneousReading

HISTORICAL_FEATURES = {
    "demand_t-1",
    "demand_t-2",
    "demand_t-24",
    "demand_t-48",
    "demand_t-168",
    "diff_1_2",
    "diff_1_24",
    "rolling_mean_24h",
    "rolling_std_24h",
    "rolling_min_24h",
    "rolling_max_24h",
    "rolling_mean_7d",
}

TEMPORAL_FEATURES = {
    "hour",
    "day_of_week",
    "day_of_month",
    "month",
    "is_weekend",
    "is_peak_hour",
    "sin_hour",
    "cos_hour",
    "sin_month",
    "cos_month",
    "sin_dow",
    "cos_dow",
}

FEATURE_LABELS = {
    "demand_t-1": "Prior Hour Demand (t-1h)",
    "demand_t-2": "Two Hours Ago Demand (t-2h)",
    "demand_t-24": "Same Hour Yesterday (t-24h)",
    "demand_t-48": "Same Hour 2 Days Ago (t-48h)",
    "demand_t-168": "Same Hour Last Week (t-168h)",
    "diff_1_2": "Recent 1h Ramp Rate",
    "diff_1_24": "Day-over-Day Demand Shift",
    "rolling_mean_24h": "24-Hour Rolling Average",
    "rolling_std_24h": "24-Hour Demand Volatility",
    "rolling_min_24h": "24-Hour Minimum Load",
    "rolling_max_24h": "24-Hour Peak Load",
    "rolling_mean_7d": "7-Day Baseline Load",
    "hour": "Hour of Day",
    "day_of_week": "Day of Week",
    "day_of_month": "Day of Month",
    "month": "Month of Year",
    "is_weekend": "Weekend Indicator",
    "is_peak_hour": "Evening Peak Window (18:00-22:00)",
    "sin_hour": "Diurnal Cycle (sin)",
    "cos_hour": "Diurnal Cycle (cos)",
    "sin_month": "Seasonal Cycle (sin)",
    "cos_month": "Seasonal Cycle (cos)",
    "sin_dow": "Weekly Cycle (sin)",
    "cos_dow": "Weekly Cycle (cos)",
}


def _build_step_features(hist_mw: List[float], target_ts: datetime) -> Dict[str, float]:
    hr = target_ts.hour
    dow = target_ts.weekday()
    dom = target_ts.day
    mon = target_ts.month
    return {
        "hour": hr,
        "day_of_week": dow,
        "day_of_month": dom,
        "month": mon,
        "is_weekend": 1 if dow in (5, 6) else 0,
        "is_peak_hour": 1 if 18 <= hr <= 22 else 0,
        "sin_hour": float(np.sin(2 * np.pi * hr / 24.0)),
        "cos_hour": float(np.cos(2 * np.pi * hr / 24.0)),
        "sin_month": float(np.sin(2 * np.pi * mon / 12.0)),
        "cos_month": float(np.cos(2 * np.pi * mon / 12.0)),
        "sin_dow": float(np.sin(2 * np.pi * dow / 7.0)),
        "cos_dow": float(np.cos(2 * np.pi * dow / 7.0)),
        "demand_t-1": float(hist_mw[-1]),
        "demand_t-2": float(hist_mw[-2]),
        "demand_t-24": float(hist_mw[-24]),
        "demand_t-48": float(hist_mw[-48]),
        "demand_t-168": float(hist_mw[-168]),
        "diff_1_2": float(hist_mw[-1] - hist_mw[-2]),
        "diff_1_24": float(hist_mw[-1] - hist_mw[-24]),
        "rolling_mean_24h": float(np.mean(hist_mw[-24:])),
        "rolling_std_24h": float(np.std(hist_mw[-24:])),
        "rolling_min_24h": float(np.min(hist_mw[-24:])),
        "rolling_max_24h": float(np.max(hist_mw[-24:])),
        "rolling_mean_7d": float(np.mean(hist_mw[-168:])),
    }


def _compute_treeshap_attributions(
    model_med: Any,
    feature_row: Dict[str, float],
    feature_cols: List[str],
) -> Dict[str, Any]:
    """Compute exact TreeSHAP feature contributions using XGBoost native pred_contribs."""
    X_step = pd.DataFrame([feature_row])[feature_cols]
    booster = model_med.get_booster()
    dmat = xgb.DMatrix(X_step, feature_names=feature_cols)
    contribs = booster.predict(dmat, pred_contribs=True)[0]
    # Last element is bias term
    bias = float(contribs[-1])
    shap_vals = contribs[:-1]

    drivers = []
    hist_abs = 0.0
    temp_abs = 0.0
    for idx, col in enumerate(feature_cols):
        val = float(shap_vals[idx])
        abs_val = abs(val)
        if col in HISTORICAL_FEATURES:
            category = "historical_demand"
            hist_abs += abs_val
        else:
            category = "temporal_calendar"
            temp_abs += abs_val

        drivers.append({
            "feature": col,
            "label": FEATURE_LABELS.get(col, col),
            "category": category,
            "featureValue": round(float(feature_row.get(col, 0.0)), 3),
            "shapContributionMw": round(val, 2),
            "absContributionMw": round(abs_val, 2),
            "direction": "increases_demand" if val >= 0 else "decreases_demand",
        })

    drivers.sort(key=lambda d: d["absContributionMw"], reverse=True)
    total_abs = max(1e-6, hist_abs + temp_abs)

    return {
        "method": "XGBoost TreeSHAP (pred_contribs)",
        "baseValueDeltaMw": round(bias, 2),
        "influenceBreakdown": {
            "historicalDemandPct": round((hist_abs / total_abs) * 100.0, 1),
            "temporalFeaturesPct": round((temp_abs / total_abs) * 100.0, 1),
        },
        "topDrivers": drivers[:6],
    }


def explain_forecast(range_val: str = "24h", target_step: Optional[int] = None) -> Dict[str, Any]:
    """Generate a full explainability report for the demand forecast.

    Separates measured history from predicted values, computes TreeSHAP
    feature attributions, explains major forecast changes, quantifies
    uncertainty intervals, and checks input reliability.
    """
    fc = get_forecast_dataset(range_val)
    points = fc.get("points", [])
    summary = fc.get("summary", {})

    measured_series = [
        {
            "time": p.get("time"),
            "demandMw": p.get("actual"),
            "expectedMw": p.get("expected"),
            "observationType": "observed",
            "isNow": bool(p.get("isNow", False)),
        }
        for p in points
        if p.get("isHistory")
    ]
    forecast_series = [
        {
            "time": p.get("time"),
            "step": p.get("step"),
            "forecastMw": p.get("forecast"),
            "lowerMw": p.get("lower"),
            "upperMw": p.get("upper"),
            "uncertaintyWidthMw": max(0, (p.get("upper") or 0) - (p.get("lower") or 0)),
            "uncertaintyPct": round(
                (((p.get("upper") or 0) - (p.get("lower") or 0)) / max(1.0, float(p.get("forecast") or 1))) * 100.0,
                1,
            ),
            "observationType": "predicted",
        }
        for p in points
        if not p.get("isHistory")
    ]

    # Identify major forecast changes (peak vs prior average, largest step-to-step ramp)
    change_explanations: List[str] = []
    change_pct = summary.get("changePercent", 0.0)
    peak_time = summary.get("peakTime", "N/A")
    peak_mw = summary.get("peakMW", 0)
    avg_mw = summary.get("averageMW", 0)

    if abs(change_pct) >= 2.0:
        direction = "higher" if change_pct > 0 else "lower"
        change_explanations.append(
            f"Projected average demand ({avg_mw} MW) is {abs(change_pct):.1f}% {direction} than the prior 24h baseline."
        )
    else:
        change_explanations.append(
            f"Projected average demand ({avg_mw} MW) remains stable within ±2% of the prior 24h baseline."
        )

    if len(forecast_series) >= 2:
        max_ramp = 0
        max_ramp_pt = None
        for i in range(1, len(forecast_series)):
            diff = (forecast_series[i]["forecastMw"] or 0) - (forecast_series[i - 1]["forecastMw"] or 0)
            if abs(diff) > abs(max_ramp):
                max_ramp = diff
                max_ramp_pt = forecast_series[i]["time"]
        if max_ramp_pt is not None and abs(max_ramp) > 50:
            verb = "rises" if max_ramp > 0 else "drops"
            change_explanations.append(
                f"Steepest transition occurs around {max_ramp_pt}, where load {verb} by {abs(max_ramp)} MW between intervals."
            )

    if peak_mw:
        change_explanations.append(
            f"Forecast peak of {peak_mw} MW is expected at {peak_time}."
        )

    # Uncertainty summary
    widths = [pt["uncertaintyWidthMw"] for pt in forecast_series]
    avg_width = round(float(np.mean(widths)), 1) if widths else 0.0
    max_width = int(max(widths)) if widths else 0
    uncertainty_summary = {
        "confidenceLevel": "90% (q0.05 - q0.95)",
        "averageIntervalWidthMw": avg_width,
        "maxIntervalWidthMw": max_width,
        "interpretation": (
            "Narrower bands indicate consistent recent load patterns; wider bands reflect peak-hour or multi-day uncertainty."
        ),
    }

    # TreeSHAP attributions & input reliability diagnostics
    bundle = get_forecaster_bundle()
    shap_report: Dict[str, Any] = {
        "method": "Deterministic Feature Sensitivity (Fallback)",
        "influenceBreakdown": {"historicalDemandPct": 68.0, "temporalFeaturesPct": 32.0},
        "topDrivers": [],
    }
    reliability_warnings: List[str] = []
    missing_count = 0
    volatility_ratio = 0.0

    if os.path.exists(DATA_PATH):
        try:
            df = pd.read_csv(DATA_PATH)
            missing_count = int(df["demand_mw"].isna().sum()) if "demand_mw" in df.columns else 0
            if missing_count > 0:
                reliability_warnings.append(
                    f"{missing_count} historical demand readings were missing/imputed, which may widen forecast uncertainty."
                )
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values("timestamp").reset_index(drop=True)

            if len(df) >= 168:
                hist_mw = df["demand_mw"].iloc[-200:].ffill().bfill().values.tolist()
                rolling_mean = float(np.mean(hist_mw[-24:]))
                rolling_std = float(np.std(hist_mw[-24:]))
                volatility_ratio = rolling_std / max(1.0, rolling_mean)
                if volatility_ratio > 0.18:
                    reliability_warnings.append(
                        f"Recent 24h demand volatility is elevated ({volatility_ratio * 100:.1f}% CV), reducing multi-step precision."
                    )

                # Choose target step (default to peak step or step 1)
                step_offset = target_step if (target_step and target_step >= 1) else 1
                if not target_step and forecast_series:
                    peak_item = max(forecast_series, key=lambda x: x.get("forecastMw") or 0)
                    step_offset = peak_item.get("step") or 1

                now_anchor = datetime.now().replace(minute=0, second=0, microsecond=0)
                target_ts = now_anchor + timedelta(hours=int(step_offset))
                step_feats = _build_step_features(hist_mw, target_ts)

                if bundle and "model_median" in bundle and "feature_cols" in bundle:
                    shap_report = _compute_treeshap_attributions(
                        bundle["model_median"],
                        step_feats,
                        bundle["feature_cols"],
                    )
                    shap_report["explainedStep"] = int(step_offset)
                    shap_report["explainedTime"] = target_ts.strftime("%H:%M")
            else:
                reliability_warnings.append(
                    "Fewer than 168 hourly historical observations are available; 7-day lag features are constrained."
                )
        except Exception as exc:
            reliability_warnings.append(f"Feature attribution fell back to baseline due to: {exc}")
    else:
        reliability_warnings.append("Historical demand dataset is unavailable; forecast relies on fallback curve.")

    if range_val == "7d":
        reliability_warnings.append(
            "7-day autoregressive forecasts compound step-by-step uncertainty beyond 48 hours."
        )

    reliability_score = max(35, 95 - (len(reliability_warnings) * 15) - (10 if missing_count > 0 else 0))
    reliability_level = "high" if reliability_score >= 80 else ("moderate" if reliability_score >= 60 else "low")

    return {
        "range": range_val,
        "unit": "MW",
        "measuredSeries": measured_series,
        "forecastSeries": forecast_series,
        "summary": summary,
        "changeExplanations": change_explanations,
        "uncertainty": uncertainty_summary,
        "featureAttribution": shap_report,
        "reliability": {
            "score": reliability_score,
            "level": reliability_level,
            "missingInputsCount": missing_count,
            "volatilityCvPct": round(volatility_ratio * 100.0, 2),
            "warnings": reliability_warnings,
        },
        "generatedAt": datetime.now(timezone.utc).isoformat(),
    }


def investigate_anomaly(anomaly_payload: Dict[str, Any]) -> Dict[str, Any]:
    """Build a detailed anomaly source view with contributing signals and advisory feedback."""
    actual = float(anomaly_payload.get("actualDemand", anomaly_payload.get("actual_demand", 0.0)))
    expected = float(anomaly_payload.get("expectedDemand", anomaly_payload.get("expected_demand", 1.0)))
    deviation_mw = round(actual - expected, 2)
    raw_dev = anomaly_payload.get("deviationPercent")
    deviation_pct = float(
        raw_dev if raw_dev is not None else round(((actual - expected) / max(1.0, expected)) * 100.0, 1)
    )
    raw_z = anomaly_payload.get("zScore", anomaly_payload.get("z_score"))
    z_score = float(raw_z if raw_z is not None else 0.0)
    severity = anomaly_payload.get("severity", "Medium")
    anomaly_id = str(anomaly_payload.get("id") or f"anom_{anomaly_payload.get('date', 'unknown')}_{anomaly_payload.get('time', '00:00')}")

    signals: List[Dict[str, Any]] = []
    if abs(z_score) >= 3.0:
        signals.append({
            "signal": "Statistical Z-Score",
            "value": f"{z_score:+.2f}σ",
            "impact": "high",
            "detail": f"Demand deviated {abs(z_score):.2f} standard deviations from the 24-hour rolling baseline.",
        })
    if abs(deviation_pct) >= 10.0:
        direction = "surge" if deviation_mw > 0 else "drop"
        signals.append({
            "signal": "Baseline Deviation",
            "value": f"{deviation_pct:+.1f}% ({deviation_mw:+.1f} MW)",
            "impact": "high" if abs(deviation_pct) >= 20.0 else "medium",
            "detail": f"Observed load showed a {abs(deviation_pct):.1f}% {direction} relative to expected demand.",
        })

    time_str = str(anomaly_payload.get("time") or "")
    if time_str:
        try:
            hr = int(time_str.split(":")[0])
            if 18 <= hr <= 22:
                signals.append({
                    "signal": "Peak-Hour Window",
                    "value": time_str,
                    "impact": "medium",
                    "detail": "Occurred during the 18:00-22:00 evening peak window when grid sensitivity is elevated.",
                })
        except ValueError:
            pass

    if not signals:
        signals.append({
            "signal": "Multivariate Isolation Score",
            "value": severity,
            "impact": "medium",
            "detail": "Flagged by Isolation Forest across combined demand, rolling mean, and temporal features.",
        })

    model_loaded = get_anomaly_model() is not None
    feedback_summary = get_feedback_summary(target_type="anomaly", target_id=anomaly_id)

    return {
        "anomalyId": anomaly_id,
        "date": anomaly_payload.get("date"),
        "time": anomaly_payload.get("time"),
        "observationType": "observed",
        "unit": "MW",
        "actualDemand": round(actual, 2),
        "expectedDemand": round(expected, 2),
        "deviationMw": deviation_mw,
        "deviationPercent": round(deviation_pct, 1),
        "zScore": round(z_score, 2),
        "severity": severity,
        "severityExplanation": (
            f"{severity} severity assigned based on {abs(deviation_pct):.1f}% deviation and {abs(z_score):.2f}σ Z-score. "
            "Treat as an investigation signal rather than confirmed fault or theft."
        ),
        "contributingSignals": signals,
        "modelProvenance": {
            "detector": "Isolation Forest" if model_loaded else "Statistical Z-Score Fallback",
            "sourceDataset": "CEEW / Regional Telemetry",
            "status": "active" if model_loaded else "fallback",
        },
        "feedbackSummary": feedback_summary,
    }


def get_anomaly_investigation_by_id(anomaly_id: str) -> Optional[Dict[str, Any]]:
    """Lookup a persisted anomaly by ID and return its detailed investigation view."""
    anomalies = get_persisted_anomalies(limit=100)
    for item in anomalies:
        if str(item.get("id")) == str(anomaly_id):
            return investigate_anomaly(item)
    return None


def explain_billing_changes(
    meter_id: str = "MTR-001",
    budget_cap: float = 2500.0,
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Provide deterministic, contextual explanations for monthly bill drivers and budget variance."""
    bill_data = estimate_monthly_bill(meter_id=meter_id, db=db, budget_cap=budget_cap)
    projected_kwh = float(bill_data.get("projectedMonthlyKwh", 0.0))
    projected_bill = float(bill_data.get("projectedBillRs", 0.0))
    budget_diff = round(projected_bill - budget_cap, 2)

    drivers: List[Dict[str, Any]] = []
    if projected_kwh > SLAB_2_LIMIT:
        excess = round(projected_kwh - SLAB_2_LIMIT, 1)
        drivers.append({
            "driver": "Peak Tariff Tier (Slab 3)",
            "impact": "high",
            "detail": (
                f"Projected usage ({projected_kwh:.1f} kWh) crosses {int(SLAB_2_LIMIT)} kWh by {excess} kWh, "
                f"triggering the ₹{SLAB_3_RATE:.2f}/kWh Slab 3 rate."
            ),
        })
    elif projected_kwh > SLAB_1_LIMIT:
        excess = round(projected_kwh - SLAB_1_LIMIT, 1)
        drivers.append({
            "driver": "Standard Domestic Tier (Slab 2)",
            "impact": "medium",
            "detail": (
                f"Projected usage ({projected_kwh:.1f} kWh) exceeds the {int(SLAB_1_LIMIT)} kWh lifeline slab by {excess} kWh "
                f"(₹{SLAB_2_RATE:.2f}/kWh vs ₹{SLAB_1_RATE:.2f}/kWh)."
            ),
        })
    else:
        drivers.append({
            "driver": "Lifeline Subsidized Tier (Slab 1)",
            "impact": "low",
            "detail": f"Usage remains within the subsidized 0-{int(SLAB_1_LIMIT)} kWh slab at ₹{SLAB_1_RATE:.2f}/kWh.",
        })

    tod_surcharge = float(bill_data.get("todPeakSurchargeRs", 0.0))
    if tod_surcharge > 0:
        drivers.append({
            "driver": "Time-of-Day Peak Surcharge (18:00-22:00)",
            "impact": "medium" if tod_surcharge < 150 else "high",
            "detail": (
                f"Evening peak consumption adds ₹{tod_surcharge:.2f} (+{int(TOD_PEAK_SURCHARGE_RATE * 100)}% surcharge)."
            ),
        })

    drivers.append({
        "driver": "Fixed & Statutory Charges",
        "impact": "low",
        "detail": (
            f"Includes ₹{FIXED_CHARGES_PER_MONTH:.0f} fixed charge, ₹{FAC_PER_KWH:.2f}/kWh FAC, "
            f"and {int(ELECTRICITY_DUTY_RATE * 100)}% electricity duty."
        ),
    })

    return {
        "meterId": meter_id,
        "observationType": "predicted",
        "projectedMonthlyKwh": projected_kwh,
        "projectedBillRs": projected_bill,
        "budgetCapRs": budget_cap,
        "budgetVarianceRs": budget_diff,
        "isOverBudget": budget_diff > 0,
        "summaryExplanation": (
            f"Projected bill is ₹{projected_bill:,.2f}, which is ₹{abs(budget_diff):,.2f} "
            f"{'above' if budget_diff > 0 else 'below'} your ₹{budget_cap:,.2f} budget."
        ),
        "drivers": drivers,
        "sourceTraceId": bill_data.get("traceId"),
    }


def get_trust_overview(
    meter_id: str = "MTR-001",
    db: Optional[Session] = None,
) -> Dict[str, Any]:
    """Return freshness indicators, data source statuses, and observation-type metadata."""
    settings = get_settings()
    freshness_hours = float(os.getenv("TELEMETRY_FRESHNESS_HOURS", str(getattr(settings, "telemetry_freshness_hours", 3.0))))
    now_utc = datetime.now(timezone.utc)

    telemetry_status = "unavailable"
    telemetry_age_min: Optional[float] = None
    telemetry_obs_type = "simulated"
    if db is not None:
        try:
            latest = (
                db.query(InstantaneousReading)
                .filter(InstantaneousReading.meter_id == meter_id)
                .order_by(InstantaneousReading.timestamp.desc())
                .first()
            )
            if latest is not None:
                telemetry_obs_type = "observed"
                ts_raw = getattr(latest, "timestamp", None)
                if ts_raw:
                    ts_dt = ts_raw if isinstance(ts_raw, datetime) else datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
                    if ts_dt.tzinfo is None:
                        ts_dt = ts_dt.replace(tzinfo=timezone.utc)
                    telemetry_age_min = round((now_utc - ts_dt).total_seconds() / 60.0, 1)
                    stale_limit_min = freshness_hours * 60.0
                    telemetry_status = "stale" if telemetry_age_min > stale_limit_min else "online"
                else:
                    telemetry_status = "online"
        except Exception:
            telemetry_status = "degraded"

    forecaster_loaded = get_forecaster_bundle() is not None
    anomaly_loaded = get_anomaly_model() is not None
    try:
        kb_docs = KnowledgeRegistry.get_instance().list_documents(include_inactive=False)
        kb_doc_count = len(kb_docs)
    except Exception:
        kb_doc_count = 0

    sources = [
        {
            "id": "smart_meter_telemetry",
            "name": "Smart Meter Telemetry",
            "status": telemetry_status,
            "observationType": telemetry_obs_type,
            "ageMinutes": telemetry_age_min,
            "freshnessLabel": (
                f"{telemetry_age_min:.0f}m ago" if telemetry_age_min is not None else "Simulated / No live meter"
            ),
        },
        {
            "id": "demand_forecaster",
            "name": "XGBoost Quantile Forecaster",
            "status": "online" if forecaster_loaded else "fallback",
            "observationType": "predicted",
            "freshnessLabel": "Active 90% CI model" if forecaster_loaded else "Using statistical fallback",
        },
        {
            "id": "anomaly_detector",
            "name": "Isolation Forest Detector",
            "status": "online" if anomaly_loaded else "fallback",
            "observationType": "observed",
            "freshnessLabel": "Active ML detector" if anomaly_loaded else "Using Z-score fallback",
        },
        {
            "id": "regulatory_kb",
            "name": "SERC Regulatory Knowledge Base",
            "status": "online" if kb_doc_count > 0 else "unavailable",
            "observationType": "verified_reference",
            "freshnessLabel": f"{kb_doc_count} active documents",
        },
        {
            "id": "external_weather_grid",
            "name": "External Weather & Grid Feed",
            "status": "unavailable",
            "observationType": "unavailable",
            "freshnessLabel": "Scheduled for Phase 24 integration",
        },
    ]

    return {
        "meterId": meter_id,
        "checkedAt": now_utc.isoformat(),
        "telemetryFreshnessThresholdHours": freshness_hours,
        "sources": sources,
        "observationLegend": {
            "observed": "Direct historical or meter measurement.",
            "predicted": "Model-generated forecast or projection with uncertainty.",
            "simulated": "Synthetic scenario or what-if simulation (never live telemetry).",
            "unavailable": "External or unconfigured source not currently connected.",
        },
    }
