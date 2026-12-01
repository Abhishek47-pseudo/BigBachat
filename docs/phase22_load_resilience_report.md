# Phase 22 — Load & Resilience Benchmark Report

**Generated:** 2026-12-01T15:01:28.948032+00:00
**Mode:** `ENVIRONMENT=testing`, `AI_DISABLE_LIVE_LLM=true` (deterministic fallback active)

## 1. Concurrent API & Forecasting Benchmarks

| Endpoint | Requests | Workers | Wall Time (ms) | Avg (ms) | p50 (ms) | p95 (ms) | Max (ms) | Statuses |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `/api/infra/health` | 30 | 10 | 272.92 | 84.5 | 84.83 | 114.83 | 119.18 | `{200: 30}` |
| `/api/demand/history` | 12 | 4 | 3362.17 | 1104.67 | 1044.35 | 1333.87 | 1337.26 | `{200: 12}` |
| `/api/metrics` | 16 | 8 | 4341.9 | 2052.83 | 2051.91 | 2249.41 | 2272.39 | `{200: 16}` |

## 2. LLM Provider Failure & Fallback Resilience

- `/api/chat` with live LLM disabled returned HTTP `200` in `3996.87 ms`.
- System remained operational with deterministic RAG/calculator fallback.

## 3. Infrastructure Readiness Summary

- SQLite WAL mode + `busy_timeout=5000` enabled for concurrent read/write stability.
- Managed schema migrations (`schema_migrations`) and composite `(meter_id, timestamp)` indexes active.
- Automated SQLite online backup + SHA-256 + `PRAGMA integrity_check` verified.
- Restricted CORS, security headers, sliding-window rate limiter, RBAC auth, and JSON log redaction active.
