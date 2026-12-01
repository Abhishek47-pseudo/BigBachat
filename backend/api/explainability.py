"""Phase 23 API Router — Explainability, Trust Dashboard & Privacy-Aware Feedback."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import get_db
from services.explainability_service import (
    explain_billing_changes,
    explain_forecast,
    get_anomaly_investigation_by_id,
    get_trust_overview,
    investigate_anomaly,
)
from services.feedback_service import (
    export_reviewed_feedback_for_eval,
    get_feedback_summary,
    review_feedback,
    submit_feedback,
)

router = APIRouter(prefix="/api", tags=["Explainability & Trust"])


class AnomalyInvestigationRequest(BaseModel):
    id: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    actualDemand: float
    expectedDemand: float
    deviationPercent: Optional[float] = None
    severity: Optional[str] = "Medium"
    zScore: Optional[float] = 0.0


class FeedbackSubmissionRequest(BaseModel):
    targetType: str = Field(..., description="anomaly | forecast | ai_response | billing")
    targetId: str = Field(..., description="Identifier of the anomaly, forecast, or response")
    label: str = Field(..., description="expected | unexpected | helpful | unhelpful | inaccurate")
    consentGranted: bool = Field(..., description="Explicit user consent to store anonymised feedback")
    reasonCategory: Optional[str] = Field(default=None, description="Optional structured reason tag")
    comment: Optional[str] = Field(default=None, description="Optional note (PII is automatically redacted)")
    subjectRef: Optional[str] = Field(default=None, description="Meter or session ID (hashed before storage)")


class FeedbackReviewRequest(BaseModel):
    reviewStatus: str = Field(..., description="unverified | reviewed | approved_for_eval | rejected")


@router.get("/explainability/forecast")
def get_forecast_explainability(
    range: str = Query("24h", description="Forecast horizon: 24h | 48h | 7d"),
    step: Optional[int] = Query(None, ge=1, description="Optional forecast step index to explain"),
):
    """Return separated measured/forecast series, TreeSHAP drivers, uncertainty, and reliability."""
    return explain_forecast(range_val=range, target_step=step)


@router.get("/explainability/anomaly/{anomaly_id}")
def get_anomaly_investigation(anomaly_id: str):
    """Return detailed anomaly source view, contributing signals, and advisory feedback summary."""
    result = get_anomaly_investigation_by_id(anomaly_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"Anomaly '{anomaly_id}' not found")
    return result


@router.post("/explainability/anomaly/analyze")
def analyze_anomaly_detail(payload: AnomalyInvestigationRequest):
    """Build detailed anomaly source view from an arbitrary anomaly payload."""
    return investigate_anomaly(payload.model_dump())


@router.get("/explainability/trust-status")
def get_trust_dashboard_status(
    meter_id: str = Query("MTR-001", description="Smart Meter ID"),
    db: Session = Depends(get_db),
):
    """Return freshness indicators, external/internal source statuses, and observation-type legend."""
    return get_trust_overview(meter_id=meter_id, db=db)


@router.get("/explainability/billing")
def get_billing_change_explanation(
    meter_id: str = Query("MTR-001", description="Smart Meter ID"),
    budget_cap: float = Query(2500.0, description="Monthly budget ceiling in ₹"),
    db: Session = Depends(get_db),
):
    """Return deterministic contextual explanations for projected bill drivers and budget variance."""
    return explain_billing_changes(meter_id=meter_id, budget_cap=budget_cap, db=db)


@router.post("/feedback")
def post_privacy_aware_feedback(payload: FeedbackSubmissionRequest):
    """Submit consent-gated, PII-minimised feedback (stored separately from operational truth)."""
    try:
        return submit_feedback(
            target_type=payload.targetType,
            target_id=payload.targetId,
            label=payload.label,
            consent_granted=payload.consentGranted,
            reason_category=payload.reasonCategory,
            comment=payload.comment,
            subject_ref=payload.subjectRef,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/feedback/summary")
def get_feedback_summary_endpoint(
    target_type: Optional[str] = Query(None),
    target_id: Optional[str] = Query(None),
):
    """Return aggregated, non-PII feedback counts separated by review status."""
    return get_feedback_summary(target_type=target_type, target_id=target_id)


@router.post("/feedback/{feedback_id}/review")
def review_feedback_endpoint(feedback_id: str, payload: FeedbackReviewRequest):
    """Update review status of a feedback record for evaluation dataset curation."""
    try:
        result = review_feedback(feedback_id=feedback_id, review_status=payload.reviewStatus)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    if not result.get("updated"):
        raise HTTPException(status_code=404, detail=result.get("error", "Not found"))
    return result


@router.post("/feedback/export-eval")
def export_feedback_eval_endpoint():
    """Export reviewed / approved feedback records into data/evaluation/reviewed_feedback_eval.json."""
    return export_reviewed_feedback_for_eval()
