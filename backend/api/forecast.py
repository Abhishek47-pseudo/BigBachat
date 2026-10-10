from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from services.forecasting import (
    get_forecast_dataset,
    get_model_evaluation_metrics,
    generate_forecast_insights_ai,
)

router = APIRouter(prefix="/api", tags=["Forecasting"])


class ForecastInsightsRequest(BaseModel):
    range: Optional[str] = "24h"
    summary: Optional[Dict[str, Any]] = None
    points: Optional[List[Dict[str, Any]]] = None


@router.get("/demand/history")
def get_demand_history():
    """Retrieve 24-hour historical actual vs expected demand series dynamically."""
    try:
        fc_data = get_forecast_dataset("24h")
        points = fc_data.get("points", [])
        history_pts = [p for p in points if p.get("isHistory")]
        future_pts = [p for p in points if not p.get("isHistory")]
        if not history_pts:
            combined_pts = points[:12]
        else:
            combined_pts = history_pts + future_pts[:6]

        formatted = []
        for p in combined_pts:
            actual_val = p.get("actual", p.get("forecast", 6500))
            expected_val = p.get("expected", p.get("lower", actual_val))
            is_anomaly = abs(actual_val - expected_val) > (0.06 * max(1.0, expected_val))
            formatted.append({
                "hour": p.get("time", "12:00"),
                "actual": actual_val,
                "expected": expected_val,
                "isAnomaly": is_anomaly,
                "isNow": bool(p.get("isNow", False)),
            })
        return {"points": formatted}
    except Exception as e:
        print(f"[Demand History Error]: {e}")
        return {"points": []}


@router.get("/demand/forecast")
def get_demand_forecast(range: str = "24h"):
    """Retrieve demand forecast curves with 90% confidence bands."""
    return get_forecast_dataset(range)


@router.get("/demand/metrics")
def get_forecasting_metrics():
    """Retrieve model evaluation metrics comparing XGBoost with Naive and Seasonal baselines."""
    return get_model_evaluation_metrics()


@router.post("/ai/forecast-insights")
def get_ai_forecast_insights(payload: ForecastInsightsRequest):
    """Generate predictive risk insights and load shifting recommendations using Groq."""
    range_val = payload.range or "24h"
    summary = payload.summary or {
        "peakTime": "21:00",
        "peakMW": 8450,
        "averageMW": 7120,
        "changePercent": 3.4,
    }
    return generate_forecast_insights_ai(range_val, summary)
