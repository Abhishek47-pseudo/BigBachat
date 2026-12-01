"""HTTP request-level tracing and observability middleware."""

from __future__ import annotations

import re
import time
import uuid

from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware

from observability.logger import get_logger, request_id_ctx
from observability.metrics_collector import get_metrics_collector

_SAFE_REQ_ID = re.compile(r"^[a-zA-Z0-9_\-]{4,64}$")
_logger = get_logger("http")


class RequestObservabilityMiddleware(BaseHTTPMiddleware):
    """Assign X-Request-ID, record latency metrics, and emit structured access logs."""

    async def dispatch(self, request: Request, call_next):
        incoming_id = request.headers.get("X-Request-ID", "").strip()
        req_id = incoming_id if _SAFE_REQ_ID.match(incoming_id) else f"req-{uuid.uuid4().hex[:12]}"
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            response.headers["X-Request-ID"] = req_id
            response.headers["X-Response-Time-Ms"] = str(elapsed_ms)
            return response
        finally:
            elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)
            route = request.url.path
            get_metrics_collector().record_http_request(route, status_code, elapsed_ms)
            log_fn = _logger.error if status_code >= 500 else _logger.info
            log_fn(
                f"{request.method} {route} -> {status_code} ({elapsed_ms}ms)",
                extra={
                    "extra_fields": {
                        "method": request.method,
                        "path": route,
                        "status_code": status_code,
                        "latency_ms": elapsed_ms,
                    }
                },
            )
            request_id_ctx.reset(token)
