"""Thread-safe sliding-window rate limiter and FastAPI middleware."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from config.settings import get_settings


class RateLimiter:
    """In-memory sliding-window rate limiter keyed by client identifier."""

    def __init__(self, requests_per_minute: int = 120, window_seconds: int = 60):
        self.requests_per_minute = max(1, requests_per_minute)
        self.window_seconds = max(1, window_seconds)
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, key: str, limit_override: int | None = None) -> Tuple[bool, int, int]:
        """Return (allowed, remaining, retry_after_seconds)."""
        limit = max(1, limit_override or self.requests_per_minute)
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            bucket = self._buckets[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(self.window_seconds - (now - oldest)) + 1)
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


_global_limiter = RateLimiter()


def get_rate_limiter() -> RateLimiter:
    return _global_limiter


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Enforce per-IP rate limiting for API endpoints."""

    EXEMPT_PATHS = {"/", "/healthz", "/docs", "/openapi.json", "/redoc"}

    async def dispatch(self, request: Request, call_next):
        cfg = get_settings()
        if not cfg.rate_limit_enabled or request.url.path in self.EXEMPT_PATHS:
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        key = f"{client_ip}:{request.url.path.split('/')[1] if '/' in request.url.path else 'root'}"
        allowed, remaining, retry_after = _global_limiter.check(
            key, limit_override=cfg.rate_limit_rpm
        )

        if not allowed:
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Rate limit exceeded. Please retry later.",
                    "retry_after_seconds": retry_after,
                },
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(cfg.rate_limit_rpm),
                    "X-RateLimit-Remaining": "0",
                },
            )

        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(cfg.rate_limit_rpm)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response
