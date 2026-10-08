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
    """Retrieve 24-hour historical actual vs expected demand series."""
    sparkline = [
        {"hour": "00:00", "actual": 5200, "expected": 5150},
        {"hour": "02:00", "actual": 4950, "expected": 4900},
        {"hour": "04:00", "actual": 4800, "expected": 4820},
        {"hour": "06:00", "actual": 5400, "expected": 5350},
        {"hour": "08:00", "actual": 6300, "expected": 6200},
        {"hour": "10:00", "actual": 6720, "expected": 6580},
        {"hour": "12:00", "actual": 6980, "expected": 6750},
        {"hour": "14:00", "actual": 7420, "expected": 6850, "isAnomaly": True},
        {"hour": "16:00", "actual": 7650, "expected": 7100},
        {"hour": "18:00", "actual": 8020, "expected": 7480},
        {"hour": "19:00", "actual": 8110, "expected": 7550, "isAnomaly": True},
        {"hour": "20:00", "actual": 7890, "expected": 7400},
        {"hour": "22:00", "actual": 6850, "expected": 6700},
        {"hour": "23:00", "actual": 6100, "expected": 6050},
    ]
    return {"points": sparkline}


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
