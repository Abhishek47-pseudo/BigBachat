"""Household management, RBAC membership, progressive 8-step onboarding, and electricity connection verification."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from database import (
    ElectricityConnection,
    Household,
    HouseholdMembership,
    Meter,
    User,
    UserPreferences,
)
from security.crypto import encrypt_identifier, mask_last4
from security.user_auth import HouseholdRole, verify_household_access

VALID_ROLES = {r.value for r in HouseholdRole}
VALID_VERIFICATION_STATUSES = {"pending", "verified", "rejected", "requires_manual_review"}
DISCOM_CATALOG = [
    {"id": "MSEDCL", "name": "MSEDCL (Maharashtra)", "state": "Maharashtra"},
    {"id": "BSES_RAJDHANI", "name": "BSES Rajdhani (Delhi)", "state": "Delhi"},
    {"id": "TATA_POWER", "name": "Tata Power (Mumbai/Delhi)", "state": "Maharashtra"},
    {"id": "UPPCL", "name": "UPPCL (Uttar Pradesh)", "state": "Uttar Pradesh"},
    {"id": "BESCOM", "name": "BESCOM (Karnataka)", "state": "Karnataka"},
    {"id": "TANGEDCO", "name": "TANGEDCO (Tamil Nadu)", "state": "Tamil Nadu"},
    {"id": "CESC", "name": "CESC (West Bengal)", "state": "West Bengal"},
    {"id": "OTHER", "name": "Other Regional DISCOM", "state": "India"},
]


def _serialize_connection(conn: ElectricityConnection) -> Dict[str, Any]:
    tariff_info = None
    if conn.tariff_info_json:
        try:
            tariff_info = json.loads(conn.tariff_info_json)
        except Exception:
            tariff_info = None
    return {
        "id": conn.id,
        "household_id": conn.household_id,
        "meter_id": conn.meter_id,
        "meter_number_masked": f"****{conn.meter_number_last4}" if conn.meter_number_last4 else None,
        "consumer_account_masked": f"****{conn.consumer_account_last4}" if conn.consumer_account_last4 else None,
        "discom": conn.discom,
        "consumer_category": conn.consumer_category,
        "connection_address": conn.connection_address,
        "sanctioned_load": conn.sanctioned_load,
        "billing_cycle": conn.billing_cycle,
        "tariff_info": tariff_info,
        "verification_status": conn.verification_status,
        "verification_notes": conn.verification_notes,
        "created_at": conn.created_at.isoformat() if conn.created_at else None,
    }


def serialize_household(
    db: Session,
    household: Household,
    role: Optional[str] = None,
) -> Dict[str, Any]:
    memberships = (
        db.query(HouseholdMembership, User)
        .join(User, User.id == HouseholdMembership.user_id)
        .filter(HouseholdMembership.household_id == household.id)
        .all()
    )
    connections = (
        db.query(ElectricityConnection)
        .filter(ElectricityConnection.household_id == household.id)
        .order_by(ElectricityConnection.created_at.desc())
        .all()
    )
    meters = db.query(Meter).filter(Meter.household_id == household.id).all()

    return {
        "id": household.id,
        "name": household.name,
        "address": household.address,
        "city": household.city,
        "state": household.state,
        "postal_code": household.postal_code,
        "timezone": household.timezone,
        "onboarding_step": household.onboarding_step,
        "onboarding_completed": household.onboarding_completed,
        "manual_mode": household.manual_mode,
        "my_role": role,
        "created_at": household.created_at.isoformat() if household.created_at else None,
        "members": [
            {
                "membership_id": m.id,
                "user_id": u.id,
                "full_name": u.full_name,
                "email": u.email,
                "role": m.role,
                "status": m.status,
                "joined_at": m.joined_at.isoformat() if m.joined_at else None,
            }
            for m, u in memberships
        ],
        "connections": [_serialize_connection(c) for c in connections],
        "meters": [
            {
                "id": mt.id,
                "status": mt.status,
                "zip_code": mt.zip_code,
                "timezone": mt.timezone,
            }
            for mt in meters
        ],
    }


def create_household(
    db: Session,
    user: User,
    name: str,
    address: Optional[str] = None,
    city: Optional[str] = None,
    state: Optional[str] = None,
    postal_code: Optional[str] = None,
    timezone: str = "Asia/Kolkata",
    manual_mode: bool = False,
) -> Dict[str, Any]:
    if not name or not name.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Household name is required.",
        )

    hh = Household(
        name=name.strip(),
        address=address.strip() if address else None,
        city=city.strip() if city else None,
        state=state.strip() if state else None,
        postal_code=postal_code.strip() if postal_code else None,
        timezone=timezone.strip() or "Asia/Kolkata",
        manual_mode=manual_mode,
        onboarding_step=2,
    )
    db.add(hh)
    db.flush()

    membership = HouseholdMembership(
        household_id=hh.id,
        user_id=user.id,
        role=HouseholdRole.OWNER.value,
        status="active",
    )
    db.add(membership)
    db.commit()
    db.refresh(hh)
    return serialize_household(db, hh, role=HouseholdRole.OWNER.value)


def list_user_households(db: Session, user: User) -> List[Dict[str, Any]]:
    rows = (
        db.query(HouseholdMembership, Household)
        .join(Household, Household.id == HouseholdMembership.household_id)
        .filter(
            HouseholdMembership.user_id == user.id,
            HouseholdMembership.status == "active",
        )
        .order_by(Household.created_at.asc())
        .all()
    )
    return [serialize_household(db, hh, role=m.role) for m, hh in rows]


def update_household(
    db: Session,
    user: User,
    household_id: str,
    updates: Dict[str, Any],
) -> Dict[str, Any]:
    membership = verify_household_access(db, user, household_id, min_role=HouseholdRole.ADMIN)
    hh = db.query(Household).filter(Household.id == household_id).first()
    for field in ("name", "address", "city", "state", "postal_code", "timezone"):
        if field in updates and updates[field] is not None:
            setattr(hh, field, str(updates[field]).strip())
    if "manual_mode" in updates and updates["manual_mode"] is not None:
        hh.manual_mode = bool(updates["manual_mode"])
    if "onboarding_step" in updates and updates["onboarding_step"] is not None:
        hh.onboarding_step = max(1, min(8, int(updates["onboarding_step"])))
    if "onboarding_completed" in updates and updates["onboarding_completed"] is not None:
        hh.onboarding_completed = bool(updates["onboarding_completed"])
    db.commit()
    db.refresh(hh)
    return serialize_household(db, hh, role=membership.role)


def add_household_member(
    db: Session,
    actor: User,
    household_id: str,
    email: str,
    role: str = "member",
) -> Dict[str, Any]:
    actor_membership = verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)
    target_role = role.strip().lower()
    if target_role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role '{role}'.")
    if target_role in (HouseholdRole.OWNER.value, HouseholdRole.ADMIN.value) and actor_membership.role != HouseholdRole.OWNER.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only a household Owner can assign Owner or Admin roles.",
        )

    target_user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not target_user or target_user.account_status != "active":
        raise HTTPException(status_code=404, detail="Target user account not found.")

    existing = (
        db.query(HouseholdMembership)
        .filter(
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.user_id == target_user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=409, detail="User is already a member of this household.")

    membership = HouseholdMembership(
        household_id=household_id,
        user_id=target_user.id,
        role=target_role,
        status="active",
    )
    db.add(membership)
    db.commit()
    hh = db.query(Household).filter(Household.id == household_id).first()
    return serialize_household(db, hh, role=actor_membership.role)


def update_member_role(
    db: Session,
    actor: User,
    household_id: str,
    membership_id: str,
    new_role: str,
) -> Dict[str, Any]:
    actor_membership = verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)
    target_role = new_role.strip().lower()
    if target_role not in VALID_ROLES:
        raise HTTPException(status_code=422, detail=f"Invalid role '{new_role}'.")

    target = (
        db.query(HouseholdMembership)
        .filter(
            HouseholdMembership.id == membership_id,
            HouseholdMembership.household_id == household_id,
        )
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="Membership not found.")

    if (target.role == HouseholdRole.OWNER.value or target_role in (HouseholdRole.OWNER.value, HouseholdRole.ADMIN.value)) and actor_membership.role != HouseholdRole.OWNER.value:
        raise HTTPException(status_code=403, detail="Only a household Owner can modify Owner or Admin roles.")

    target.role = target_role
    db.commit()
    hh = db.query(Household).filter(Household.id == household_id).first()
    return serialize_household(db, hh, role=actor_membership.role)


def remove_household_member(
    db: Session,
    actor: User,
    household_id: str,
    membership_id: str,
) -> Dict[str, Any]:
    actor_membership = verify_household_access(db, actor, household_id, min_role=HouseholdRole.VIEWER)
    target = (
        db.query(HouseholdMembership)
        .filter(
            HouseholdMembership.id == membership_id,
            HouseholdMembership.household_id == household_id,
        )
        .first()
    )
    if not target:
        raise HTTPException(status_code=404, detail="Membership not found.")

    is_self = target.user_id == actor.id
    if not is_self and actor_membership.role not in (HouseholdRole.OWNER.value, HouseholdRole.ADMIN.value):
        raise HTTPException(status_code=403, detail="Insufficient permissions to remove member.")
    if target.role == HouseholdRole.OWNER.value:
        owner_count = (
            db.query(HouseholdMembership)
            .filter(
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.role == HouseholdRole.OWNER.value,
                HouseholdMembership.status == "active",
            )
            .count()
        )
        if owner_count <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the sole Owner of a household.")

    db.delete(target)
    db.commit()
    hh = db.query(Household).filter(Household.id == household_id).first()
    return serialize_household(db, hh, role=actor_membership.role)


def add_electricity_connection(
    db: Session,
    actor: User,
    household_id: str,
    consumer_account_number: Optional[str] = None,
    meter_number: Optional[str] = None,
    discom: Optional[str] = None,
    consumer_category: str = "Domestic LT-I Residential",
    connection_address: Optional[str] = None,
    sanctioned_load: Optional[float] = None,
    billing_cycle: str = "monthly",
    tariff_info: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a pending electricity connection with encrypted identifiers at rest.

    Never collects utility portal passwords and never claims live meter ownership
    solely from entering a meter number or consumer account number.
    """
    verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)

    conn = ElectricityConnection(
        household_id=household_id,
        meter_number_encrypted=encrypt_identifier(meter_number),
        meter_number_last4=mask_last4(meter_number),
        consumer_account_number_encrypted=encrypt_identifier(consumer_account_number),
        consumer_account_last4=mask_last4(consumer_account_number),
        discom=discom.strip() if discom else None,
        consumer_category=consumer_category.strip() if consumer_category else "Domestic LT-I Residential",
        connection_address=connection_address.strip() if connection_address else None,
        sanctioned_load=sanctioned_load,
        billing_cycle=billing_cycle.strip() if billing_cycle else "monthly",
        tariff_info_json=json.dumps(tariff_info) if tariff_info else None,
        verification_status="pending",
        verification_notes="Submitted. Verification via bill reference or manual review required before live meter linking.",
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)
    return _serialize_connection(conn)


