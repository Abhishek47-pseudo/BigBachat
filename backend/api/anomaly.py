from fastapi import APIRouter
from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from services.anomaly_detection import explain_anomaly_rca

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


@router.get("/anomalies")
def get_anomalies_list():
    """List detected telemetry anomalies with statistical parameters."""
    return [
        {
            "id": "anom-1",
            "date": "20 Sep",
            "time": "14:30",
            "fullTimestamp": "20 Sep 2026, 14:30",
            "actualDemand": 7420,
            "expectedDemand": 6850,
            "deviationPercent": 8.3,
            "severity": "High",
            "score": 0.88,
            "reviewed": False,
            "dayOfWeek": "Sunday",
            "rollingMean": 6820,
            "rollingStd": 140,
            "zScore": 4.28,
            "explanationQuery": "Why was demand high today at 14:30 (7,420 MW vs 6,850 MW)?",
        },
        {
            "id": "anom-2",
            "date": "20 Sep",
            "time": "18:45",
            "fullTimestamp": "20 Sep 2026, 18:45",
            "actualDemand": 8110,
            "expectedDemand": 7550,
            "deviationPercent": 7.4,
            "severity": "High",
            "score": 0.82,
            "reviewed": False,
            "dayOfWeek": "Sunday",
            "rollingMean": 7490,
            "rollingStd": 150,
            "zScore": 4.13,
            "explanationQuery": "Explain evening peak anomaly on 20 Sep at 18:45 when demand reached 8,110 MW",
        },
        {
            "id": "anom-3",
            "date": "19 Sep",
            "time": "15:15",
            "fullTimestamp": "19 Sep 2026, 15:15",
            "actualDemand": 7050,
            "expectedDemand": 6780,
            "deviationPercent": 4.0,
            "severity": "Medium",
            "score": 0.54,
            "reviewed": True,
            "dayOfWeek": "Saturday",
            "rollingMean": 6750,
            "rollingStd": 130,
            "zScore": 2.31,
            "explanationQuery": "What caused the moderate deviation on 19 Sep at 15:15?",
        },
    ]


@router.post("/ai/explain-anomaly")
def explain_anomaly_endpoint(payload: ExplainAnomalyRequest):
    """Execute Root Cause Analysis (RCA) on an anomaly using Groq."""
    return explain_anomaly_rca(payload.model_dump())
