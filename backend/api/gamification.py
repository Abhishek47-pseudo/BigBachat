from fastapi import APIRouter, Depends, Query, HTTPException
from pydantic import BaseModel, Field
from typing import Any, Dict, Optional, List
from sqlalchemy.orm import Session
from database import User, get_db
from security.user_auth import get_current_user, verify_household_access, HouseholdRole
from services.journey_service import get_energy_journey, record_journey_event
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
    actionId: str = Field(..., description="ID of the eco-action logged")
    customNote: Optional[str] = Field(default=None, description="Optional note or reflection")


@router.get("/dashboard")
def get_gamification_dashboard(
    meter_id: str = Query("MTR-001", description="Smart Meter hardware ID"),
    db: Session = Depends(get_db),
):
    """
    Module 6 Core Deliverable:
    Comprehensive gamification profile including carbon footprint offset (CEA 0.82 kg CO2/kWh),
    unlocked eco-badges, neighborhood comparison rank, 7-day streak history, and daily quest.
    """
    return get_eco_gamification_profile(meter_id=meter_id, db=db)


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
def log_eco_action_endpoint(payload: LogActionRequest):
    """
    Records an eco-friendly consumer action (e.g., shifting laundry, setting AC to 24°C,
    unplugging vampire loads) to earn instant Eco-Points and advance daily streaks.
    """
    if not payload.actionId.strip():
        raise HTTPException(status_code=400, detail="Action ID cannot be empty.")

    return record_eco_action(
        meter_id=payload.meterId,
        action_id=payload.actionId,
        custom_note=payload.customNote,
    )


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
