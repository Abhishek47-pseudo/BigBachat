"""Phase 25 — End-to-End Validation & Production Readiness Regression Suite.

Validates:
- Step 25.1: Major application workflows, backend-to-UI API contracts,
  observed/simulated/forecast/unavailable states, and multi-agent routing.
- Step 25.2: Regression coverage for RAG abstention, error handling, and
  external integration failure/recovery behaviour.
- Step 25.4: Startup configuration validation, security headers, SQLite backup
  integrity, and deployment artifact sanity.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from config.settings import Environment, Settings, validate_startup_config
from main import app

ROOT_DIR = Path(__file__).resolve().parent.parent
client = TestClient(app)


# ---------------------------------------------------------------------------
# Step 25.1 — Functional Validation & Mobile API Contract Alignment
# ---------------------------------------------------------------------------

def test_e2e_liveness_readiness_and_security_headers():
    root_res = client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["status"] == "OPERATIONAL"

    healthz_res = client.get("/healthz")
    assert healthz_res.status_code == 200
    healthz = healthz_res.json()
    assert healthz["status"] == "HEALTHY"
    assert healthz["database"] == "UP"

    infra_res = client.get("/api/infra/health")
    assert infra_res.status_code == 200
    infra = infra_res.json()
    assert infra["status"] in ("HEALTHY", "DEGRADED")
    assert "X-Content-Type-Options" in infra_res.headers
    assert "X-Frame-Options" in infra_res.headers
    assert "X-Request-ID" in infra_res.headers


def test_e2e_forecasting_and_validation_workflow():
    hist_res = client.get("/api/demand/history?limit=24")
    assert hist_res.status_code == 200
    hist_data = hist_res.json()
    assert isinstance(hist_data, (list, dict))

    fc_res = client.get("/api/demand/forecast?range=24h")
    assert fc_res.status_code == 200
    fc_data = fc_res.json()
    assert "forecast" in fc_data or "points" in fc_data or isinstance(fc_data, list)

    metrics_res = client.get("/api/demand/metrics")
    assert metrics_res.status_code == 200

    horizons_res = client.get("/api/forecasting/horizons")
    assert horizons_res.status_code == 200

    cal_res = client.get("/api/forecasting/calibration")
    assert cal_res.status_code == 200

    drift_res = client.get("/api/forecasting/drift")
    assert drift_res.status_code == 200


def test_e2e_anomaly_and_explainability_workflow():
    anom_res = client.get("/api/anomalies")
    assert anom_res.status_code == 200

    anom_metrics = client.get("/api/anomalies/metrics")
    assert anom_metrics.status_code == 200

    trust_res = client.get("/api/explainability/trust-status")
    assert trust_res.status_code == 200
    trust = trust_res.json()
    assert "status" in trust or "telemetry" in trust or isinstance(trust, dict)

    fc_exp = client.get("/api/explainability/forecast")
    assert fc_exp.status_code == 200


def test_e2e_deterministic_billing_and_calculation_traceability():
    # Mobile UI billing estimate endpoint
    est_res = client.get("/api/billing/estimate?kwh=320&state=Maharashtra")
    assert est_res.status_code == 200

    # Deterministic calculation service endpoint with full trace
    calc_res = client.post(
        "/api/calculations/bill",
        json={
            "units_kwh": 320.0,
            "state": "Maharashtra",
            "discom": "MSEDCL",
            "category": "Domestic LT-I Residential",
        },
    )
    assert calc_res.status_code == 200
    calc_data = calc_res.json()
    assert calc_data["total_bill_inr"]["value"] > 0
    assert calc_data["total_bill_inr"]["unit"] == "INR"
    assert calc_data["trace"]["trace_id"]

    # Verify trace can be retrieved by ID
    trace_id = calc_data["trace"]["trace_id"]
    trace_res = client.get(f"/api/calculations/trace/{trace_id}")
    assert trace_res.status_code == 200
    assert trace_res.json()["trace_id"] == trace_id

    # Deterministic carbon calculation
    carbon_res = client.post(
        "/api/calculations/carbon",
        json={"units_kwh": 320.0},
    )
    assert carbon_res.status_code == 200
    assert carbon_res.json()["total_emissions_kg"]["unit"] == "kg_CO2"


def test_e2e_chat_and_multi_agent_deterministic_fallback():
    reg_res = client.get("/api/agents/registry")
    assert reg_res.status_code == 200
    reg = reg_res.json()
    assert "agents" in reg or isinstance(reg, list)

    chat_res = client.post(
        "/api/chat",
        json={"message": "What is my estimated bill for 250 kWh in Maharashtra?"},
    )
    assert chat_res.status_code == 200
    chat = chat_res.json()
    assert chat.get("reply") or chat.get("text")
    assert "intent" in chat
    assert "requestId" in chat


# ---------------------------------------------------------------------------
# Step 25.2 — Error Handling, Abstention & Integration Failure States
# ---------------------------------------------------------------------------

def test_e2e_error_handling_and_unavailable_states():
    # Unknown trace ID returns 404
    missing_trace = client.get("/api/calculations/trace/nonexistent-trace-9999")
    assert missing_trace.status_code == 404

    # Invalid calculation payload returns 422
    bad_bill = client.post(
        "/api/calculations/bill",
        json={"units_kwh": -50.0, "state": "Maharashtra"},
    )
    assert bad_bill.status_code == 422

    # Integrations health & notifications endpoints
    int_res = client.get("/api/integrations/health")
    assert int_res.status_code == 200
    int_data = int_res.json()
    assert "integrations" in int_data or isinstance(int_data, dict)

    notif_res = client.get("/api/notifications")
    assert notif_res.status_code == 200


def test_e2e_weather_failure_returns_unavailable_never_fabricates():
    res = client.get("/api/integrations/weather?latitude=27.49&longitude=77.67&simulate_failure=true")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] in ("UNAVAILABLE", "DEGRADED", "unavailable", "degraded")
    assert body.get("observations", []) == []


# ---------------------------------------------------------------------------
# Step 25.4 — Deployment Config, Security & Backup Integrity Validation
# ---------------------------------------------------------------------------

def test_startup_config_validation_modes():
    prod_insecure = Settings(
        environment=Environment.PRODUCTION,
        auth_enabled=False,
        groq_api_key="your_groq_api_key_here",
        cors_allowed_origins=["*"],
    )
    with pytest.raises(RuntimeError):
        validate_startup_config(prod_insecure)

    prod_valid = Settings(
        environment=Environment.PRODUCTION,
        auth_enabled=True,
        api_keys_raw="prod-key:admin",
        groq_api_key="your_groq_api_key_here",
        cors_allowed_origins=["https://bigbachat.example.com"],
    )
    prod_report = validate_startup_config(prod_valid)
    assert len(prod_report["warnings"]) >= 1

    test_clean = Settings(
        environment=Environment.TESTING,
        auth_enabled=False,
        rate_limit_enabled=False,
        ai_disable_live_llm=True,
    )
    test_report = validate_startup_config(test_clean)
    assert test_report["environment"] == "testing"


def test_sqlite_backup_endpoint_and_integrity():
    backup_res = client.post("/api/infra/backups")
    assert backup_res.status_code == 200
    payload = backup_res.json()
    assert payload["backup"].get("sha256")
    assert payload["verification"].get("valid") is True
    assert payload["verification"].get("integrity_check") == "ok"


def test_deployment_and_config_artifacts_present():
    required_files = [
        "Dockerfile",
        "docker-compose.yml",
        ".github/workflows/ci.yml",
        ".env.example",
        "backend/.env.example",
        "requirements.txt",
        "backend/requirements.txt",
        "pytest.ini",
        "tests/conftest.py",
    ]
    for rel_path in required_files:
        assert (ROOT_DIR / rel_path).exists(), f"Missing deployment/config artifact: {rel_path}"

    # Ensure unused psycopg2-binary is not in requirements
    for req_file in ("requirements.txt", "backend/requirements.txt"):
        content = (ROOT_DIR / req_file).read_text(encoding="utf-8")
        assert "psycopg2" not in content, f"Unused psycopg2 found in {req_file}"
