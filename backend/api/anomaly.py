from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any, List, Union
from services.anomaly_detection import (
    explain_anomaly_rca,
    detect_anomalies,
    get_persisted_anomalies,
    get_anomaly_metrics,
)

router = APIRouter(prefix="/api", tags=["Anomalies"])


class ExplainAnomalyRequest(BaseModel):
    id: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    actualDemand: float
    expectedDemand: float
    deviationPercent: float
    severity: Optional[str] = "High"
    zScore: Optional[float] = 4.28
    rollingMean: Optional[float] = 6820
    rollingStd: Optional[float] = 140


class DetectAnomalyInput(BaseModel):
    demand_mw: float
    rolling_mean_24h: Optional[float] = None
    rolling_std_24h: Optional[float] = 150.0
    hour: Optional[int] = 12
    day_of_week: Optional[int] = 2


@router.get("/anomalies")
def get_anomalies_list(limit: int = 50):
    """
    List verified telemetry anomalies detected by the Isolation Forest model
    with timestamps, deviations, Z-scores, and severity tiers.
    """
    return get_persisted_anomalies(limit=limit)


@router.post("/anomalies/detect")
def detect_anomalies_endpoint(payload: Union[DetectAnomalyInput, List[DetectAnomalyInput]]):
    """
    Real-time Isolation Forest Anomaly Scoring.
    Accepts single or batched telemetry readings and returns continuous anomaly scores
    [0.0 to 1.0], anomaly flags, and severity categories.
    """
    if isinstance(payload, list):
        data = [item.model_dump() for item in payload]
    else:
        data = payload.model_dump()
    return detect_anomalies(data)


@router.get("/anomalies/metrics")
def get_anomaly_metrics_endpoint():
    """
    Retrieve Isolation Forest evaluation metrics (Precision, Recall, F1, 3-sigma concordance).
    """
    return get_anomaly_metrics()


@router.post("/ai/explain-anomaly")
def explain_anomaly_endpoint(payload: ExplainAnomalyRequest):
    """Execute Root Cause Analysis (RCA) on an anomaly using Groq."""
    return explain_anomaly_rca(payload.model_dump())
