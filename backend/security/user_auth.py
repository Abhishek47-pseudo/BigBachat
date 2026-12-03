"""Consumer user authentication and household-scoped RBAC dependencies."""

from __future__ import annotations

import hmac
from datetime import datetime
from enum import Enum
from typing import Optional, Tuple

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from database import (
    ElectricityConnection,
    Household,
    HouseholdMembership,
    Meter,
    User,
    UserSession,
    get_db,
)
from security.crypto import decode_access_token


class HouseholdRole(str, Enum):
    VIEWER = "viewer"
    MEMBER = "member"
    ADMIN = "admin"
    OWNER = "owner"


_HOUSEHOLD_ROLE_RANK = {
    HouseholdRole.VIEWER: 1,
    HouseholdRole.MEMBER: 2,
    HouseholdRole.ADMIN: 3,
    HouseholdRole.OWNER: 4,
}

ACCESS_COOKIE_NAME = "bb_access_token"
REFRESH_COOKIE_NAME = "bb_refresh_token"
CSRF_COOKIE_NAME = "bb_csrf_token"
_SAFE_HTTP_METHODS = {"GET", "HEAD", "OPTIONS"}


def _extract_consumer_token(request: Request) -> Tuple[Optional[str], bool]:
    """Extract JWT from Authorization Bearer header or HttpOnly cookie.

    Returns (token, from_cookie).
    """
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token, False

    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip(), True

    return None, False


def _verify_csrf_if_cookie(request: Request, from_cookie: bool) -> None:
    """Enforce double-submit CSRF validation for cookie-authenticated state-changing requests."""
    if not from_cookie or request.method.upper() in _SAFE_HTTP_METHODS:
        return
    csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME, "")
    csrf_header = request.headers.get("X-CSRF-Token", "")
    if not csrf_cookie or not csrf_header or not hmac.compare_digest(csrf_cookie, csrf_header):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )


def _resolve_user_from_token(token: str, db: Session) -> Optional[User]:
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    session_id = payload.get("sid")
    if not user_id or not session_id:
        return None

    session = (
        db.query(UserSession)
        .filter(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
            UserSession.revoked_at.is_(None),
        )
        .first()
    )
    if not session or session.expires_at < datetime.utcnow():
        return None

    user = db.query(User).filter(User.id == user_id).first()
    if not user or user.account_status != "active":
        return None
    return user


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """Require an authenticated, active consumer user."""
    token, from_cookie = _extract_consumer_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    _verify_csrf_if_cookie(request, from_cookie)

    user = _resolve_user_from_token(token, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    request.state.current_user_id = user.id
    return user


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db),
) -> Optional[User]:
    """Resolve authenticated user if credentials are present, otherwise return None."""
    token, from_cookie = _extract_consumer_token(request)
    if not token:
        return None
    _verify_csrf_if_cookie(request, from_cookie)
    user = _resolve_user_from_token(token, db)
    if user:
        request.state.current_user_id = user.id
    return user


def verify_household_access(
    db: Session,
    user: User,
    household_id: str,
    min_role: HouseholdRole = HouseholdRole.VIEWER,
) -> HouseholdMembership:
    """Verify that user is an active member of household_id with at least min_role."""
    household = db.query(Household).filter(Household.id == household_id).first()
    if not household:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Household not found.",
        )

    membership = (
        db.query(HouseholdMembership)
        .filter(
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.user_id == user.id,
            HouseholdMembership.status == "active",
        )
        .first()
    )
    if not membership:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to this household.",
        )

    try:
        user_role = HouseholdRole(membership.role.lower())
    except ValueError:
        user_role = HouseholdRole.VIEWER

    if _HOUSEHOLD_ROLE_RANK[user_role] < _HOUSEHOLD_ROLE_RANK[min_role]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient household permissions: '{min_role.value}' role required.",
        )
    return membership


def get_user_household_ids(db: Session, user: User) -> list[str]:
    """Return all active household IDs for the given user."""
    rows = (
        db.query(HouseholdMembership.household_id)
        .filter(
            HouseholdMembership.user_id == user.id,
            HouseholdMembership.status == "active",
        )
        .all()
    )
    return [r[0] for r in rows]


def verify_meter_access(
    db: Session,
    user: User,
    meter_id: str,
    min_role: HouseholdRole = HouseholdRole.VIEWER,
) -> Meter:
    """Verify that meter_id belongs to a household the user is authorized to access."""
    meter = db.query(Meter).filter(Meter.id == meter_id).first()
    if not meter:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Meter not found.",
        )

    if meter.is_demo or not meter.household_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Meter is not associated with an authorised household.",
        )

    verify_household_access(db, user, meter.household_id, min_role=min_role)
    return meter


def verify_connection_access(
    db: Session,
    user: User,
    connection_id: str,
    min_role: HouseholdRole = HouseholdRole.VIEWER,
) -> ElectricityConnection:
    """Verify that an electricity connection belongs to an authorised household."""
    conn = (
        db.query(ElectricityConnection)
        .filter(ElectricityConnection.id == connection_id)
        .first()
    )
    if not conn:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Electricity connection not found.",
        )
    verify_household_access(db, user, conn.household_id, min_role=min_role)
    return conn
