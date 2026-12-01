# Phase 24 — External Integrations & Intelligent Notifications Guide

## 1. Integration Registry, Sources, Refresh & Freshness Policies

| Integration ID | Category | Authoritative Source | Refresh Interval | Freshness Policy | Permissions | Failure Behaviour |
|---|---|---|---:|---:|---|---|
| `official_tariff_registry` | `tariff` | MERC, KERC, UPERC, DERC Tariff Orders | 1440 min (24h) | 10080 min (7d) | `read_only`, `ingest` | Retains last verified active tariff; flags `STALE`/`UNAVAILABLE`; low-confidence or invalid slabs routed to `pending_review`. |
| `open_meteo_weather` | `weather` | Open-Meteo Forecast API (`https://api.open-meteo.com/v1/forecast`) | 60 min | 90 min | `read_only` | Retries with backoff; on failure returns `status="UNAVAILABLE"` and never fabricates weather values. |
| `telemetry_gateway` | `telemetry` / `smart_meter` | Simulated, REST Webhook, DLMS/COSEM, MQTT-JSON, Modbus-TCP | 15 min | 15 min | `read_only`, `ingest` | Enforces device token auth, consent, environment isolation (`simulated` vs `live`), duplicate rejection, and pilot device cap (`SMART_METER_PILOT_MAX_DEVICES=10`). |

## 2. API Endpoints

### External Integrations (`/api/integrations`)
- `GET /api/integrations/health` — Overall state (`HEALTHY`, `DEGRADED`, `STALE`, `UNAVAILABLE`), latency, success/failure counts, permissions, and freshness.
- `GET /api/integrations/tariffs/sources` — Supported authoritative DISCOM portals.
- `GET /api/integrations/tariffs` — List versioned tariff schedules (`active`, `pending_review`, `superseded`, `rejected`).
- `POST /api/integrations/tariffs/ingest` — Validate and ingest a tariff order with SHA-256 checksum.
- `POST /api/integrations/tariffs/{revision_id}/review` — Approve or reject a pending tariff revision.
- `GET /api/integrations/weather` — Fetch hourly weather variables (`temperature_2m`, `apparent_temperature`, `relative_humidity_2m`, `cloud_cover`, `wind_speed_10m`, `weather_code`).
- `POST /api/integrations/weather/evaluate` — Align weather with demand timestamps and compare MAE/RMSE with and without weather covariates.
- `GET /api/integrations/telemetry/devices` — List registered devices and connectivity (`ONLINE`, `STALE`, `OFFLINE`).
- `POST /api/integrations/telemetry/devices` — Register a simulated or live pilot meter device.
- `POST /api/integrations/telemetry/devices/{device_id}/revoke` — Revoke a device token immediately.
- `POST /api/integrations/telemetry/ingest` — Ingest canonical meter readings with `X-Device-Token`.

### Intelligent Notifications (`/api/notifications`)
- `GET /api/notifications` — List alerts (optional `unread_only=true`).
- `POST /api/notifications/evaluate` — Evaluate consumption change, budget limit, forecast deviation, and anomaly z-score against user thresholds, cooldown deduplication, and quiet hours.
- `POST /api/notifications/{notification_id}/acknowledge` — Acknowledge an alert.
- `GET /api/notifications/preferences` & `PUT /api/notifications/preferences` — Manage thresholds, cooldowns, and quiet hours.
