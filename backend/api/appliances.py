"""FastAPI router for Dual-Mode Appliance State, Temporal NILM & Developer Simulation."""

from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any, Dict, Literal, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from services.appliance_state_service import (
    configure_appliance,
    generate_synthetic_telemetry,
    get_appliance_states,
    get_telemetry_history,
    randomize_appliances,
    toggle_appliance_state,
)
from services.personalisation.appliance_nilm import infer_temporal_appliance_states
from services.quest_validation_service import (
    evaluate_quest_claim,
    submit_quest_claim,
)

router = APIRouter(prefix="/api/appliances", tags=["Appliances & NILM Telemetry"])


class DevToggleRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    appliance_id: str = Field(...)
    target_state: Literal["ON", "OFF"] = Field(...)
    power_kw: Optional[float] = Field(default=None, ge=0.0, le=20.0)
    active_count: Optional[int] = Field(default=None, ge=0, le=50)


class DevConfigureRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    appliance_id: str = Field(...)
    rated_kw: Optional[float] = Field(default=None, ge=0.01, le=20.0)
    default_state: Optional[Literal["ON", "OFF"]] = Field(default=None)
    has_smart_plug: Optional[bool] = Field(default=None)
    quantity: Optional[int] = Field(default=None, ge=1, le=50)
    is_blocked: Optional[bool] = Field(default=None)


class DevRandomizeRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    scenario: Literal["realistic", "morning", "afternoon", "evening_peak", "night", "all_off"] = Field(
        default="realistic"
    )


class DevTelemetryRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    aggregate_kw: Optional[float] = Field(default=None, ge=0.0, le=30.0)
    baseline_kw: float = Field(default=0.85, ge=0.05, le=20.0)
    noise_kw: float = Field(default=0.0, ge=-2.0, le=2.0)


class DevSimulateQuestRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    quest_id: str = Field(default="ac_shutdown")
    scenario: Literal["verified", "rejected", "inconclusive"] = Field(default="verified")
    override_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


@router.get("/state")
def get_appliances_state_endpoint(
    household_id: str = Query("HH-001"),
    meter_id: str = Query("MTR-001"),
    mode: Literal["normal", "developer"] = Query("normal"),
    db: Session = Depends(get_db),
):
    """Shared appliance-state view for Normal Mode (inferred/observed) and Developer Mode."""
    return get_appliance_states(db, household_id=household_id, meter_id=meter_id, mode=mode)