def transition_connection_verification(
    db: Session,
    actor: User,
    household_id: str,
    connection_id: str,
    target_status: str,
    verification_proof: Optional[str] = None,
    notes: Optional[str] = None,
) -> Dict[str, Any]:
    """Verification state machine: pending -> verified | rejected | requires_manual_review.

    Requires verifiable proof (e.g., bill reference / OTP) to transition to 'verified'.
    """
    verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)
    status_norm = target_status.strip().lower()
    if status_norm not in VALID_VERIFICATION_STATUSES:
        raise HTTPException(status_code=422, detail=f"Invalid verification status '{target_status}'.")

    conn = (
        db.query(ElectricityConnection)
        .filter(
            ElectricityConnection.id == connection_id,
            ElectricityConnection.household_id == household_id,
        )
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Electricity connection not found.")

    if status_norm == "verified":
        if not verification_proof or len(verification_proof.strip()) < 6:
            raise HTTPException(
                status_code=422,
                detail="Verifiable bill reference or authorisation proof (>= 6 chars) is required to verify a connection.",
            )

    conn.verification_status = status_norm
    conn.verification_notes = (notes or f"Updated to {status_norm} at {datetime.utcnow().isoformat()}")[:250]
    db.commit()
    db.refresh(conn)
    return _serialize_connection(conn)


def link_meter_to_connection(
    db: Session,
    actor: User,
    household_id: str,
    connection_id: str,
    meter_id: str,
) -> Dict[str, Any]:
    """Associate a meter with a verified household electricity connection."""
    verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)
    conn = (
        db.query(ElectricityConnection)
        .filter(
            ElectricityConnection.id == connection_id,
            ElectricityConnection.household_id == household_id,
        )
        .first()
    )
    if not conn:
        raise HTTPException(status_code=404, detail="Electricity connection not found.")
    if conn.verification_status != "verified":
        raise HTTPException(
            status_code=400,
            detail="Connection must be verified before associating a physical smart meter.",
        )

    cleaned_meter_id = meter_id.strip()
    if not cleaned_meter_id:
        raise HTTPException(status_code=422, detail="Meter ID cannot be empty.")

    meter = db.query(Meter).filter(Meter.id == cleaned_meter_id).first()
    if meter:
        if meter.household_id and meter.household_id != household_id:
            raise HTTPException(
                status_code=403,
                detail="This meter is already associated with another household.",
            )
        if meter.is_demo:
            raise HTTPException(
                status_code=400,
                detail="Demo meters cannot be claimed by production households.",
            )
        meter.household_id = household_id
    else:
        hh = db.query(Household).filter(Household.id == household_id).first()
        meter = Meter(
            id=cleaned_meter_id,
            status="ONLINE",
            zip_code=hh.postal_code or "281001",
            timezone=hh.timezone or "Asia/Kolkata",
            household_id=household_id,
            is_demo=False,
        )
        db.add(meter)

    conn.meter_id = cleaned_meter_id
    db.commit()
    db.refresh(conn)
    return _serialize_connection(conn)


