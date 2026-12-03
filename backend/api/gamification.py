from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional, List
from sqlalchemy.orm import Session
from database import User, QuestClaim, get_db
from security.user_auth import get_current_user, get_optional_user, verify_household_access, HouseholdRole
from services.journey_service import get_energy_journey, record_journey_event
from services.quest_validation_service import (
    list_quest_definitions,
    submit_quest_claim,
    evaluate_quest_claim,
    evaluate_quest_progress_and_auto_complete,
    serialize_claim,
    get_claim_history,
    get_audit_logs,
)
from services.gamification_service import (
    get_eco_gamification_profile,
    calculate_carbon_offset_metrics,
    evaluate_eco_badges,
    compute_neighborhood_benchmark,
    record_eco_action,
    ECO_BADGES_CATALOG,
    ECO_ACTION_OPTIONS,
    INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH,
    NEIGHBORHOOD_AVG_MONTHLY_KWH,
)

router = APIRouter(prefix="/api/gamification", tags=["Eco-Gamification & Carbon Offset (Module 6)"])


class LogActionRequest(BaseModel):
    meterId: str = Field(default="MTR-001", description="Smart Meter Hardware ID")
    householdId: str = Field(default="HH-001", description="Household ID")
    actionId: str = Field(..., description="ID of the eco-action logged")
    applianceId: Optional[str] = Field(default=None, description="Target appliance ID if applicable")
    idempotencyKey: Optional[str] = Field(default=None, description="Optional idempotency key to prevent duplicate claims")
    customNote: Optional[str] = Field(default=None, description="Optional note or reflection")


class QuestClaimRequest(BaseModel):
    household_id: str = Field(default="HH-001")
    meter_id: str = Field(default="MTR-001")
    quest_id: str = Field(...)
    action_id: Optional[str] = Field(default=None)
    appliance_id: Optional[str] = Field(default=None)
    idempotency_key: Optional[str] = Field(default=None)
    custom_note: Optional[str] = Field(default=None)
    window_minutes: Optional[int] = Field(default=None, ge=5, le=1440)


@router.get("/dashboard")
def get_gamification_dashboard(
    meter_id: str = Query("MTR-001", description="Smart Meter hardware ID"),
    household_id: str = Query("HH-001", description="Household ID"),
    include_llm_hints: bool = Query(True, description="Generate motivational LLM hints for active quests"),
    db: Session = Depends(get_db),
):
    """
    Module 6 Core Deliverable:
    Comprehensive gamification profile including carbon footprint offset (CEA 0.82 kg CO2/kWh),
    unlocked eco-badges, neighborhood comparison rank, 7-day streak history, and auto-tracked quests.
    """
    return get_eco_gamification_profile(
        meter_id=meter_id,
        db=db,
        household_id=household_id,
        include_llm_hints=include_llm_hints,
    )


@router.get("/carbon")
def get_carbon_footprint_metrics(
    consumed_kwh: float = Query(215.0, description="Monthly consumed or projected kWh"),
    baseline_kwh: float = Query(NEIGHBORHOOD_AVG_MONTHLY_KWH, description="Comparison baseline kWh"),
):
    """
    Computes greenhouse gas savings based on India Grid emission factor (0.82 kg CO2/kWh),
    trees planted equivalent, and EV kilometers equivalent.
    """
    return calculate_carbon_offset_metrics(
        consumed_kwh=consumed_kwh,
        baseline_kwh=baseline_kwh,
    )


@router.get("/badges")
def get_eco_badges_catalog(
    meter_id: str = Query("MTR-001", description="Smart Meter hardware ID"),
    projected_kwh: float = Query(215.0, description="Projected monthly consumption in kWh"),
    streak_days: int = Query(6, description="Current streak in days"),
    idle_watts: float = Query(128.0, description="Measured night-time idle base load in Watts"),
):
    """
    Retrieves full eco-badges catalog with real-time criteria evaluation
    (Peak Shifter, Green Champion, Vampire Hunter, Solar Synchronizer, Forest Guardian).
    """
    badges = evaluate_eco_badges(
        meter_id=meter_id,
        projected_month_kwh=projected_kwh,
        current_streak_days=streak_days,
        measured_idle_watts=idle_watts,
    )
    return {
        "meterId": meter_id,
        "totalBadges": len(badges),
        "unlockedBadges": sum(1 for b in badges if b["unlocked"]),
        "badges": badges,
    }


