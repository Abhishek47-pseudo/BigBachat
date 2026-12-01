"""Phase 23 — Explainability & User Experience Tests."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from main import app
from database import Base
from db.migrations import run_migrations
from services.explainability_service import (
    explain_billing_changes,
    explain_forecast,
    get_trust_overview,
    investigate_anomaly,
)
from services.feedback_service import (
    export_reviewed_feedback_for_eval,
    get_feedback_summary,
    redact_pii,
    review_feedback,
    submit_feedback,
)

client = TestClient(app)


def test_forecast_explainability_separates_measured_and_forecast():
    report = explain_forecast(range_val="24h")
    assert report["range"] == "24h"
    assert report["unit"] == "MW"

    measured = report["measuredSeries"]
    forecast = report["forecastSeries"]
    assert len(measured) > 0
    assert len(forecast) > 0
    assert all(pt["observationType"] == "observed" for pt in measured)
    assert all(pt["observationType"] == "predicted" for pt in forecast)
    assert all("uncertaintyWidthMw" in pt for pt in forecast)

    attr = report["featureAttribution"]
    breakdown = attr["influenceBreakdown"]
    assert abs((breakdown["historicalDemandPct"] + breakdown["temporalFeaturesPct"]) - 100.0) <= 0.5
    assert "reliability" in report
    assert 0 <= report["reliability"]["score"] <= 100
    assert report["reliability"]["level"] in {"high", "moderate", "low"}


def test_anomaly_investigation_signals_and_provenance():
    detail = investigate_anomaly({
        "id": "anom-test-01",
        "date": "2026-12-01",
        "time": "20:00",
        "actualDemand": 8900.0,
        "expectedDemand": 6900.0,
        "zScore": 4.2,
        "severity": "High",
    })
    assert detail["anomalyId"] == "anom-test-01"
    assert detail["observationType"] == "observed"
    assert detail["deviationMw"] == 2000.0
    assert detail["deviationPercent"] > 25.0
    assert len(detail["contributingSignals"]) >= 2
    assert detail["feedbackSummary"]["treatedAsGroundTruth"] is False


def test_privacy_aware_feedback_consent_pii_and_eval_export(tmp_path: Path):
    db_path = tmp_path / "test_feedback.db"
    eng = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    mig = run_migrations(eng)
    assert "0004_privacy_aware_feedback" in mig["newly_applied"] or mig["pending_count"] == 0

    # 1. Consent gate rejects storage when consent_granted=False
    denied = submit_feedback(
        target_type="anomaly",
        target_id="anom-100",
        label="expected",
        consent_granted=False,
        db_engine=eng,
    )
    assert denied["accepted"] is False
    assert denied["stored"] is False

    # 2. PII redaction scrubs email, IP, phone, and meter serials
    redacted = redact_pii("Contact john.doe@example.com or 192.168.1.10 for MTR-009123")
    assert "john.doe@example.com" not in redacted
    assert "192.168.1.10" not in redacted
    assert "MTR-009123" not in redacted
    assert "[REDACTED_EMAIL]" in redacted

    # 3. Accepted feedback stays unverified & never ground truth
    stored = submit_feedback(
        target_type="anomaly",
        target_id="anom-100",
        label="unexpected",
        consent_granted=True,
        reason_category="unexplained_surge",
        comment="Saw spike on MTR-001 from 10.0.0.5",
        subject_ref="MTR-001",
        db_engine=eng,
    )
    assert stored["accepted"] is True
    assert stored["stored"] is True
    assert stored["reviewStatus"] == "unverified"
    assert stored["isGroundTruth"] is False

    # Export before review should have 0 records
    export_file = tmp_path / "eval_export.json"
    pre_export = export_reviewed_feedback_for_eval(output_path=str(export_file), db_engine=eng)
    assert pre_export["recordCount"] == 0

    # Review and approve for eval
    rev = review_feedback(stored["feedbackId"], "approved_for_eval", db_engine=eng)
    assert rev["updated"] is True

    post_export = export_reviewed_feedback_for_eval(output_path=str(export_file), db_engine=eng)
    assert post_export["recordCount"] == 1
    exported_data = json.loads(export_file.read_text(encoding="utf-8"))
    assert exported_data["records"][0]["label"] == "unexpected"
    assert "MTR-001" not in (exported_data["records"][0]["comment"] or "")

    summary = get_feedback_summary(target_type="anomaly", target_id="anom-100", db_engine=eng)
    assert summary["totalFeedback"] == 1
    assert summary["treatedAsGroundTruth"] is False


def test_trust_overview_and_billing_explainability():
    trust = get_trust_overview(meter_id="MTR-001")
    source_ids = {s["id"] for s in trust["sources"]}
    assert "smart_meter_telemetry" in source_ids
    assert "demand_forecaster" in source_ids
    assert "external_weather_grid" in source_ids
    assert "observed" in trust["observationLegend"]
    assert "simulated" in trust["observationLegend"]
    assert "predicted" in trust["observationLegend"]

    bill_exp = explain_billing_changes(meter_id="MTR-001", budget_cap=2500.0)
    assert bill_exp["meterId"] == "MTR-001"
    assert bill_exp["observationType"] == "predicted"
    assert len(bill_exp["drivers"]) >= 2
    assert "summaryExplanation" in bill_exp


def test_phase23_api_endpoints():
    r_fc = client.get("/api/explainability/forecast?range=24h")
    assert r_fc.status_code == 200
    assert "featureAttribution" in r_fc.json()

    r_anom = client.post(
        "/api/explainability/anomaly/analyze",
        json={
            "id": "api-anom-1",
            "time": "19:00",
            "actualDemand": 8200.0,
            "expectedDemand": 6800.0,
            "zScore": 3.5,
            "severity": "High",
        },
    )
    assert r_anom.status_code == 200
    assert r_anom.json()["anomalyId"] == "api-anom-1"

    r_trust = client.get("/api/explainability/trust-status?meter_id=MTR-001")
    assert r_trust.status_code == 200
    assert len(r_trust.json()["sources"]) >= 4

    r_bill = client.get("/api/explainability/billing?meter_id=MTR-001&budget_cap=2500")
    assert r_bill.status_code == 200
    assert "drivers" in r_bill.json()

    r_fb = client.post(
        "/api/feedback",
        json={
            "targetType": "forecast",
            "targetId": "fc-24h",
            "label": "helpful",
            "consentGranted": True,
            "comment": "Clear peak explanation",
        },
    )
    assert r_fb.status_code == 200
    assert r_fb.json()["stored"] is True
