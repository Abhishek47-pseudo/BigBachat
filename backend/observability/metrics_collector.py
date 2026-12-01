"""Thread-safe observability metrics collector for API, ML, RAG, and DB timings."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List


def _percentiles(samples: List[float]) -> Dict[str, float]:
    if not samples:
        return {"count": 0, "avg_ms": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "max_ms": 0.0}
    ordered = sorted(samples)
    n = len(ordered)
    p50 = ordered[int(0.50 * (n - 1))]
    p95 = ordered[int(0.95 * (n - 1))]
    return {
        "count": n,
        "avg_ms": round(sum(ordered) / n, 2),
        "p50_ms": round(p50, 2),
        "p95_ms": round(p95, 2),
        "max_ms": round(ordered[-1], 2),
    }


class MetricsCollector:
    """In-memory operational metrics registry with bounded rolling windows."""

    def __init__(self, max_samples: int = 500):
        self._max_samples = max_samples
        self._lock = threading.Lock()
        self._started_at = datetime.now(timezone.utc).isoformat()
        self._total_requests = 0
        self._total_errors = 0
        self._route_counts: Dict[str, int] = defaultdict(int)
        self._route_errors: Dict[str, int] = defaultdict(int)
        self._route_latencies: Dict[str, Deque[float]] = defaultdict(
            lambda: deque(maxlen=self._max_samples)
        )
        self._subsystem_latencies: Dict[str, Deque[float]] = defaultdict(
            lambda: deque(maxlen=self._max_samples)
        )
        self._versions: Dict[str, str] = {
            "app_version": "1.0.0",
            "model_version": "xgboost-demand-v1",
            "dataset_version": "india-smart-meter-v1",
        }

    def record_http_request(self, route: str, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self._total_requests += 1
            self._route_counts[route] += 1
            self._route_latencies[route].append(latency_ms)
            if status_code >= 500:
                self._total_errors += 1
                self._route_errors[route] += 1

    def record_subsystem_timing(self, subsystem: str, latency_ms: float) -> None:
        with self._lock:
            self._subsystem_latencies[subsystem].append(latency_ms)

    def set_version_metadata(self, key: str, value: str) -> None:
        with self._lock:
            self._versions[key] = value

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            routes = {}
            for route, count in self._route_counts.items():
                stats = _percentiles(list(self._route_latencies[route]))
                routes[route] = {
                    "requests": count,
                    "errors": self._route_errors[route],
                    **stats,
                }
            subsystems = {
                name: _percentiles(list(samples))
                for name, samples in self._subsystem_latencies.items()
            }
            error_rate = (
                round((self._total_errors / self._total_requests) * 100.0, 2)
                if self._total_requests > 0
                else 0.0
            )
            return {
                "started_at": self._started_at,
                "total_requests": self._total_requests,
                "total_errors": self._total_errors,
                "error_rate_pct": error_rate,
                "versions": dict(self._versions),
                "routes": routes,
                "subsystems": subsystems,
            }

    def reset(self) -> None:
        with self._lock:
            self._total_requests = 0
            self._total_errors = 0
            self._route_counts.clear()
            self._route_errors.clear()
            self._route_latencies.clear()
            self._subsystem_latencies.clear()


_collector = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    return _collector


class TimedOperation:
    """Context manager to record subsystem latency in MetricsCollector."""

    def __init__(self, subsystem: str):
        self.subsystem = subsystem
        self._start = 0.0

    def __enter__(self):
        self._start = time.perf_counter()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed_ms = (time.perf_counter() - self._start) * 1000.0
        _collector.record_subsystem_timing(self.subsystem, elapsed_ms)
        return False
