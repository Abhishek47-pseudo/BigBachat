"""Consumer authentication, session management, verification, and profile API router."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from config.settings import get_settings
from database import User, get_db
from security.crypto import generate_opaque_token
from security.user_auth import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    get_current_user,
)
from services.auth_service import (
    authenticate_user,
    change_password,
    deactivate_account,
    delete_account,
    export_user_data,
    get_user_profile_bundle,
    list_user_sessions,
    logout_session,
    register_user,
    request_password_reset,
    resend_verification,
    reset_password_with_token,
    revoke_user_session,
    rotate_refresh_token,
    serialize_user,
    update_user_profile,
    verify_email_token,
)

router = APIRouter(prefix="/api/auth", tags=["Consumer Authentication & Profile"])


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=8, max_length=128)


class VerifyEmailRequest(BaseModel):
    token: str = Field(..., min_length=10)


class ResendVerificationRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)
    password: str = Field(..., min_length=1, max_length=128)
    device_information: Optional[str] = Field(default=None, max_length=250)
    use_cookies: bool = Field(default=False, description="Set HttpOnly cookies for web clients")


class RefreshRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None)
    device_information: Optional[str] = Field(default=None, max_length=250)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None)
    session_id: Optional[str] = Field(default=None)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=254)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10)
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    profile_picture: Optional[str] = Field(default=None, max_length=500)
    preferred_theme: Optional[str] = Field(default=None)
    notification_preferences: Optional[Dict[str, Any]] = Field(default=None)
    monthly_energy_budget: Optional[float] = Field(default=None, gt=0)
    energy_goals: Optional[Dict[str, Any]] = Field(default=None)
    language_preference: Optional[str] = Field(default=None, max_length=16)


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> str:
    cfg = get_settings()
    secure_cookie = cfg.is_production
    csrf_token = generate_opaque_token(24)

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=cfg.jwt_access_token_minutes * 60,
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        httponly=True,
        secure=secure_cookie,
        samesite="lax",
        max_age=cfg.refresh_token_days * 86400,
        path="/api/auth",
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=csrf_token,
        httponly=False,
        secure=secure_cookie,
        samesite="lax",
        max_age=cfg.refresh_token_days * 86400,
        path="/",
    )
    return csrf_token


def _clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/api/auth")
    response.delete_cookie(CSRF_COOKIE_NAME, path="/")


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Register a new consumer user and issue a single-use email verification token."""
    user, verify_token = register_user(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    cfg = get_settings()
    res: Dict[str, Any] = {
        "message": "Registration successful. Please verify your email.",
        "user": serialize_user(user),
    }
    if not cfg.is_production:
        res["verification_token"] = verify_token
    return res


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, db: Session = Depends(get_db)):
    """Verify a user's email address with a single-use expiring token."""
    user = verify_email_token(db, payload.token)
    return {"message": "Email verified successfully.", "user": serialize_user(user)}


@router.post("/resend-verification")
def resend_email_verification(payload: ResendVerificationRequest, db: Session = Depends(get_db)):
    """Re-issue a single-use email verification token."""
    token = resend_verification(db, payload.email)
    cfg = get_settings()
    res: Dict[str, Any] = {
        "message": "If your account exists and is unverified, a verification link has been sent."
    }
    if token and not cfg.is_production:
        res["verification_token"] = token
    return res


@router.post("/login")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """Authenticate user with email & password and issue short-lived JWT + rotating refresh token."""
    device_info = payload.device_information or request.headers.get("User-Agent", "unknown")
    result = authenticate_user(
        db=db,
        email=payload.email,
        password=payload.password,
        device_information=device_info,
    )
    want_cookies = payload.use_cookies or request.headers.get("X-Client-Type", "").lower() == "web"
    if want_cookies:
        csrf_token = _set_auth_cookies(response, result["access_token"], result["refresh_token"])
        result["csrf_token"] = csrf_token
    return result


@router.post("/refresh")
def refresh_tokens(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = None,
    db: Session = Depends(get_db),
):
    """Rotate refresh token and issue a new short-lived access token."""
    raw_refresh = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE_NAME)
    if not raw_refresh:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is required.",
        )
    device_info = (
        (payload.device_information if payload else None)
        or request.headers.get("User-Agent", "unknown")
    )
    result = rotate_refresh_token(db, raw_refresh, device_information=device_info)
    if request.cookies.get(REFRESH_COOKIE_NAME) or request.headers.get("X-Client-Type", "").lower() == "web":
        csrf_token = _set_auth_cookies(response, result["access_token"], result["refresh_token"])
        result["csrf_token"] = csrf_token
    return result


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    payload: Optional[LogoutRequest] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke the current session and clear web auth cookies."""
    raw_refresh = (payload.refresh_token if payload else None) or request.cookies.get(REFRESH_COOKIE_NAME)
    session_id = payload.session_id if payload else None
    logout_session(db, user, raw_refresh_token=raw_refresh, session_id=session_id)
    _clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, db: Session = Depends(get_db)):
    """Request a single-use expiring password reset token."""
    token = request_password_reset(db, payload.email)
    cfg = get_settings()
    res: Dict[str, Any] = {
        "message": "If an account exists for that email, a password reset link has been sent."
    }
    if token and not cfg.is_production:
        res["reset_token"] = token
    return res


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, db: Session = Depends(get_db)):
    """Reset password using a single-use expiring token and revoke all active sessions."""
    reset_password_with_token(db, payload.token, payload.new_password)
    return {"message": "Password reset successfully. Please log in again."}


@router.post("/change-password")
def change_user_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change password for authenticated user and revoke existing sessions."""
    change_password(db, user, payload.current_password, payload.new_password)
    return {"message": "Password changed successfully."}


@router.get("/sessions")
def get_sessions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List sessions for the authenticated user."""
    return {"sessions": list_user_sessions(db, user)}


@router.delete("/sessions/{session_id}")
def revoke_session_endpoint(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke a specific session owned by the authenticated user."""
    revoke_user_session(db, user, session_id)
    return {"message": "Session revoked."}


@router.post("/deactivate")
def deactivate_user_account(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deactivate the authenticated user's account and revoke all sessions."""
    deactivate_account(db, user)
    _clear_auth_cookies(response)
    return {"message": "Account deactivated."}


@router.delete("/account")
def delete_user_account(
    response: Response,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Permanently delete the authenticated user's account."""
    delete_account(db, user)
    _clear_auth_cookies(response)
    return {"message": "Account deleted."}


@router.get("/me")
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return authenticated user profile, preferences, and household memberships."""
    return get_user_profile_bundle(db, user)


@router.patch("/me")
def patch_me(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Update personal details and preferences for the authenticated user."""
    return update_user_profile(
        db=db,
        user=user,
        full_name=payload.full_name,
        profile_picture=payload.profile_picture,
        preferred_theme=payload.preferred_theme,
        notification_preferences=payload.notification_preferences,
        monthly_energy_budget=payload.monthly_energy_budget,
        energy_goals=payload.energy_goals,
        language_preference=payload.language_preference,
    )


@router.get("/export")
def export_my_data(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Export all personal data, household memberships, masked connections, and gamification history."""
    return export_user_data(db, user)
