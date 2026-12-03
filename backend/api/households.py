"""FastAPI router for Household Management, RBAC Memberships, Onboarding, and Electricity Connections."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import Household, User, get_db
from security.user_auth import HouseholdRole, get_current_user, verify_household_access
from services.household_service import (
    DISCOM_CATALOG,
    add_electricity_connection,
    add_household_member,
    create_household,
    link_meter_to_connection,
    list_user_households,
    process_onboarding_step,
    remove_household_member,
    serialize_household,
    transition_connection_verification,
    update_household,
    update_member_role,
)

router = APIRouter(prefix="/api/households", tags=["Households & Electricity Connections"])


class CreateHouseholdRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    address: Optional[str] = Field(default=None, max_length=250)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    timezone: str = Field(default="Asia/Kolkata", max_length=64)
    manual_mode: bool = Field(default=False)


class UpdateHouseholdRequest(BaseModel):
    name: Optional[str] = Field(default=None, max_length=120)
    address: Optional[str] = Field(default=None, max_length=250)
    city: Optional[str] = Field(default=None, max_length=100)
    state: Optional[str] = Field(default=None, max_length=100)
    postal_code: Optional[str] = Field(default=None, max_length=20)
    timezone: Optional[str] = Field(default=None, max_length=64)
    manual_mode: Optional[bool] = Field(default=None)
    onboarding_step: Optional[int] = Field(default=None, ge=1, le=8)
    onboarding_completed: Optional[bool] = Field(default=None)


class OnboardingStepRequest(BaseModel):
    step: int = Field(..., ge=1, le=8)
    skipped: bool = Field(default=False)
    data: Optional[Dict[str, Any]] = Field(default=None)


class AddMemberRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    role: str = Field(default="member")


class UpdateMemberRoleRequest(BaseModel):
    role: str = Field(...)


class CreateConnectionRequest(BaseModel):
    consumer_account_number: Optional[str] = Field(default=None, max_length=64)
    meter_number: Optional[str] = Field(default=None, max_length=64)
    discom: Optional[str] = Field(default=None, max_length=100)
    consumer_category: str = Field(default="Domestic LT-I Residential", max_length=100)
    connection_address: Optional[str] = Field(default=None, max_length=250)
    sanctioned_load: Optional[float] = Field(default=None, gt=0)
    billing_cycle: str = Field(default="monthly", max_length=32)
    tariff_info: Optional[Dict[str, Any]] = Field(default=None)


class VerifyConnectionRequest(BaseModel):
    target_status: str = Field(..., description="pending | verified | rejected | requires_manual_review")
    verification_proof: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None, max_length=250)


class LinkMeterRequest(BaseModel):
    meter_id: str = Field(..., min_length=2, max_length=64)


@router.get("/discoms")
def get_discom_catalog():
    """Return supported Indian DISCOM providers for onboarding and connection setup."""
    return {"discoms": DISCOM_CATALOG}


@router.post("", status_code=status.HTTP_201_CREATED)
def create_household_endpoint(
    payload: CreateHouseholdRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new household and assign the creator as Owner."""
    return create_household(
        db=db,
        user=user,
        name=payload.name,
        address=payload.address,
        city=payload.city,
        state=payload.state,
        postal_code=payload.postal_code,
        timezone=payload.timezone,
        manual_mode=payload.manual_mode,
    )


@router.get("")
def list_households_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all households the authenticated user belongs to."""
    return {"households": list_user_households(db, user)}


@router.get("/{household_id}")
def get_household_endpoint(
    household_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get details, members, connections, and meters for an authorised household."""
    membership = verify_household_access(db, user, household_id, min_role=HouseholdRole.VIEWER)
    hh = db.query(Household).filter(Household.id == household_id).first()
    return serialize_household(db, hh, role=membership.role)


@router.patch("/{household_id}")
def update_household_endpoint(
    household_id: str,
    payload: UpdateHouseholdRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update household metadata or onboarding state (Admin/Owner only)."""
    return update_household(db, user, household_id, payload.model_dump(exclude_unset=True))


@router.post("/{household_id}/onboarding/step")
def onboarding_step_endpoint(
    household_id: str,
    payload: OnboardingStepRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Complete or skip a step in the 8-step progressive onboarding journey."""
    return process_onboarding_step(
        db=db,
        actor=user,
        household_id=household_id,
        step=payload.step,
        skipped=payload.skipped,
        data=payload.data,
    )


@router.post("/{household_id}/members")
def add_member_endpoint(
    household_id: str,
    payload: AddMemberRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add an existing user to the household with a specified role."""
    return add_household_member(db, user, household_id, payload.email, payload.role)


@router.patch("/{household_id}/members/{membership_id}")
def update_member_endpoint(
    household_id: str,
    membership_id: str,
    payload: UpdateMemberRoleRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update a household member's role."""
    return update_member_role(db, user, household_id, membership_id, payload.role)


@router.delete("/{household_id}/members/{membership_id}")
def remove_member_endpoint(
    household_id: str,
    membership_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a member from the household (or leave household)."""
    return remove_household_member(db, user, household_id, membership_id)


@router.post("/{household_id}/connections", status_code=status.HTTP_201_CREATED)
def add_connection_endpoint(
    household_id: str,
    payload: CreateConnectionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Register an electricity connection (encrypted identifiers, pending verification)."""
    return add_electricity_connection(
        db=db,
        actor=user,
        household_id=household_id,
        consumer_account_number=payload.consumer_account_number,
        meter_number=payload.meter_number,
        discom=payload.discom,
        consumer_category=payload.consumer_category,
        connection_address=payload.connection_address,
        sanctioned_load=payload.sanctioned_load,
        billing_cycle=payload.billing_cycle,
        tariff_info=payload.tariff_info,
    )


@router.post("/{household_id}/connections/{connection_id}/verify")
def verify_connection_endpoint(
    household_id: str,
    connection_id: str,
    payload: VerifyConnectionRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Transition connection verification state (pending -> verified | rejected | requires_manual_review)."""
    return transition_connection_verification(
        db=db,
        actor=user,
        household_id=household_id,
        connection_id=connection_id,
        target_status=payload.target_status,
        verification_proof=payload.verification_proof,
        notes=payload.notes,
    )


@router.post("/{household_id}/connections/{connection_id}/link-meter")
def link_meter_endpoint(
    household_id: str,
    connection_id: str,
    payload: LinkMeterRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Associate a verified electricity connection with a household-scoped smart meter."""
    return link_meter_to_connection(
        db=db,
        actor=user,
        household_id=household_id,
        connection_id=connection_id,
        meter_id=payload.meter_id,
    )
