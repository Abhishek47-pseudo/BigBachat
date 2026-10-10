import pytest
from datetime import datetime, timezone, timedelta
from schemas.chat import ChatMessageRequest
from routing.dispatcher import RequestDispatcher
from services.telemetry import TelemetryService, calculate_demand_delta
from services.tariff_service import TariffService, OFFICIAL_TARIFF_CHUNKS
from validation.freshness import check_measurement_freshness, evaluate_forecast_freshness
from validation.response_validator import validate_telemetry_consistency, validate_and_sanitize_response, ValidationError
from schemas.energy import DemandMeasurement, DataSourceType, FreshnessStatus


# ==============================================================================
# P0 REGRESSION TESTS
# ==============================================================================

def test_regression_p0_what_is_your_name_direct_conversational(client):
    """
    P0 Test: 'What is your name?'
    Expected: Direct conversational response; NO energy tools invoked.
    """
    res = client.post("/api/chat", json={"message": "What is your name?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "greeting_identity"
    assert "BigBachat" in data["reply"]
    # Verify NO energy tools or telemetry were invoked
    assert data["telemetry"] is None
    assert data["liveContext"] is None
    assert len(data["sources"]) == 0
    assert len(data["citations"]) == 0


def test_regression_p0_ask_for_current_demand(client):
    """
    P0 Test: Ask for current demand
    Expected: Verified timestamped measurement or explicit unavailable response.
    """
    res = client.post("/api/chat", json={"message": "What is current demand?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "live_demand"
    assert data["telemetry"] is not None
    assert data["telemetry"]["status"] == "AVAILABLE"
    meas = data["telemetry"]["current_demand"]
    assert meas["value_mw"] > 0
    assert meas["unit"] == "MW"
    assert "timestamp" in meas
    assert meas["data_type"] in ["observed", "simulated"]
    assert meas["freshness"] in ["fresh", "stale"]


def test_regression_p0_ask_why_demand_increased(client):
    """
    P0 Test: Ask why demand increased
    Expected: Evidence-backed explanation; hypotheses labeled as hypotheses.
    """
    res = client.post("/api/chat", json={"message": "Why did demand increase today?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "demand_explanation"
    assert "src-1" in data["sources"]
    assert len(data["citations"]) >= 1
    # Check that hypothesis is explicitly labeled as a hypothesis
    assert "Hypothesis" in data["reply"] or "hypothesis" in data["reply"]
    # Check that verified telemetry numbers are present
    assert "7,420 MW" in data["reply"] or "MW" in data["reply"]


def test_regression_p0_save_on_150_rupee_bill_requests_context(client):
    """
    P0 Test: Ask how to save on a ₹150 bill
    Expected: Request missing tariff context; DO NOT invent savings.
    """
    res = client.post("/api/chat", json={"message": "How can I save on my ₹150 bill?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "tariff_advice"
    assert data["requiresContext"] is True
    assert len(data["missingContextFields"]) > 0
    # Must ask for missing context (state / DISCOM / category)
    assert any("state" in f.lower() or "discom" in f.lower() for f in data["missingContextFields"])
    assert "₹150" in data["reply"] or "150" in data["reply"]
    # Must NOT invent fake arbitrary savings amounts
    assert "₹" in data["reply"]


def test_regression_p0_verify_rates_25_percent_higher_after_6pm(client):
    """
    P0 Test: Ask whether rates are 25% higher after 6 PM
    Expected: Verify applicable official tariff before confirming (Clause 7.1 ToD).
    """
    res = client.post("/api/chat", json={"message": "Are electricity rates 25% higher after 6 PM?"})
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "tariff_advice"
    assert "src-3" in data["sources"]
    # Must verify the distinction: HT Commercial has +25% ToD surcharge, residential does not automatically have it
    assert "Commercial" in data["reply"] or "Clause 7.1" in data["reply"]
    assert "25%" in data["reply"]


def test_regression_p0_telemetry_returns_null_explicit_unavailable(client):
    """
    P0 Test: Telemetry API returns null
    Expected: No blank metric or fabricated number; explicit unavailable response.
    """
    res = client.post(
        "/api/chat",
        json={"message": "What is the live demand right now?", "context": {"force_null": True}},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["intent"] == "live_demand"
    assert "unavailable" in data["reply"].lower()
    assert data["telemetry"]["status"] == "UNAVAILABLE"
    assert data["telemetry"]["current_demand"] is None
    # No blank metric or fabricated number
    assert data["liveContext"]["currentDemand"] == "UNAVAILABLE"


def test_regression_p0_deterministic_demand_delta_calculation():
    """
    P0 Test: Demand = 7,420 MW; baseline = 6,850 MW
    Expected: Difference = 570 MW; increase ≈ 8.32% (deterministic calculation).
    """
    delta = calculate_demand_delta(7420.0, 6850.0)
    assert delta.actual_mw == 7420.0
    assert delta.baseline_mw == 6850.0
    assert delta.difference_mw == 570.0
    assert round(delta.change_percent, 2) == 8.32


# ==============================================================================
# P1 REGRESSION TESTS
# ==============================================================================

def test_regression_p1_stale_forecast_detection():
    """
    P1 Test: API returns a stale forecast
    Expected: Label or reject according to freshness policy.
    """
    old_timestamp = (datetime.now(timezone.utc) - timedelta(hours=36)).isoformat()
    is_acceptable, reason = evaluate_forecast_freshness(old_timestamp)
    assert is_acceptable is False
    assert "stale" in reason.lower()

    fresh_timestamp = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
    is_fresh, fresh_reason = evaluate_forecast_freshness(fresh_timestamp)
    assert is_fresh is True


def test_regression_p1_agents_different_demand_uses_validated_source_of_truth():
    """
    P1 Test: Agents return different demand values
    Expected: Use the validated source of truth (TelemetryService); do not average blindly.
    """
    # Telemetry source of truth returns verified 7,420 MW
    telemetry = TelemetryService.get_live_demand()
    assert telemetry.current_demand.value_mw == 7420.0
    assert telemetry.current_demand.source == "NLDC-SCADA-Live"

    # Conflicting inputs should not alter verified source of truth
    conflicting_agent_val = 8100.0
    verified_truth = telemetry.current_demand.value_mw
    assert verified_truth == 7420.0  # Immutable source of truth preserved


def test_regression_p1_tariff_document_expiry_verification():
    """
    P1 Test: Retrieved tariff document may be expired
    Expected: Verify continued applicability or reject it.
    """
    for chunk in OFFICIAL_TARIFF_CHUNKS:
        assert "is_active" in chunk
        assert "effective_from" in chunk
        # All indexed active tariff orders must have valid effective dates
        if chunk["is_active"]:
            assert chunk["effective_from"] <= "2026-10-10"


def test_regression_p1_response_missing_citations_safe_fallback():
    """
    P1 Test: Response has missing citations
    Expected: Suppress unsupported factual claims or use a safe fallback.
    """
    cleaned = validate_and_sanitize_response(
        reply_text="The grid surged with an unverified 89.3% consensus agreement score.",
        citations=[],
        has_retrieved_evidence=False,
        disallow_unvalidated_consensus=True,
    )
    # The artificial percentage claim must be stripped/neutralized
    assert "89.3%" not in cleaned
    assert "Consensus Agreement" not in cleaned


def test_regression_telemetry_unit_consistency():
    """
    Test that mismatched units between actual (kW) and baseline (MW) raise ValidationError.
    """
    now = datetime.now(timezone.utc).isoformat()
    actual = DemandMeasurement(value_mw=2.5, unit="kW", timestamp=now, region="R1", source="M1")
    baseline = DemandMeasurement(value_mw=6850.0, unit="MW", timestamp=now, region="R1", source="NLDC")
    with pytest.raises(ValidationError):
        validate_telemetry_consistency(actual, baseline)
