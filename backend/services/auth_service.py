"""Consumer authentication, session rotation, verification, and profile service."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from config.settings import get_settings
from database import (
    ElectricityConnection,
    GamificationEvent,
    Household,
    HouseholdMembership,
    User,
    UserAchievement,
    UserGamification,
    UserPreferences,
    UserSession,
    VerificationToken,
)
from security.crypto import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)


def _issue_verification_token(
    db: Session,
    user_id: str,
    token_type: str,
    ttl_minutes: int,
) -> str:
    # Invalidate any prior unused tokens of the same type
    now = datetime.utcnow()
    (
        db.query(VerificationToken)
        .filter(
            VerificationToken.user_id == user_id,
            VerificationToken.token_type == token_type,
            VerificationToken.used_at.is_(None),
        )
        .update({"used_at": now})
    )
    raw_token = generate_opaque_token(32)
    record = VerificationToken(
        user_id=user_id,
        token_hash=hash_token(raw_token),
        token_type=token_type,
        expires_at=now + timedelta(minutes=ttl_minutes),
    )
    db.add(record)
    db.flush()
    return raw_token


def register_user(
    db: Session,
    full_name: str,
    email: str,
    password: str,
) -> Tuple[User, str]:
    normalized_email = email.strip().lower()
    if not normalized_email or "@" not in normalized_email:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="A valid email address is required.",
        )
    if len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters long.",
        )

    existing = db.query(User).filter(User.email == normalized_email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=full_name.strip(),
        email=normalized_email,
        password_hash=hash_password(password),
        email_verified=False,
        account_status="active",
    )
    db.add(user)
    db.flush()

    prefs = UserPreferences(user_id=user.id)
    gam = UserGamification(user_id=user.id)
    db.add(prefs)
    db.add(gam)

    verify_token = _issue_verification_token(db, user.id, "email_verify", ttl_minutes=60 * 24)
    db.commit()
    db.refresh(user)
    return user, verify_token


def verify_email_token(db: Session, raw_token: str) -> User:
    token_digest = hash_token(raw_token.strip())
    record = (
        db.query(VerificationToken)
        .filter(
            VerificationToken.token_hash == token_digest,
            VerificationToken.token_type == "email_verify",
        )
        .first()
    )
    now = datetime.utcnow()
    if not record or record.used_at is not None or record.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired email verification token.",
        )

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user or user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Account not found or inactive.",
        )

    record.used_at = now
    user.email_verified = True
    db.commit()
    db.refresh(user)
    return user


def resend_verification(db: Session, email: str) -> Optional[str]:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or user.account_status != "active" or user.email_verified:
        return None
    token = _issue_verification_token(db, user.id, "email_verify", ttl_minutes=60 * 24)
    db.commit()
    return token


def authenticate_user(
    db: Session,
    email: str,
    password: str,
    device_information: Optional[str] = None,
) -> Dict[str, Any]:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.account_status}.",
        )

    cfg = get_settings()
    raw_refresh = generate_opaque_token(48)
    now = datetime.utcnow()
    session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(raw_refresh),
        device_information=(device_information or "unknown")[:250],
        expires_at=now + timedelta(days=cfg.refresh_token_days),
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    access_token = create_access_token(user.id, user.email, session.id)
    return {
        "access_token": access_token,
        "refresh_token": raw_refresh,
        "token_type": "bearer",
        "expires_in": cfg.jwt_access_token_minutes * 60,
        "session_id": session.id,
        "user": serialize_user(user),
    }


def rotate_refresh_token(
    db: Session,
    raw_refresh_token: str,
    device_information: Optional[str] = None,
) -> Dict[str, Any]:
    token_digest = hash_token(raw_refresh_token.strip())
    session = (
        db.query(UserSession)
        .filter(UserSession.refresh_token_hash == token_digest)
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token.",
        )

    now = datetime.utcnow()
    # Reuse detection: if a previously rotated/revoked refresh token is replayed,
    # revoke all active sessions for that user immediately.
    if session.revoked_at is not None:
        (
            db.query(UserSession)
            .filter(UserSession.user_id == session.user_id, UserSession.revoked_at.is_(None))
            .update({"revoked_at": now})
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token reuse detected. All sessions revoked for security.",
        )

    if session.expires_at < now:
        session.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired.",
        )

    user = db.query(User).filter(User.id == session.user_id).first()
    if not user or user.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive.",
        )

    # Rotate: revoke old session and create a fresh one
    cfg = get_settings()
    session.revoked_at = now
    new_raw_refresh = generate_opaque_token(48)
    new_session = UserSession(
        user_id=user.id,
        refresh_token_hash=hash_token(new_raw_refresh),
        device_information=(device_information or session.device_information or "unknown")[:250],
        expires_at=now + timedelta(days=cfg.refresh_token_days),
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    access_token = create_access_token(user.id, user.email, new_session.id)
    return {
        "access_token": access_token,
        "refresh_token": new_raw_refresh,
        "token_type": "bearer",
        "expires_in": cfg.jwt_access_token_minutes * 60,
        "session_id": new_session.id,
        "user": serialize_user(user),
    }


def logout_session(db: Session, user: User, raw_refresh_token: Optional[str] = None, session_id: Optional[str] = None) -> None:
    now = datetime.utcnow()
    if raw_refresh_token:
        digest = hash_token(raw_refresh_token.strip())
        session = (
            db.query(UserSession)
            .filter(UserSession.refresh_token_hash == digest, UserSession.user_id == user.id)
            .first()
        )
        if session and session.revoked_at is None:
            session.revoked_at = now
            db.commit()
        return

    if session_id:
        session = (
            db.query(UserSession)
            .filter(UserSession.id == session_id, UserSession.user_id == user.id)
            .first()
        )
        if session and session.revoked_at is None:
            session.revoked_at = now
            db.commit()


def request_password_reset(db: Session, email: str) -> Optional[str]:
    normalized_email = email.strip().lower()
    user = db.query(User).filter(User.email == normalized_email).first()
    if not user or user.account_status != "active":
        return None
    token = _issue_verification_token(db, user.id, "password_reset", ttl_minutes=30)
    db.commit()
    return token


def reset_password_with_token(db: Session, raw_token: str, new_password: str) -> None:
    if len(new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New password must be at least 8 characters long.",
        )
    digest = hash_token(raw_token.strip())
    record = (
        db.query(VerificationToken)
        .filter(
            VerificationToken.token_hash == digest,
            VerificationToken.token_type == "password_reset",
        )
        .first()
    )
    now = datetime.utcnow()
    if not record or record.used_at is not None or record.expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )

    user = db.query(User).filter(User.id == record.user_id).first()
    if not user or user.account_status != "active":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    record.used_at = now
    user.password_hash = hash_password(new_password)
    # Revoke all active sessions on password reset
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .update({"revoked_at": now})
    )
    db.commit()


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Current password is incorrect.",
        )
    if len(new_password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="New password must be at least 8 characters long.",
        )
    user.password_hash = hash_password(new_password)
    now = datetime.utcnow()
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .update({"revoked_at": now})
    )
    db.commit()


def list_user_sessions(db: Session, user: User) -> List[Dict[str, Any]]:
    sessions = (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id)
        .order_by(UserSession.created_at.desc())
        .all()
    )
    now = datetime.utcnow()
    return [
        {
            "id": s.id,
            "device_information": s.device_information,
            "created_at": s.created_at.isoformat(),
            "expires_at": s.expires_at.isoformat(),
            "revoked_at": s.revoked_at.isoformat() if s.revoked_at else None,
            "is_active": s.revoked_at is None and s.expires_at > now,
        }
        for s in sessions
    ]


def revoke_user_session(db: Session, user: User, session_id: str) -> None:
    session = (
        db.query(UserSession)
        .filter(UserSession.id == session_id, UserSession.user_id == user.id)
        .first()
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    if session.revoked_at is None:
        session.revoked_at = datetime.utcnow()
        db.commit()


def deactivate_account(db: Session, user: User) -> None:
    now = datetime.utcnow()
    user.account_status = "deactivated"
    (
        db.query(UserSession)
        .filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .update({"revoked_at": now})
    )
    db.commit()


def delete_account(db: Session, user: User) -> None:
    db.delete(user)
    db.commit()


def serialize_user(user: User) -> Dict[str, Any]:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "email_verified": user.email_verified,
        "profile_picture": user.profile_picture,
        "account_status": user.account_status,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def serialize_preferences(prefs: Optional[UserPreferences]) -> Dict[str, Any]:
    if not prefs:
        return {
            "preferred_theme": "dark",
            "notification_preferences": {"anomalies": True, "billing": True, "gamification": True, "weekly_report": True},
            "monthly_energy_budget": 250.0,
            "energy_goals": {"target_reduction_pct": 10, "solar_interest": False},
            "language_preference": "en",
        }
    return {
        "preferred_theme": prefs.preferred_theme,
        "notification_preferences": json.loads(prefs.notification_preferences or "{}"),
        "monthly_energy_budget": prefs.monthly_energy_budget,
        "energy_goals": json.loads(prefs.energy_goals or "{}"),
        "language_preference": prefs.language_preference,
    }


def get_user_profile_bundle(db: Session, user: User) -> Dict[str, Any]:
    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
    memberships = (
        db.query(HouseholdMembership, Household)
        .join(Household, Household.id == HouseholdMembership.household_id)
        .filter(HouseholdMembership.user_id == user.id, HouseholdMembership.status == "active")
        .all()
    )
    households = [
        {
            "id": h.id,
            "name": h.name,
            "city": h.city,
            "state": h.state,
            "postal_code": h.postal_code,
            "timezone": h.timezone,
            "role": m.role,
            "onboarding_step": h.onboarding_step,
            "onboarding_completed": h.onboarding_completed,
            "manual_mode": h.manual_mode,
        }
        for m, h in memberships
    ]
    return {
        "user": serialize_user(user),
        "preferences": serialize_preferences(prefs),
        "households": households,
    }


def update_user_profile(
    db: Session,
    user: User,
    full_name: Optional[str] = None,
    profile_picture: Optional[str] = None,
    preferred_theme: Optional[str] = None,
    notification_preferences: Optional[Dict[str, Any]] = None,
    monthly_energy_budget: Optional[float] = None,
    energy_goals: Optional[Dict[str, Any]] = None,
    language_preference: Optional[str] = None,
) -> Dict[str, Any]:
    if full_name is not None and full_name.strip():
        user.full_name = full_name.strip()
    if profile_picture is not None:
        user.profile_picture = profile_picture.strip() or None

    prefs = db.query(UserPreferences).filter(UserPreferences.user_id == user.id).first()
    if not prefs:
        prefs = UserPreferences(user_id=user.id)
        db.add(prefs)

    if preferred_theme in ("light", "dark", "system"):
        prefs.preferred_theme = preferred_theme
    if notification_preferences is not None:
        prefs.notification_preferences = json.dumps(notification_preferences)
    if monthly_energy_budget is not None and monthly_energy_budget > 0:
        prefs.monthly_energy_budget = float(monthly_energy_budget)
    if energy_goals is not None:
        prefs.energy_goals = json.dumps(energy_goals)
    if language_preference is not None and language_preference.strip():
        prefs.language_preference = language_preference.strip()

    db.commit()
    db.refresh(user)
    return get_user_profile_bundle(db, user)


def export_user_data(db: Session, user: User) -> Dict[str, Any]:
    """Export user's own personal data, households, masked connections, and gamification history."""
    bundle = get_user_profile_bundle(db, user)
    household_ids = [h["id"] for h in bundle["households"]]
    connections = []
    if household_ids:
        conn_rows = (
            db.query(ElectricityConnection)
            .filter(ElectricityConnection.household_id.in_(household_ids))
            .all()
        )
        connections = [
            {
                "id": c.id,
                "household_id": c.household_id,
                "discom": c.discom,
                "consumer_category": c.consumer_category,
                "consumer_account_last4": c.consumer_account_last4,
                "meter_number_last4": c.meter_number_last4,
                "verification_status": c.verification_status,
                "created_at": c.created_at.isoformat(),
            }
            for c in conn_rows
        ]

    gam = db.query(UserGamification).filter(UserGamification.user_id == user.id).first()
    events = (
        db.query(GamificationEvent)
        .filter(GamificationEvent.user_id == user.id)
        .order_by(GamificationEvent.created_at.desc())
        .limit(100)
        .all()
    )
    achievements = (
        db.query(UserAchievement)
        .filter(UserAchievement.user_id == user.id)
        .all()
    )

    return {
        "exported_at": datetime.utcnow().isoformat(),
        **bundle,
        "connections": connections,
        "gamification": {
            "xp": gam.xp if gam else 0,
            "level": gam.level if gam else "Energy Explorer",
            "current_streak": gam.current_streak if gam else 0,
            "longest_streak": gam.longest_streak if gam else 0,
            "achievements": [
                {"id": a.achievement_id, "unlocked_at": a.unlocked_at.isoformat()}
                for a in achievements
            ],
            "recent_events": [
                {
                    "event_type": e.event_type,
                    "xp_awarded": e.xp_awarded,
                    "created_at": e.created_at.isoformat(),
                }
                for e in events
            ],
        },
    }
