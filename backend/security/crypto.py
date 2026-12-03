"""Cryptographic utilities for consumer authentication, token hashing, and data-at-rest encryption."""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import bcrypt
import jwt
from cryptography.fernet import Fernet, InvalidToken

from config.settings import get_settings

# Ephemeral per-process fallback secrets for non-production local execution only.
# Production startup validation requires JWT_SECRET_KEY and DATA_ENCRYPTION_KEY to be set.
_EPHEMERAL_JWT_SECRET: Optional[str] = None
_EPHEMERAL_FERNET_KEY: Optional[bytes] = None


def _get_jwt_secret() -> str:
    global _EPHEMERAL_JWT_SECRET
    cfg = get_settings()
    if cfg.jwt_secret_key:
        return cfg.jwt_secret_key
    if cfg.is_production:
        raise RuntimeError("JWT_SECRET_KEY must be configured in production.")
    if _EPHEMERAL_JWT_SECRET is None:
        _EPHEMERAL_JWT_SECRET = secrets.token_urlsafe(48)
    return _EPHEMERAL_JWT_SECRET


def _get_fernet() -> Fernet:
    global _EPHEMERAL_FERNET_KEY
    cfg = get_settings()
    raw_key = cfg.data_encryption_key
    if raw_key:
        # Accept either a valid 32-byte urlsafe base64 Fernet key or derive one deterministically via SHA-256
        try:
            return Fernet(raw_key.encode("utf-8"))
        except Exception:
            digest = hashlib.sha256(raw_key.encode("utf-8")).digest()
            return Fernet(base64.urlsafe_b64encode(digest))
    if cfg.is_production:
        raise RuntimeError("DATA_ENCRYPTION_KEY must be configured in production.")
    if _EPHEMERAL_FERNET_KEY is None:
        _EPHEMERAL_FERNET_KEY = Fernet.generate_key()
    return Fernet(_EPHEMERAL_FERNET_KEY)


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt with configured work factor."""
    cfg = get_settings()
    rounds = max(4, min(16, cfg.bcrypt_rounds))
    salt = bcrypt.gensalt(rounds=rounds)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except Exception:
        return False


def generate_opaque_token(nbytes: int = 32) -> str:
    """Generate a cryptographically secure URL-safe opaque token."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Compute a deterministic SHA-256 hex digest for storing opaque tokens securely."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    user_id: str,
    email: str,
    session_id: str,
    expires_minutes: Optional[int] = None,
) -> str:
    """Issue a short-lived signed JWT access token."""
    cfg = get_settings()
    ttl = expires_minutes if expires_minutes is not None else cfg.jwt_access_token_minutes
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "sid": session_id,
        "typ": "access",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=ttl)).timestamp()),
    }
    return jwt.encode(payload, _get_jwt_secret(), algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Decode and validate a JWT access token; returns None if invalid or expired."""
    cfg = get_settings()
    try:
        payload = jwt.decode(
            token,
            _get_jwt_secret(),
            algorithms=[cfg.jwt_algorithm],
            options={"require": ["sub", "exp", "typ"]},
        )
        if payload.get("typ") != "access":
            return None
        return payload
    except jwt.PyJWTError:
        return None


def encrypt_identifier(value: Optional[str]) -> Optional[str]:
    """Encrypt a sensitive connection identifier (e.g. consumer account number) at rest."""
    if not value:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    return _get_fernet().encrypt(cleaned.encode("utf-8")).decode("utf-8")


def decrypt_identifier(ciphertext: Optional[str]) -> Optional[str]:
    """Decrypt a sensitive connection identifier."""
    if not ciphertext:
        return None
    try:
        return _get_fernet().decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except InvalidToken:
        return None


def mask_last4(value: Optional[str]) -> Optional[str]:
    """Return last 4 characters for safe UI display without exposing full identifier."""
    if not value:
        return None
    cleaned = value.strip()
    if len(cleaned) <= 4:
        return cleaned
    return cleaned[-4:]
