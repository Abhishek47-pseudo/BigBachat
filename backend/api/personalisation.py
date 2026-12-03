"""FastAPI router for Phase 26: Personalised Energy Intelligence & Optimisation."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from config.settings import get_settings
from database import RecommendationLog, User, get_db
from security.user_auth import HouseholdRole, get_optional_user, verify_household_access

from schemas.personalisation import (
    OptimisationRequest,
    ProfileUpsertRequest,
    RealisedSavingsInput,
    RecommendationSimulationRequest,
)
from services.personalisation.appliance_nilm import (
    disaggregate_household_load,
    evaluate_nilm_approaches,
)
from services.personalisation.optimisation_engine import run_constrained_optimisation
from services.personalisation.profile_service import (
    compare_current_vs_baseline,
    delete_profile,
    get_or_create_profile,
    upsert_profile,
)
from services.personalisation.recommendation_engine import (
    generate_recommendations,
    get_savings_evaluation_summary,
    record_realised_savings,
    simulate_recommendations,
)

router = APIRouter(prefix="/api/personalisation", tags=["Personalised Energy Intelligence"])


def _enforce_household_scope(
    db: Session,
    user: Optional[User],
    household_id: str,
    min_role: HouseholdRole = HouseholdRole.VIEWER,
) -> None:
    cfg = get_settings()
    if user is not None:
        verify_household_access(db, user, household_id, min_role=min_role)
    elif cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
        raise HTTPException(status_code=401, detail="Authentication required.")


@router.get("/profile/{household_id}")
def get_household_profile(
    household_id: str = "HH-001",
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Get household consumption profile, baseline, targets, and privacy settings."""
    _enforce_household_scope(db, user, household_id)
    return get_or_create_profile(household_id)


