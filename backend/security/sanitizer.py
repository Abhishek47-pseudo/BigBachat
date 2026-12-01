"""Request sanitization, payload size limits, and HTTP security headers."""

from __future__ import annotations

import re
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config.settings import get_settings

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_text_input(text: str, max_length: int = 4000) -> str:
    """Strip control characters and enforce maximum input length."""
    if not isinstance(text, str):
        return ""
    cleaned = _CONTROL_CHAR_RE.sub("", text).strip()
    if len(cleaned) > max_length:
        cleaned = cleaned[:max_length]
    return cleaned


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach baseline security headers and reject oversized request bodies."""

    async def dispatch(self, request: Request, call_next):
        cfg = get_settings()
        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > cfg.max_request_body_bytes:
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": f"Request payload exceeds maximum allowed size ({cfg.max_request_body_bytes} bytes)."
                        },
                    )
            except ValueError:
                pass

        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response