@router.get("/neighborhood")
def get_neighborhood_rank(
    projected_kwh: float = Query(215.0, description="Household projected consumption in kWh"),
    locality: str = Query("Mathura West", description="Neighborhood / Feeder Zone"),
):
    """
    Anonymous community benchmark comparing user energy usage against
    similar households and top 10% eco-leaders in the locality.
    """
    return compute_neighborhood_benchmark(
        projected_month_kwh=projected_kwh,
        locality=locality,
    )


@router.post("/log-action")
def log_eco_action_endpoint(
    payload: LogActionRequest,
    db: Session = Depends(get_db),
):
    """
    Submits an eco-friendly action as a PENDING quest claim.
    Does NOT immediately award points; rewards are granted only after evidence verification.
    """
    if not payload.actionId.strip():
        raise HTTPException(status_code=400, detail="Action ID cannot be empty.")

    return record_eco_action(
        meter_id=payload.meterId,
        action_id=payload.actionId,
        custom_note=payload.customNote,
        db=db,
        household_id=payload.householdId,
        appliance_id=payload.applianceId,
        idempotency_key=payload.idempotencyKey,
    )


@router.get("/quests")
def list_available_quests():
    """List configurable energy-saving quests with validation criteria and rewards."""
    return {"quests": list_quest_definitions()}


@router.get("/quests/progress")
def get_live_quest_progress(
    household_id: str = Query("HH-001"),
    meter_id: str = Query("MTR-001"),
    include_llm_hints: bool = Query(True),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Evaluate live quest progress, auto-complete met quests, and return motivational LLM hints."""
    return evaluate_quest_progress_and_auto_complete(
        db=db,
        household_id=household_id,
        meter_id=meter_id,
        user_id=user.id if user else None,
        include_llm_hints=include_llm_hints,
    )


@router.post("/claims")
def submit_claim_endpoint(
    payload: QuestClaimRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Submit a quest completion claim (starts as PENDING until validated)."""
    return submit_quest_claim(
        db=db,
        household_id=payload.household_id,
        meter_id=payload.meter_id,
        quest_id=payload.quest_id,
        action_id=payload.action_id,
        appliance_id=payload.appliance_id,
        user_id=user.id if user else None,
        idempotency_key=payload.idempotency_key,
        custom_note=payload.custom_note,
        window_minutes=payload.window_minutes,
    )


@router.get("/claims")
def list_claim_history_endpoint(
    household_id: str = Query("HH-001"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Retrieve quest claim validation history for a household."""
    claims = get_claim_history(db, household_id=household_id, limit=limit)
    return {"household_id": household_id, "count": len(claims), "claims": claims}


@router.get("/claims/{claim_id}")
def get_claim_status_endpoint(
    claim_id: str,
    db: Session = Depends(get_db),
):
    """Retrieve a specific quest claim status, validation result, and evidence."""
    claim = db.query(QuestClaim).filter(QuestClaim.id == claim_id).first()
    if not claim:
        raise HTTPException(status_code=404, detail="Quest claim not found.")
    return serialize_claim(claim)


@router.post("/claims/{claim_id}/evaluate")
def evaluate_claim_endpoint(
    claim_id: str,
    min_samples_required: int = Query(2, ge=1, le=10),
    db: Session = Depends(get_db),
):
    """Run evidence-based validation on a pending quest claim."""
    try:
        return evaluate_quest_claim(db, claim_id=claim_id, min_samples_required=min_samples_required)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/audit-logs")
def get_validation_audit_logs_endpoint(
    household_id: str = Query("HH-001"),
    claim_id: Optional[str] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """Retrieve auditable quest validation decision logs."""
    logs = get_audit_logs(db, household_id=household_id, claim_id=claim_id, limit=limit)
    return {"household_id": household_id, "count": len(logs), "logs": logs}


class JourneyEventRequest(BaseModel):
    event_type: str = Field(..., description="daily_checkin | weekly_report | challenge_complete | anomaly_investigate | verified_optimisation | monthly_goal")
    idempotency_key: Optional[str] = Field(default=None)
    household_id: Optional[str] = Field(default=None)
    metadata: Optional[Dict[str, Any]] = Field(default=None)


@router.get("/journey")
def get_user_energy_journey(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve persistent XP, level, daily streak, weekly calendar, challenges, and achievements."""
    return get_energy_journey(db, user)


@router.post("/journey/event")
def post_journey_event(
    payload: JourneyEventRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record a qualifying energy activity with backend idempotency to prevent duplicate XP."""
    if payload.household_id:
        verify_household_access(db, user, payload.household_id, min_role=HouseholdRole.MEMBER)
    return record_journey_event(
        db=db,
        user=user,
        event_type=payload.event_type,
        idempotency_key=payload.idempotency_key,
        household_id=payload.household_id,
        metadata=payload.metadata,
    )