@router.put("/profile")
def save_household_profile(
    payload: ProfileUpsertRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Create or update a household consumption profile, targets, and preferences."""
    _enforce_household_scope(db, user, payload.household_id, min_role=HouseholdRole.MEMBER)
    return upsert_profile(payload)


@router.delete("/profile/{household_id}")
def erase_household_profile(
    household_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Privacy-aware right-to-erasure for a household profile."""
    _enforce_household_scope(db, user, household_id, min_role=HouseholdRole.ADMIN)
    return delete_profile(household_id)


@router.post("/profile/{household_id}/compare")
def compare_household_usage(
    household_id: str,
    current_24h_kwh: Optional[List[float]] = Body(default=None, embed=True),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Compare current 24h usage against household baseline and monthly targets."""
    _enforce_household_scope(db, user, household_id)
    return compare_current_vs_baseline(household_id, current_24h_kwh=current_24h_kwh)


@router.post("/appliances/{household_id}/disaggregate")
def get_appliance_disaggregation(
    household_id: str,
    hourly_24h_kwh: Optional[List[float]] = Body(default=None, embed=True),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Run NILM appliance-level estimation (inferred, with uncertainty bounds)."""
    _enforce_household_scope(db, user, household_id)
    return disaggregate_household_load(household_id, hourly_24h_kwh=hourly_24h_kwh)


@router.get("/appliances/nilm-benchmark")
def get_nilm_benchmark():
    """Compare NILM disaggregation approaches (MAE, F1, explainability, cost)."""
    return {"approaches": evaluate_nilm_approaches()}


@router.get("/recommendations/{household_id}")
def list_recommendations(
    household_id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Generate prioritised, assumption-explicit energy recommendations."""
    _enforce_household_scope(db, user, household_id)
    recs = generate_recommendations(household_id)
    return {"household_id": household_id, "count": len(recs), "recommendations": recs}


@router.post("/recommendations/simulate")
def simulate_recommendation_plan(
    payload: RecommendationSimulationRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Simulate selected recommendations before taking action."""
    _enforce_household_scope(db, user, payload.household_id)
    return simulate_recommendations(payload)


@router.post("/savings/realised")
def log_realised_savings(
    payload: RealisedSavingsInput,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Record verified realised savings against estimated savings."""
    _enforce_household_scope(db, user, payload.household_id, min_role=HouseholdRole.MEMBER)
    return record_realised_savings(payload)


@router.get("/savings/evaluation")
def get_savings_evaluation(
    household_id: Optional[str] = Query(default=None),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Retrieve estimated vs realised savings evaluation metrics."""
    if household_id:
        _enforce_household_scope(db, user, household_id)
    elif user is not None:
        raise HTTPException(status_code=400, detail="household_id is required for authenticated users.")
    return get_savings_evaluation_summary(household_id=household_id)


@router.post("/optimise")
def optimise_household_schedule(
    payload: OptimisationRequest,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Run constrained MILP scheduling + solar/battery optimisation."""
    _enforce_household_scope(db, user, payload.household_id, min_role=HouseholdRole.MEMBER)
    return run_constrained_optimisation(payload)


class RecommendationActionRequest(BaseModel):
    recommendation_id: str = Field(..., min_length=1, max_length=120)
    title: str = Field(..., min_length=1, max_length=250)
    status: str = Field(..., description="issued | accepted | dismissed | completed")
    estimated_savings_inr: float = Field(default=0.0, ge=0)
    estimated_savings_kwh: float = Field(default=0.0, ge=0)
    observed_savings_inr: Optional[float] = Field(default=None, ge=0)
    observed_savings_kwh: Optional[float] = Field(default=None, ge=0)


@router.post("/recommendations/{household_id}/action")
def record_recommendation_action(
    household_id: str,
    payload: RecommendationActionRequest,
    user: User = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Persist recommendation lifecycle (issued, accepted, dismissed, completed) and savings evaluation."""
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    verify_household_access(db, user, household_id, min_role=HouseholdRole.MEMBER)
    status_norm = payload.status.strip().lower()
    if status_norm not in ("issued", "accepted", "dismissed", "completed"):
        raise HTTPException(status_code=422, detail="Invalid recommendation status.")

    existing = (
        db.query(RecommendationLog)
        .filter(
            RecommendationLog.household_id == household_id,
            RecommendationLog.recommendation_id == payload.recommendation_id,
        )
        .first()
    )
    now = datetime.utcnow()
    if existing:
        existing.status = status_norm
        if payload.observed_savings_inr is not None:
            existing.observed_savings_inr = payload.observed_savings_inr
            existing.evaluated_at = now
        if payload.observed_savings_kwh is not None:
            existing.observed_savings_kwh = payload.observed_savings_kwh
            existing.evaluated_at = now
        record = existing
    else:
        record = RecommendationLog(
            household_id=household_id,
            user_id=user.id,
            recommendation_id=payload.recommendation_id,
            title=payload.title,
            status=status_norm,
            estimated_savings_inr=payload.estimated_savings_inr,
            estimated_savings_kwh=payload.estimated_savings_kwh,
            observed_savings_inr=payload.observed_savings_inr,
            observed_savings_kwh=payload.observed_savings_kwh,
            evaluated_at=now if (payload.observed_savings_inr is not None or payload.observed_savings_kwh is not None) else None,
        )
        db.add(record)

    db.commit()
    db.refresh(record)
    return {
        "id": record.id,
        "household_id": record.household_id,
        "recommendation_id": record.recommendation_id,
        "title": record.title,
        "status": record.status,
        "estimated_savings_inr": record.estimated_savings_inr,
        "estimated_savings_kwh": record.estimated_savings_kwh,
        "verified_observed_savings_inr": record.observed_savings_inr,
        "verified_observed_savings_kwh": record.observed_savings_kwh,
        "evaluated_at": record.evaluated_at.isoformat() if record.evaluated_at else None,
        "created_at": record.created_at.isoformat(),
    }


@router.get("/recommendations/{household_id}/history")
def get_recommendation_history(
    household_id: str,
    user: User = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Return persisted recommendation evaluations, separating estimated from verified savings."""
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required.")
    verify_household_access(db, user, household_id, min_role=HouseholdRole.VIEWER)
    rows = (
        db.query(RecommendationLog)
        .filter(RecommendationLog.household_id == household_id)
        .order_by(RecommendationLog.created_at.desc())
        .all()
    )
    total_est_inr = round(sum(r.estimated_savings_inr for r in rows if r.status in ("accepted", "completed")), 2)
    total_verified_inr = round(sum(r.observed_savings_inr or 0.0 for r in rows if r.observed_savings_inr is not None), 2)
    return {
        "household_id": household_id,
        "total_estimated_savings_inr": total_est_inr,
        "total_verified_savings_inr": total_verified_inr,
        "items": [
            {
                "id": r.id,
                "recommendation_id": r.recommendation_id,
                "title": r.title,
                "status": r.status,
                "estimated_savings_inr": r.estimated_savings_inr,
                "estimated_savings_kwh": r.estimated_savings_kwh,
                "verified_observed_savings_inr": r.observed_savings_inr,
                "verified_observed_savings_kwh": r.observed_savings_kwh,
                "evaluated_at": r.evaluated_at.isoformat() if r.evaluated_at else None,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }
