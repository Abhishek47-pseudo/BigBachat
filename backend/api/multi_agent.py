from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session

from database import get_db, InstantaneousReading
from services.multi_agent import EnergySupervisorOrchestrator

router = APIRouter(prefix="/api/agents", tags=["Multi-Agent Operations"])


class MultiAgentChatRequest(BaseModel):
    message: str
    mode: Optional[str] = "auto"  # "auto" | "panel" | "agent_dispatcher" | "agent_tamper" | "agent_economist" | "agent_forecaster"
    meterId: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    history: Optional[List[Dict[str, str]]] = None


class CollaborativeRCARequest(BaseModel):
    actualDemand: float
    expectedDemand: float
    deviationPercent: float
    severity: Optional[str] = "High"
    zScore: Optional[float] = 4.28
    time: Optional[str] = "14:30"
    date: Optional[str] = "20 Sep"


class ForecastConsensusRequest(BaseModel):
    peakMW: float
    averageMW: float
    changePercent: float
    peakHour: Optional[str] = "19:00"
    range: Optional[str] = "24h"


@router.get("/registry")
def get_agents_registry():
    """
    Introspection endpoint returning all active autonomous specialist agents,
    their operational roles, focus domains, and assigned statutory codes.
    """
    orchestrator = EnergySupervisorOrchestrator.get_instance()
    return {
        "status": "OPERATIONAL",
        "total_agents": len(orchestrator.agents_map),
        "orchestrator": "EnergySupervisorOrchestrator",
        "agents": orchestrator.get_registry(),
    }


@router.post("/chat")
def multi_agent_chat_endpoint(payload: MultiAgentChatRequest, db: Session = Depends(get_db)):
    """
    Multi-Agent Collaborative Chat & Incident Deliberation.
    Orchestrates specialized agent deliberations (Grid Dispatcher, Revenue Investigator,
    Energy Economist, Forecasting Analyst) and outputs a synthesized consensus directive.
    """
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Field 'message' cannot be empty.")

    live_context = payload.context or {}
    if payload.meterId:
        try:
            last_reading = (
                db.query(InstantaneousReading)
                .filter(InstantaneousReading.meter_id == payload.meterId)
                .order_by(InstantaneousReading.timestamp.desc())
                .first()
            )
            if last_reading:
                live_context.update({
                    "meterId": payload.meterId,
                    "voltage": last_reading.voltage,
                    "powerFactor": last_reading.power_factor,
                    "activePowerKw": last_reading.active_power_kw,
                    "tamperDetected": last_reading.tamper_detected,
                })
        except Exception:
            pass

    orchestrator = EnergySupervisorOrchestrator.get_instance()
    consensus = orchestrator.execute_multi_agent_deliberation(
        query=payload.message,
        mode=payload.mode or "auto",
        context=live_context,
    )
    return consensus.model_dump()


@router.post("/collaborative-rca")
def collaborative_rca_endpoint(payload: CollaborativeRCARequest):
    """
    Execute multi-agent Root Cause Analysis (RCA) on a detected grid anomaly event.
    Combines Grid Dispatcher reserve checks, Tamper forensics, Economic exposure,
    and Forecaster confidence audits into a single consensus directive.
    """
    orchestrator = EnergySupervisorOrchestrator.get_instance()
    consensus = orchestrator.collaborative_anomaly_rca(payload.model_dump())
    return consensus.model_dump()


@router.post("/forecast-consensus")
def forecast_consensus_endpoint(payload: ForecastConsensusRequest):
    """
    Execute multi-agent collaborative peak forecasting evaluation.
    Fuses ML quantile boundaries with Dispatcher spinning reserves and
    Economist ToD tariff surcharge optimization.
    """
    orchestrator = EnergySupervisorOrchestrator.get_instance()
    consensus = orchestrator.collaborative_forecast_consensus(payload.model_dump())
    return consensus.model_dump()
