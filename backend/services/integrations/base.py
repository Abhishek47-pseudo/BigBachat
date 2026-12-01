"""Integration reliability, adapter interface, retry/timeout runner, and health monitor."""

from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional, Tuple, TypeVar

from schemas.integrations import (
    IntegrationDescriptor,
    IntegrationHealthSnapshot,
    IntegrationState,
)

T = TypeVar("T")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_iso(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError:
        return None


class ExternalIntegrationAdapter(ABC):
    """Common adapter interface for all external data providers."""

    @abstractmethod
    def descriptor(self) -> IntegrationDescriptor:
        """Return static metadata, refresh interval, freshness policy, and permissions."""


class IntegrationHealthMonitor:
    """Centralized registry and health/freshness monitor for external integrations."""

    def __init__(self, state_path: Optional[str] = None) -> None:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        self._state_path = state_path or os.path.join(root, "data", "integrations", "integration_health.json")
        self._descriptors: Dict[str, IntegrationDescriptor] = {}
        self._metrics: Dict[str, Dict[str, Any]] = {}
        self._load()

    def _load(self) -> None:
        if os.path.exists(self._state_path):
            try:
                with open(self._state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._metrics = data
            except Exception:
                self._metrics = {}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._state_path), exist_ok=True)
        with open(self._state_path, "w", encoding="utf-8") as f:
            json.dump(self._metrics, f, indent=2)

    def register(self, descriptor: IntegrationDescriptor) -> None:
        self._descriptors[descriptor.integration_id] = descriptor
        if descriptor.integration_id not in self._metrics:
            self._metrics[descriptor.integration_id] = {
                "last_attempt_at": None,
                "last_success_at": None,
                "last_error": None,
                "latency_ms": None,
                "success_count": 0,
                "failure_count": 0,
                "consecutive_failures": 0,
            }
            self._save()

    def record_success(self, integration_id: str, latency_ms: float) -> None:
        entry = self._metrics.setdefault(
            integration_id,
            {
                "last_attempt_at": None,
                "last_success_at": None,
                "last_error": None,
                "latency_ms": None,
                "success_count": 0,
                "failure_count": 0,
                "consecutive_failures": 0,
            },
        )
        now = _utc_now_iso()
        entry["last_attempt_at"] = now
        entry["last_success_at"] = now
        entry["last_error"] = None
        entry["latency_ms"] = round(latency_ms, 2)
        entry["success_count"] = int(entry.get("success_count", 0)) + 1
        entry["consecutive_failures"] = 0
        self._save()

    def record_failure(self, integration_id: str, error: str, latency_ms: float) -> None:
        entry = self._metrics.setdefault(
            integration_id,
            {
                "last_attempt_at": None,
                "last_success_at": None,
                "last_error": None,
                "latency_ms": None,
                "success_count": 0,
                "failure_count": 0,
                "consecutive_failures": 0,
            },
        )
        now = _utc_now_iso()
        entry["last_attempt_at"] = now
        entry["last_error"] = str(error)[:500]
        entry["latency_ms"] = round(latency_ms, 2)
        entry["failure_count"] = int(entry.get("failure_count", 0)) + 1
        entry["consecutive_failures"] = int(entry.get("consecutive_failures", 0)) + 1
        self._save()

    def get_snapshot(self, integration_id: str) -> IntegrationHealthSnapshot:
        desc = self._descriptors[integration_id]
        m = self._metrics.get(integration_id, {})
        last_success_dt = _parse_iso(m.get("last_success_at"))
        consec_failures = int(m.get("consecutive_failures", 0))

        freshness_status = "UNAVAILABLE"
        state = IntegrationState.UNAVAILABLE

        if last_success_dt is not None:
            age_minutes = (datetime.now(timezone.utc) - last_success_dt).total_seconds() / 60.0
            if age_minutes <= desc.freshness_policy_minutes:
                freshness_status = "FRESH"
                state = IntegrationState.DEGRADED if consec_failures > 0 else IntegrationState.HEALTHY
            else:
                freshness_status = "STALE"
                state = IntegrationState.UNAVAILABLE if consec_failures >= 2 else IntegrationState.STALE
        elif consec_failures > 0:
            freshness_status = "UNAVAILABLE"
            state = IntegrationState.UNAVAILABLE

        return IntegrationHealthSnapshot(
            integration_id=desc.integration_id,
            name=desc.name,
            category=desc.category,
            source=desc.source,
            state=state,
            freshness_status=freshness_status,
            refresh_interval_minutes=desc.refresh_interval_minutes,
            freshness_policy_minutes=desc.freshness_policy_minutes,
            permissions=[p.value for p in desc.permissions],
            last_attempt_at=m.get("last_attempt_at"),
            last_success_at=m.get("last_success_at"),
            last_error=m.get("last_error"),
            latency_ms=m.get("latency_ms"),
            success_count=int(m.get("success_count", 0)),
            failure_count=int(m.get("failure_count", 0)),
        )

    def get_all_snapshots(self) -> Dict[str, Any]:
        snapshots = [self.get_snapshot(iid).model_dump() for iid in sorted(self._descriptors.keys())]
        states = [s["state"] for s in snapshots]
        overall = "HEALTHY"
        if any(st == IntegrationState.UNAVAILABLE.value for st in states):
            overall = "DEGRADED" if any(st == IntegrationState.HEALTHY.value for st in states) else "UNAVAILABLE"
        elif any(st in (IntegrationState.DEGRADED.value, IntegrationState.STALE.value) for st in states):
            overall = "DEGRADED"
        return {
            "overall_state": overall,
            "checked_at": _utc_now_iso(),
            "integrations": snapshots,
        }


_global_health_monitor: Optional[IntegrationHealthMonitor] = None


def get_health_monitor() -> IntegrationHealthMonitor:
    global _global_health_monitor
    if _global_health_monitor is None:
        _global_health_monitor = IntegrationHealthMonitor()
    return _global_health_monitor


def execute_with_reliability(
    integration_id: str,
    fn: Callable[[], T],
    max_retries: int = 2,
    base_backoff_seconds: float = 0.05,
    monitor: Optional[IntegrationHealthMonitor] = None,
) -> Tuple[bool, Optional[T], Optional[str]]:
    """Run an external integration call with retries and health recording.

    Never fabricates fallback data on failure; returns (False, None, error_message).
    """
    mon = monitor or get_health_monitor()
    start = time.perf_counter()
    last_err: Optional[str] = None
    attempts = max(1, max_retries + 1)

    for attempt in range(attempts):
        try:
            result = fn()
            latency_ms = (time.perf_counter() - start) * 1000.0
            mon.record_success(integration_id, latency_ms)
            return True, result, None
        except Exception as exc:
            last_err = str(exc)
            if attempt < attempts - 1 and base_backoff_seconds > 0:
                time.sleep(base_backoff_seconds * (2**attempt))

    latency_ms = (time.perf_counter() - start) * 1000.0
    mon.record_failure(integration_id, last_err or "Unknown integration error", latency_ms)
    return False, None, last_err
