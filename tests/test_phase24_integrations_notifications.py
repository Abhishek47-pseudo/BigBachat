"""Phase 24 — External Integrations, Telemetry Gateway & Intelligent Notifications Tests."""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

ROOT_DIR = os.path.dirname(os.path.dirname(__file__))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import app  # noqa: E402
from schemas.integrations import (  # noqa: E402
    DeviceRegistrationRequest,
    TariffIngestionPayload,
    TariffSlabSchema,
    WeatherObservation,
)
from schemas.notifications import NotificationEvaluateRequest, NotificationPreferences  # noqa: E402
from services.integrations.tariff_integration import OfficialTariffIntegrationService  # noqa: E402
from services.integrations.telemetry_gateway import TelemetryGatewayService  # noqa: E402
from services.integrations.weather_integration import (  # noqa: E402
    OpenMeteoWeatherAdapter,
    align_weather_with_demand,
    evaluate_weather_forecast_impact,
)
from services.notification_engine import IntelligentNotificationEngine  # noqa: E402


# ---------------------------------------------------------------------------
# Step 24.1 — Official Tariff Integration
# ---------------------------------------------------------------------------

def test_tariff_ingestion_validation_and_manual_review(tmp_path):
    store = tmp_path / "tariff_registry.json"
    svc = OfficialTariffIntegrationService(store_path=str(store))

    assert len(svc.list_sources()) >= 4

    # High-confidence valid tariff -> auto-activated & supersedes previous active
    valid_payload = TariffIngestionPayload(
        authority="MERC",
        state="Maharashtra",
        discom="MSEDCL",
        category="Domestic LT-I Residential",
        order_id="MERC/Order-2025/101",
        effective_from="2025-04-01",
        effective_to="2026-03-31",
        slabs=[
            TariffSlabSchema(min_units=0, max_units=100, rate_per_kwh=3.50),
            TariffSlabSchema(min_units=101, max_units=300, rate_per_kwh=7.60),
        ],
        fixed_charge_single_phase=125.0,
        source_url="https://merc.gov.in/tariff/orders/FY26_Domestic_LT.pdf",
        confidence=0.95,
    )
    rec = svc.ingest_tariff(valid_payload)
    assert rec.status == "active"
    assert rec.checksum
    active = svc.get_active_tariff("Maharashtra", "MSEDCL", "Domestic LT-I Residential")
    assert active is not None
    assert active.order_id == "MERC/Order-2025/101"

    # Low-confidence tariff -> pending_review -> manual approve
    low_conf = valid_payload.model_copy(
        update={"order_id": "MERC/Order-2025/102", "confidence": 0.65}
    )
    pending = svc.ingest_tariff(low_conf)
    assert pending.status == "pending_review"
    approved = svc.review_revision(pending.revision_id, "approve", "Verified against MERC PDF")
    assert approved.status == "active"

    # Overlapping slabs -> validation_errors & cannot be approved
    bad_payload = valid_payload.model_copy(
        update={
            "order_id": "MERC/Order-2025/BAD",
            "slabs": [
                TariffSlabSchema(min_units=0, max_units=150, rate_per_kwh=3.5),
                TariffSlabSchema(min_units=100, max_units=300, rate_per_kwh=7.0),
            ],
        }
    )
    bad_rec = svc.ingest_tariff(bad_payload)
    assert bad_rec.status == "pending_review"
    assert len(bad_rec.validation_errors) >= 1
    with pytest.raises(ValueError):
        svc.review_revision(bad_rec.revision_id, "approve")


# ---------------------------------------------------------------------------
# Step 24.2 — Weather Integration & Forecast Impact
# ---------------------------------------------------------------------------

def test_weather_failure_does_not_fabricate_and_alignment_evaluation():
    adapter = OpenMeteoWeatherAdapter(timeout_seconds=2.0, max_retries=0)
    failed = adapter.fetch_hourly_weather(simulate_failure=True)
    assert failed["status"] == "UNAVAILABLE"
    assert failed["observations"] == []
    assert "No values fabricated" in failed["error_message"]

    base_dt = datetime(2026, 5, 1, 0, 0, tzinfo=timezone.utc)
    demand_pts = []
    weather_obs = []
    for h in range(48):
        ts = (base_dt + timedelta(hours=h)).isoformat()
        # Non-periodic heatwave temperature shift across days so temporal-only model cannot capture it
        temp = 26.0 + (0.35 * h if h >= 24 else 0.0) + (2.0 if h % 3 == 0 else -1.0)
        hum = 50.0 + (5.0 if h % 4 == 0 else -3.0)
        demand = 5000.0 + 120.0 * temp
        demand_pts.append({"timestamp": ts, "demand_mw": demand})
        weather_obs.append(
            WeatherObservation(
                timestamp=ts,
                temperature_c=temp,
                humidity_pct=hum,
                source="open_meteo",
                data_type="observed",
            )
        )

    aligned = align_weather_with_demand(demand_pts, weather_obs)
    assert len(aligned) == 48
    assert all(a.alignment_status == "exact" for a in aligned)

    eval_res = evaluate_weather_forecast_impact(aligned)
    assert eval_res["status"] == "COMPLETED"
    assert "without_weather" in eval_res
    assert "with_weather" in eval_res
    assert eval_res["with_weather"]["mae"] <= eval_res["without_weather"]["mae"]


# ---------------------------------------------------------------------------
# Steps 24.3 & 24.4 — Telemetry Gateway & Smart-Meter Prototype
# ---------------------------------------------------------------------------

