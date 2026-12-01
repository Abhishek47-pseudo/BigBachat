"""API Key / Bearer token authentication and Role-Based Access Control (RBAC)."""

from __future__ import annotations

import hmac
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from fastapi import Depends, HTTPException, Request, status

from config.settings import get_settings


class Role(str, Enum):
    VIEWER = "viewer"
    DEVICE = "device"
    OPERATOR = "operator"
    ADMIN = "admin"


_ROLE_RANK = {
    Role.VIEWER: 1,
    Role.DEVICE: 2,
    Role.OPERATOR: 3,
    Role.ADMIN: 4,
}


@dataclass
class AuthContext:
    authenticated: bool
    role: Role
    principal: str


def _extract_token(request: Request) -> Optional[str]:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        return api_key.strip()
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        return auth_header[7:].strip()
    return None


def _match_api_key(token: str, configured: dict[str, str]) -> Optional[Role]:
    for expected_key, role_name in configured.items():
        if hmac.compare_digest(token, expected_key):
            try:
                return Role(role_name.lower())
            except ValueError:
                return Role.OPERATOR
    return None


def require_role(min_role: Role = Role.VIEWER):
    """FastAPI dependency enforcing RBAC when AUTH_ENABLED=true."""

    def _dependency(request: Request) -> AuthContext:
        cfg = get_settings()
        token = _extract_token(request)
        configured = cfg.parsed_api_keys()

        if not cfg.auth_enabled:
            if token and configured:
                matched = _match_api_key(token, configured)
                if matched is not None:
                    return AuthContext(authenticated=True, role=matched, principal="api-key")
            return AuthContext(authenticated=False, role=Role.ADMIN, principal="local-bypass")

        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Provide X-API-Key or Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        matched_role = _match_api_key(token, configured)
        if matched_role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key or token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        if _ROLE_RANK[matched_role] < _ROLE_RANK[min_role]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: '{min_role.value}' role required.",
            )

        return AuthContext(authenticated=True, role=matched_role, principal=f"role:{matched_role.value}")

    return Depends(_dependency)
