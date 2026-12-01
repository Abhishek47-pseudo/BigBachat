# Phase 25 — End-to-End Performance & Reliability Report

**Generated:** 2026-12-01T18:00:45.166714+00:00
**Environment:** `ENVIRONMENT=testing`, `AI_DISABLE_LIVE_LLM=true` (deterministic fallback active)

## 1. Concurrent API & ML Inference Benchmarks

| Workflow / Endpoint | Requests | Workers | Wall Time (ms) | Avg (ms) | p50 (ms) | p95 (ms) | Max (ms) | HTTP Statuses |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `GET /healthz` | 30 | 10 | 315.56 | 95.66 | 97.3 | 120.47 | 129.51 | `{200: 30}` |
| `GET /api/infra/health` | 25 | 8 | 349.73 | 104.42 | 104.14 | 132.99 | 133.69 | `{200: 25}` |
| `GET /api/demand/forecast?range=24h` | 10 | 4 | 2986.31 | 1068.73 | 1175.25 | 1201.91 | 1217.47 | `{200: 10}` |
| `GET /api/anomalies` | 12 | 4 | 217.4 | 69.04 | 60.66 | 93.77 | 93.84 | `{200: 12}` |
| `POST /api/calculations/bill` | 20 | 5 | 256.11 | 59.23 | 57.1 | 97.08 | 98.85 | `{200: 20}` |
| `GET /api/integrations/health` | 15 | 5 | 151.39 | 47.72 | 46.34 | 61.45 | 63.02 | `{200: 15}` |

## 2. AI Assistant, Vector Store (RAG) & Backup Round-Trip

- **AI Assistant (`/api/chat` deterministic fallback):** HTTP `200` in `15.54 ms`
- **RAG Evaluation (`/api/ai/evaluate/rag`):** HTTP `200` in `4911.86 ms`
- **SQLite Online Backup & Integrity Check (`/api/infra/backups`):** HTTP `200` in `54.9 ms` (`integrity_ok=True`)

## 3. Known Limitations & Failure Modes

- **Single-node SQLite concurrency:** WAL mode + 5s `busy_timeout` handles moderate concurrent reads/writes cleanly, but multi-instance horizontal scaling requires migrating to PostgreSQL.
- **Live LLM latency:** End-to-end `/api/chat` latency with live Groq calls depends on external network RTT and rate limits; deterministic fallback ensures zero-downtime degradation when `GROQ_API_KEY` is unavailable or times out.
- **External weather/tariff APIs:** Upstream timeouts return explicit `UNAVAILABLE` / `DEGRADED` states with freshness metadata rather than fabricating values.
