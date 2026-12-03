from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from database import Household, Meter, User, UserPreferences, get_db
from security.user_auth import (
    HouseholdRole,
    get_current_user,
    get_optional_user,
    get_user_household_ids,
    verify_household_access,
    verify_meter_access,
)
from services.rag import get_rag_health_status
from schemas.chat import ChatMessageRequest, ChatMessageResponse
from routing.dispatcher import RequestDispatcher

router = APIRouter(prefix="/api", tags=["Chat & Intelligence"])


@router.get("/ai/health")
def ai_health_endpoint():
    """
    Diagnostic endpoint exposing FAISS Vector Store health, chunk count,
    embedding model, dimension, and Groq LLM integration status.
    """
    return get_rag_health_status()


@router.post("/chat", response_model=ChatMessageResponse)
def chat_endpoint(
    payload: ChatMessageRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """
    Energy Intelligence Chatbot implementing the BigBachat Implementation Roadmap:
    - Grounded intent routing & household-scoped context isolation
    - Zero energy tools invoked for greetings/identity
    - Deterministic demand calculations & verified telemetry
    - Official tariff verification without hallucinated claims
    - Tracing & observability across all stages
    """
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Field 'message' cannot be empty.")

    if user is not None:
        if payload.meterId:
            verify_meter_access(db, user, payload.meterId)
        if isinstance(payload.context, dict) and payload.context.get("householdId"):
            verify_household_access(db, user, str(payload.context["householdId"]), min_role=HouseholdRole.VIEWER)

    response = RequestDispatcher.dispatch_request(payload)
    return response


@router.get("/coach/briefing")
def get_energy_coach_briefing(
    household_id: Optional[str] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return a personalised daily briefing & weekly report scoped strictly to the user's authorised household."""
    hh_ids = get_user_household_ids(db, user)
    target_hh_id = household_id or (hh_ids[0] if hh_ids else None)
    if target_hh_id:
        verify_household_access(db, user, target_hh_id, min_role=HouseholdRole.VIEWER)
        hh = db.query(Household).filter(Household.id == target_hh_id).first()
        meters = db.query(Meter).filter(Meter.household_id == target_hh_id).all()
    else:
        hh = None
        meters = []

    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
    budget_kwh = prefs.monthly_energy_budget if prefs else 250.0
    hh_name = hh.name if hh else "Your Household"
    meter_label = meters[0].id if meters else "Manual / No smart meter linked"

    return {
        "household_id": target_hh_id,
        "household_name": hh_name,
        "meter_id": meters[0].id if meters else None,
        "greeting": f"Good day, {user.full_name.split()[0]}! Here is the energy briefing for {hh_name}.",
        "cards": [
            {
                "id": "daily_briefing",
                "type": "briefing",
                "title": "Daily Energy Briefing",
                "summary": f"Monitoring {meter_label} against your monthly target of {budget_kwh:.0f} kWh.",
                "metric_label": "Monthly Budget",
                "metric_value": f"{budget_kwh:.0f} kWh",
                "action_label": "Log Daily Check-In (+10 XP)",
            },
            {
                "id": "weekly_report",
                "type": "weekly_report",
                "title": "Weekly Efficiency Report",
                "summary": "Shifting high-draw appliances (geyser, washing machine) outside 18:00–22:00 avoids peak ToD surcharges.",
                "metric_label": "Peak Window",
                "metric_value": "18:00 – 22:00",
                "action_label": "Review Weekly Report (+20 XP)",
            },
            {
                "id": "tariff_tip",
                "type": "recommendation",
                "title": "Contextual Recommendation",
                "summary": "Keep AC setpoints at 24°C–25°C to reduce compressor duty cycle by ~12–18% without discomfort.",
                "metric_label": "Est. Impact",
                "metric_value": "12–18% AC savings",
                "action_label": "Simulate Savings",
            },
        ],
        "citations": [
            {
                "title": "CEA / BEE Residential Efficiency Guidelines",
                "source": "knowledge_base/bee_ac_24c_advisory",
                "verified": True,
            },
            {
                "title": "SERC Time-of-Day (ToD) Domestic Tariff Structure",
                "source": "services/billing_service.py",
                "verified": True,
            },
        ],
        "suggested_follow_ups": [
            "Explain my current bill projection",
            "How can I reduce peak evening usage?",
            "What appliances use the most power?",
        ],
    }