def process_onboarding_step(
    db: Session,
    actor: User,
    household_id: str,
    step: int,
    skipped: bool = False,
    data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Handle progressive 8-step onboarding for a household & user."""
    membership = verify_household_access(db, actor, household_id, min_role=HouseholdRole.ADMIN)
    hh = db.query(Household).filter(Household.id == household_id).first()
    payload = data or {}

    if not skipped:
        if step == 1 and payload.get("full_name"):
            actor.full_name = str(payload["full_name"]).strip()
        elif step == 2 and payload.get("name"):
            hh.name = str(payload["name"]).strip()
        elif step == 3:
            for field in ("address", "city", "state", "postal_code", "timezone"):
                if payload.get(field):
                    setattr(hh, field, str(payload[field]).strip())
        elif step in (4, 5):
            if payload.get("discom") or payload.get("consumer_account_number") or payload.get("meter_number"):
                add_electricity_connection(
                    db=db,
                    actor=actor,
                    household_id=household_id,
                    consumer_account_number=payload.get("consumer_account_number"),
                    meter_number=payload.get("meter_number"),
                    discom=payload.get("discom"),
                    consumer_category=payload.get("consumer_category", "Domestic LT-I Residential"),
                    connection_address=payload.get("connection_address"),
                    sanctioned_load=payload.get("sanctioned_load"),
                    billing_cycle=payload.get("billing_cycle", "monthly"),
                )
        elif step == 6:
            if payload.get("manual_mode"):
                hh.manual_mode = True
        elif step == 7 and payload.get("monthly_energy_budget"):
            prefs = db.query(UserPreferences).filter(UserPreferences.user_id == actor.id).first()
            if prefs:
                prefs.monthly_energy_budget = float(payload["monthly_energy_budget"])
        elif step == 8 and payload.get("energy_goals"):
            prefs = db.query(UserPreferences).filter(UserPreferences.user_id == actor.id).first()
            if prefs:
                prefs.energy_goals = json.dumps(payload["energy_goals"])

    hh.onboarding_step = min(8, max(hh.onboarding_step, step + 1))
    if step >= 8:
        hh.onboarding_completed = True

    db.commit()
    db.refresh(hh)
    return serialize_household(db, hh, role=membership.role)
