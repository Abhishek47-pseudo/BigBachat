"""FastAPI router for Phase 26: Personalised Energy Intelligence & Optimisation."""

from __future__ import annotations

from typing import List, Optional
from fastapi import APIRouter, Body, Query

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


@router.get("/profile/{household_id}")
def get_household_profile(household_id: str = "HH-001"):
    """Get household consumption profile, baseline, targets, and privacy settings."""
    return get_or_create_profile(household_id)


@router.put("/profile")
def save_household_profile(payload: ProfileUpsertRequest):
    """Create or update a household consumption profile, targets, and preferences."""
    return upsert_profile(payload)


@router.delete("/profile/{household_id}")
def erase_household_profile(household_id: str):
    """Privacy-aware right-to-erasure for a household profile."""
    return delete_profile(household_id)


@router.post("/profile/{household_id}/compare")
def compare_household_usage(
    household_id: str,
    current_24h_kwh: Optional[List[float]] = Body(default=None, embed=True),
):
    """Compare current 24h usage against household baseline and monthly targets."""
    return compare_current_vs_baseline(household_id, current_24h_kwh=current_24h_kwh)


@router.post("/appliances/{household_id}/disaggregate")
def get_appliance_disaggregation(
    household_id: str,
    hourly_24h_kwh: Optional[List[float]] = Body(default=None, embed=True),
):
    """Run NILM appliance-level estimation (inferred, with uncertainty bounds)."""
    return disaggregate_household_load(household_id, hourly_24h_kwh=hourly_24h_kwh)


@router.get("/appliances/nilm-benchmark")
def get_nilm_benchmark():
    """Compare NILM disaggregation approaches (MAE, F1, explainability, cost)."""
    return {"approaches": evaluate_nilm_approaches()}


@router.get("/recommendations/{household_id}")
def list_recommendations(household_id: str):
    """Generate prioritised, assumption-explicit energy recommendations."""
    recs = generate_recommendations(household_id)
    return {"household_id": household_id, "count": len(recs), "recommendations": recs}


@router.post("/recommendations/simulate")
def simulate_recommendation_plan(payload: RecommendationSimulationRequest):
    """Simulate selected recommendations before taking action."""
    return simulate_recommendations(payload)


@router.post("/savings/realised")
def log_realised_savings(payload: RealisedSavingsInput):
    """Record verified realised savings against estimated savings."""
    return record_realised_savings(payload)


@router.get("/savings/evaluation")
def get_savings_evaluation(household_id: Optional[str] = Query(default=None)):
    """Retrieve estimated vs realised savings evaluation metrics."""
    return get_savings_evaluation_summary(household_id=household_id)


@router.post("/optimise")
def optimise_household_schedule(payload: OptimisationRequest):
    """Run constrained MILP scheduling + solar/battery optimisation."""
    return run_constrained_optimisation(payload)
