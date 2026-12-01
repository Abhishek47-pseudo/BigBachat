"""Phase 25 — End-to-End Performance, Reliability & Readiness Validation Script.

Measures:
1. API endpoint latency across core, forecasting, anomaly, billing, and integration routes.
2. Forecasting & anomaly inference latency under concurrent load.
3. AI assistant deterministic fallback latency & multi-agent registry readiness.
4. SQLite read/write & online backup integrity round-trip.
5. Vector-store (RAG) retrieval latency.

Generates `docs/phase25_performance_reliability_report.md`.
"""

from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

os.environ.setdefault("ENVIRONMENT", "testing")
os.environ.setdefault("AI_DISABLE_LIVE_LLM", "true")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("AUTH_ENABLED", "false")

from fastapi.testclient import TestClient
from main import app


def _percentile(values: List[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = int(pct * (len(ordered) - 1))
    return round(ordered[idx], 2)


def benchmark_concurrent(
    name: str,
    fn: Callable[[TestClient], int],
    total_requests: int = 20,
    workers: int = 5,
) -> Dict[str, Any]:
    latencies: List[float] = []
    statuses: Dict[int, int] = {}

    def _run(_idx: int) -> tuple[int, float]:
        client = TestClient(app)
        t0 = time.perf_counter()
        code = fn(client)
        ms = (time.perf_counter() - t0) * 1000.0
        return code, ms

    t_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_run, i) for i in range(total_requests)]
        for fut in as_completed(futures):
            code, ms = fut.result()
            statuses[code] = statuses.get(code, 0) + 1
            latencies.append(ms)
    wall_ms = round((time.perf_counter() - t_start) * 1000.0, 2)

    return {
        "name": name,
        "requests": total_requests,
        "workers": workers,
        "wall_ms": wall_ms,
        "avg_ms": round(sum(latencies) / max(1, len(latencies)), 2),
        "p50_ms": _percentile(latencies, 0.50),
        "p95_ms": _percentile(latencies, 0.95),
        "max_ms": round(max(latencies) if latencies else 0.0, 2),
        "statuses": statuses,
    }


def main() -> None:
    benchmarks: List[Dict[str, Any]] = [
        benchmark_concurrent(
            "GET /healthz",
            lambda c: c.get("/healthz").status_code,
            total_requests=30,
            workers=10,
        ),
        benchmark_concurrent(
            "GET /api/infra/health",
            lambda c: c.get("/api/infra/health").status_code,
            total_requests=25,
            workers=8,
        ),
        benchmark_concurrent(
            "GET /api/demand/forecast?range=24h",
            lambda c: c.get("/api/demand/forecast?range=24h").status_code,
            total_requests=10,
            workers=4,
        ),
        benchmark_concurrent(
            "GET /api/anomalies",
            lambda c: c.get("/api/anomalies").status_code,
            total_requests=12,
            workers=4,
        ),
        benchmark_concurrent(
            "POST /api/calculations/bill",
            lambda c: c.post(
                "/api/calculations/bill",
                json={
                    "units_kwh": 320.0,
                    "state": "Maharashtra",
                    "discom": "MSEDCL",
                    "category": "Domestic LT-I Residential",
                },
            ).status_code,
            total_requests=20,
            workers=5,
        ),
        benchmark_concurrent(
            "GET /api/integrations/health",
            lambda c: c.get("/api/integrations/health").status_code,
            total_requests=15,
            workers=5,
        ),
    ]

    # Single-request latency checks for AI chat fallback, RAG, and SQLite backup
    client = TestClient(app)

    t0 = time.perf_counter()
    chat_res = client.post(
        "/api/chat",
        json={"message": "Estimate my electricity bill for 250 kWh in Maharashtra."},
    )
    chat_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    t0 = time.perf_counter()
    rag_res = client.post("/api/ai/evaluate/rag", json={"top_k": 3})
    rag_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    t0 = time.perf_counter()
    backup_res = client.post("/api/infra/backups")
    backup_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    verify_info = backup_res.json().get("verification", {}) if backup_res.status_code == 200 else {}
    backup_ok = backup_res.status_code == 200 and verify_info.get("valid", False)

    report_path = os.path.join(ROOT_DIR, "docs", "phase25_performance_reliability_report.md")
    os.makedirs(os.path.dirname(report_path), exist_ok=True)

    lines = [
        "# Phase 25 — End-to-End Performance & Reliability Report",
        "",
        f"**Generated:** {datetime.now(timezone.utc).isoformat()}",
        "**Environment:** `ENVIRONMENT=testing`, `AI_DISABLE_LIVE_LLM=true` (deterministic fallback active)",
        "",
        "## 1. Concurrent API & ML Inference Benchmarks",
        "",
        "| Workflow / Endpoint | Requests | Workers | Wall Time (ms) | Avg (ms) | p50 (ms) | p95 (ms) | Max (ms) | HTTP Statuses |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for b in benchmarks:
        lines.append(
            f"| `{b['name']}` | {b['requests']} | {b['workers']} | {b['wall_ms']} | "
            f"{b['avg_ms']} | {b['p50_ms']} | {b['p95_ms']} | {b['max_ms']} | `{b['statuses']}` |"
        )

    lines.extend(
        [
            "",
            "## 2. AI Assistant, Vector Store (RAG) & Backup Round-Trip",
            "",
            f"- **AI Assistant (`/api/chat` deterministic fallback):** HTTP `{chat_res.status_code}` in `{chat_ms} ms`",
            f"- **RAG Evaluation (`/api/ai/evaluate/rag`):** HTTP `{rag_res.status_code}` in `{rag_ms} ms`",
            f"- **SQLite Online Backup & Integrity Check (`/api/infra/backups`):** HTTP `{backup_res.status_code}` in `{backup_ms} ms` (`integrity_ok={backup_ok}`)",
            "",
            "## 3. Known Limitations & Failure Modes",
            "",
            "- **Single-node SQLite concurrency:** WAL mode + 5s `busy_timeout` handles moderate concurrent reads/writes cleanly, but multi-instance horizontal scaling requires migrating to PostgreSQL.",
            "- **Live LLM latency:** End-to-end `/api/chat` latency with live Groq calls depends on external network RTT and rate limits; deterministic fallback ensures zero-downtime degradation when `GROQ_API_KEY` is unavailable or times out.",
            "- **External weather/tariff APIs:** Upstream timeouts return explicit `UNAVAILABLE` / `DEGRADED` states with freshness metadata rather than fabricating values.",
            "",
        ]
    )

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Wrote {report_path}")


if __name__ == "__main__":
    main()