def test_telemetry_gateway_isolation_auth_and_smart_meter(tmp_path):
    store = tmp_path / "telemetry_devices.json"
    gw = TelemetryGatewayService(store_path=str(store), pilot_max_live_devices=2)

    sim_reg = gw.register_device(
        DeviceRegistrationRequest(
            device_id="SIM-MTR-01",
            provider="BigBachat-Sim",
            protocol="simulated",
            environment="simulated",
        )
    )
    sim_token = sim_reg["api_token"]

    # Environment isolation violation
    with pytest.raises(ValueError, match="Environment isolation"):
        gw.ingest_reading(
            device_id="SIM-MTR-01",
            raw_payload={"energy_kwh": 1.2, "power_kw": 2.4, "timestamp": "2026-05-01T10:00:00Z"},
            device_token=sim_token,
            declared_environment="live",
        )

    # Smart-meter DLMS/COSEM OBIS prototype
    live_reg = gw.register_device(
        DeviceRegistrationRequest(
            device_id="SM-DLMS-01",
            provider="Genus-SmartMeter",
            protocol="dlms_cosem",
            environment="live",
        )
    )
    live_token = live_reg["api_token"]

    res = gw.ingest_reading(
        device_id="SM-DLMS-01",
        raw_payload={
            "timestamp": "2026-05-01T10:15:00Z",
            "1-0:1.8.0": 3.45,
            "1-0:1.7.0": 2.10,
            "1-0:32.7.0": 231.5,
            "1-0:14.7.0": 50.01,
        },
        device_token=live_token,
        declared_environment="live",
    )
    assert res["accepted"] is True
    assert res["environment"] == "live"
    assert res["reading"]["energy_kwh"] == 3.45
    assert res["reading"]["quality_flag"] == "valid"

    # Duplicate timestamp rejected
    with pytest.raises(ValueError, match="Duplicate telemetry timestamp"):
        gw.ingest_reading(
            device_id="SM-DLMS-01",
            raw_payload={"timestamp": "2026-05-01T10:15:00Z", "1-0:1.8.0": 3.45, "1-0:1.7.0": 2.10},
            device_token=live_token,
        )

    # Invalid token rejected
    with pytest.raises(PermissionError):
        gw.ingest_reading(
            device_id="SM-DLMS-01",
            raw_payload={"timestamp": "2026-05-01T10:30:00Z", "1-0:1.8.0": 3.60, "1-0:1.7.0": 2.15},
            device_token="wrong-token",
        )

    # Pilot cap enforced (max 2 live devices)
    gw.register_device(
        DeviceRegistrationRequest(device_id="SM-DLMS-02", provider="L&T", protocol="mqtt_json", environment="live")
    )
    with pytest.raises(ValueError, match="pilot cap reached"):
        gw.register_device(
            DeviceRegistrationRequest(device_id="SM-DLMS-03", provider="L&T", protocol="mqtt_json", environment="live")
        )


# ---------------------------------------------------------------------------
# Step 24.5 — Intelligent Notification Engine
# ---------------------------------------------------------------------------

def test_notification_engine_thresholds_dedup_and_quiet_hours(tmp_path):
    engine = IntelligentNotificationEngine(store_dir=str(tmp_path / "notifs"))
    engine.update_preferences(
        NotificationPreferences(
            consumption_change_threshold_pct=20.0,
            budget_limit_inr=2000.0,
            budget_warning_pct=80.0,
            forecast_deviation_threshold_pct=15.0,
            anomaly_z_threshold=2.5,
            cooldown_minutes=60,
            quiet_hours_enabled=True,
            quiet_hours_start=22,
            quiet_hours_end=7,
        )
    )

    # During quiet hours (23:00): non-critical warning suppressed, critical emitted
    q_res = engine.evaluate(
        NotificationEvaluateRequest(
            region="Mathura",
            consumption_change_pct=25.0,  # warning -> suppressed in quiet hours
            projected_bill_inr=2200.0,    # 110% -> critical -> emitted
            hour_of_day=23,
        )
    )
    assert len(q_res["emitted"]) == 1
    assert q_res["emitted"][0]["category"] == "budget_limit"
    assert any(s["reason"] == "quiet_hours" for s in q_res["suppressed"])

    # Outside quiet hours (14:00): warning emitted, duplicate critical suppressed by cooldown
    day_res = engine.evaluate(
        NotificationEvaluateRequest(
            region="Mathura",
            consumption_change_pct=25.0,
            projected_bill_inr=2200.0,
            anomaly_z_score=3.1,
            hour_of_day=14,
        )
    )
    emitted_cats = {n["category"] for n in day_res["emitted"]}
    assert "consumption_change" in emitted_cats
    assert "unusual_pattern" in emitted_cats
    assert any(s["reason"] == "cooldown_deduplication" for s in day_res["suppressed"])

    notif_id = day_res["emitted"][0]["notification_id"]
    acked = engine.acknowledge(notif_id)
    assert acked["acknowledged"] is True


# ---------------------------------------------------------------------------
# Step 24.6 — API Endpoints & Health Monitoring
# ---------------------------------------------------------------------------

def test_phase24_api_endpoints():
    client = TestClient(app)

    health = client.get("/api/integrations/health")
    assert health.status_code == 200
    body = health.json()
    assert "overall_state" in body
    assert len(body["integrations"]) >= 3

    sources = client.get("/api/integrations/tariffs/sources")
    assert sources.status_code == 200
    assert len(sources.json()["sources"]) >= 4

    weather_fail = client.get("/api/integrations/weather?simulate_failure=true")
    assert weather_fail.status_code == 200
    assert weather_fail.json()["status"] == "UNAVAILABLE"

    prefs = client.get("/api/notifications/preferences")
    assert prefs.status_code == 200
    assert "quiet_hours_start" in prefs.json()

    eval_resp = client.post(
        "/api/notifications/evaluate",
        json={"region": "API-Test", "forecast_deviation_pct": 22.5, "hour_of_day": 12},
    )
    assert eval_resp.status_code == 200