@router.get("/nilm/temporal")
def get_temporal_nilm_endpoint(
    household_id: str = Query("HH-001"),
    meter_id: str = Query("MTR-001"),
    limit: int = Query(60, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Inspect temporal NILM predictions, confidence scores, and detected transitions."""
    samples = get_telemetry_history(db, household_id=household_id, limit=limit)
    sample_dicts = [
        {
            "timestamp": s.timestamp.isoformat(),
            "aggregate_kw": s.aggregate_kw,
            "baseline_kw": s.baseline_kw,
            "source_mode": s.source_mode,
        }
        for s in samples
    ]
    return infer_temporal_appliance_states(household_id=household_id, telemetry_samples=sample_dicts)


@router.post("/dev/toggle")
def dev_toggle_appliance_endpoint(
    payload: DevToggleRequest,
    db: Session = Depends(get_db),
):
    """Developer Mode: manually switch an appliance ON/OFF or set active unit count and emit synthetic telemetry."""
    try:
        return toggle_appliance_state(
            db=db,
            household_id=payload.household_id,
            appliance_id=payload.appliance_id,
            target_state=payload.target_state,
            meter_id=payload.meter_id,
            power_kw=payload.power_kw,
            active_count=payload.active_count,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/dev/configure")
def dev_configure_appliance_endpoint(
    payload: DevConfigureRequest,
    db: Session = Depends(get_db),
):
    """Developer Mode: configure rated wattage, quantity, block flag, default state, or smart plug presence."""
    try:
        return configure_appliance(
            db=db,
            household_id=payload.household_id,
            appliance_id=payload.appliance_id,
            rated_kw=payload.rated_kw,
            default_state=payload.default_state,
            has_smart_plug=payload.has_smart_plug,
            quantity=payload.quantity,
            is_blocked=payload.is_blocked,
            meter_id=payload.meter_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/dev/randomize")
def dev_randomize_appliances_endpoint(
    payload: DevRandomizeRequest,
    db: Session = Depends(get_db),
):
    """Developer Mode: randomize appliance states/counts (respecting is_blocked) and emit telemetry."""
    return randomize_appliances(
        db=db,
        household_id=payload.household_id,
        meter_id=payload.meter_id,
        scenario=payload.scenario,
    )


@router.post("/dev/telemetry")
def dev_generate_telemetry_endpoint(
    payload: DevTelemetryRequest,
    db: Session = Depends(get_db),
):
    """Developer Mode: generate synthetic telemetry sample and return updated NILM view."""
    return generate_synthetic_telemetry(
        db=db,
        household_id=payload.household_id,
        meter_id=payload.meter_id,
        aggregate_kw=payload.aggregate_kw,
        baseline_kw=payload.baseline_kw,
        noise_kw=payload.noise_kw,
    )


@router.post("/dev/simulate-quest")
def dev_simulate_quest_scenario(
    payload: DevSimulateQuestRequest,
    db: Session = Depends(get_db),
):
    """Developer Mode: simulate a full verified / rejected / inconclusive quest scenario and inspect evidence."""
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    qid = payload.quest_id
    target_app = "water_heater" if qid == "geyser_shutdown" else ("washing_machine" if qid == "off_peak_usage" else "air_conditioner")

    if payload.scenario == "verified":
        if qid in ("ac_shutdown", "geyser_shutdown"):
            toggle_appliance_state(db, payload.household_id, target_app, "ON", payload.meter_id, timestamp=now - timedelta(minutes=25))
            toggle_appliance_state(db, payload.household_id, target_app, "OFF", payload.meter_id, timestamp=now - timedelta(minutes=15))
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, timestamp=now - timedelta(minutes=2))
        elif qid == "consumption_reduction":
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, aggregate_kw=0.35, baseline_kw=1.20, timestamp=now - timedelta(minutes=15))
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, aggregate_kw=0.32, baseline_kw=1.20, timestamp=now - timedelta(minutes=2))
        else:  # off_peak_usage
            solar_t1 = now.replace(hour=13, minute=10)
            solar_t2 = now.replace(hour=13, minute=25)
            toggle_appliance_state(db, payload.household_id, target_app, "ON", payload.meter_id, timestamp=solar_t1)
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, timestamp=solar_t2)
    elif payload.scenario == "rejected":
        if qid in ("ac_shutdown", "geyser_shutdown"):
            toggle_appliance_state(db, payload.household_id, target_app, "ON", payload.meter_id, timestamp=now - timedelta(minutes=15))
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, timestamp=now - timedelta(minutes=2))
        elif qid == "consumption_reduction":
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, aggregate_kw=1.50, baseline_kw=1.00, timestamp=now - timedelta(minutes=10))
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, aggregate_kw=1.45, baseline_kw=1.00, timestamp=now - timedelta(minutes=2))
        else:
            peak_t1 = now.replace(hour=19, minute=10)
            toggle_appliance_state(db, payload.household_id, target_app, "ON", payload.meter_id, timestamp=peak_t1)
            generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, timestamp=now.replace(hour=19, minute=20))
    else:
        # Inconclusive: inject low-confidence / ambiguous residual or low override confidence
        generate_synthetic_telemetry(db, payload.household_id, payload.meter_id, aggregate_kw=0.95, baseline_kw=0.85, timestamp=now - timedelta(minutes=5))

    claim = submit_quest_claim(
        db=db,
        household_id=payload.household_id,
        meter_id=payload.meter_id,
        quest_id=qid,
        appliance_id=target_app if qid != "consumption_reduction" else None,
    )
    eff_conf = payload.override_confidence if payload.override_confidence is not None else (0.35 if payload.scenario == "inconclusive" else None)
    evaluated = evaluate_quest_claim(db, claim_id=claim["claim_id"], override_confidence=eff_conf)
    return {
        "scenario": payload.scenario,
        "claim": evaluated,
        "appliances_state": get_appliance_states(db, payload.household_id, payload.meter_id, mode="developer"),
    }
