"""
BigBachat — Master Test Suite for Phase 19: Deterministic Calculations & Numerical Trust
Tests central calculation layer, multi-state tariffs, carbon emissions,
savings simulations, traceability inspection, and numerical consistency validators.
"""

import pytest
import sys
import os

# Ensure backend is on python path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend"))

from schemas.numerical_result import (
    NumericalValue,
    NumericalStatus,
    CalculationTrace,
    DeterministicBillResult,
)
from services.calculations import (
    calculate_tariff_bill,
    lookup_tariff_schedule,
    get_tariff_clarification_response,
    calculate_carbon_metrics,
    DEFAULT_CEA_EMISSION_FACTOR,
    calculate_savings_simulation,
    calculate_demand_metrics,
    aggregate_kwh_to_mw,
    aggregate_mw_to_kwh,
    calculate_forecast_comparison,
    calculate_anomaly_metrics,
    OFFICIAL_TARIFF_REGISTRY,
)
from services.calculation_traceability import (
    register_trace,
    get_trace,
    list_recent_traces,
)
from services.calculation_audit import (
    log_calculation_audit,
    query_calculation_audits,
    compute_input_checksum,
)
from validation.numerical_consistency import (
    validate_and_sanitize_unit_formatting,
    calculate_percentage_change_safe,
    verify_percentage_consistency,
    verify_ai_numerical_claims,
)
from validation.tariff_validation import (
    validate_tariff_schedule_structure,
    validate_billing_input,
)


# ==============================================================================
# 1. Multi-State Deterministic Progressive Tariff Billing
# ==============================================================================
def test_maharashtra_msedcl_tariff_slabs():
    """Verify Maharashtra MSEDCL LT-I progressive calculation to exact paisa."""
    # 50 kWh: all in Slab 1 (0-100 @ 3.36)
    # Energy: 50 * 3.36 = 168.00; Fixed: 115.00; FAC: 50 * 0.38 = 19.00
    # Subtotal: 168 + 115 + 19 = 302.00; Duty 16%: 48.32 -> Total: 350.32
    bill50 = calculate_tariff_bill(50.0, state="Maharashtra", discom="MSEDCL")
    assert bill50.energy_charges_inr.value == 168.00
    assert bill50.fixed_charges_inr.value == 115.00
    assert bill50.fuel_adjustment_charges_inr.value == 19.00
    assert bill50.electricity_duty_inr.value == 48.32
    assert bill50.total_bill_inr.value == 350.32
    assert bill50.slabs_breakdown[0].units_consumed == 50.0
    assert bill50.slabs_breakdown[1].units_consumed == 0.0

    # 150 kWh: Slab 1 (100 @ 3.36 = 336.00), Slab 2 (50 @ 7.34 = 367.00)
    # Energy: 703.00; Fixed: 115.00; FAC: 57.00 -> Subtotal: 875.00; Duty 16%: 140.00 -> Total: 1015.00
    bill150 = calculate_tariff_bill(150.0, state="Maharashtra", discom="MSEDCL")
    assert bill150.energy_charges_inr.value == 703.00
    assert bill150.fixed_charges_inr.value == 115.00
    assert bill150.total_bill_inr.value == 1015.00
    assert bill150.slabs_breakdown[0].is_filled is True
    assert bill150.slabs_breakdown[1].units_consumed == 50.0


def test_up_dvvnl_tariff_slabs():
    """Verify Uttar Pradesh DVVNL Domestic LMV-1 progressive tariff."""
    # 120 kWh: Slab 1 (100 @ 3.50 = 350.00), Slab 2 (20 @ 4.00 = 80.00)
    # Energy: 430.00; Fixed: 110.00; FAC (120 * 0.35 = 42.00) -> Subtotal: 582.00
    # Reg surcharge (4.28%): 24.91; Duty (5.0% on 606.91): 30.35 -> Total: 637.26
    bill_up = calculate_tariff_bill(120.0, state="Uttar Pradesh", discom="DVVNL")
    assert bill_up.state == "Uttar Pradesh"
    assert bill_up.discom == "DVVNL"
    assert bill_up.energy_charges_inr.value == 430.00
    assert bill_up.fixed_charges_inr.value == 110.00
    assert bill_up.total_bill_inr.value > 0


def test_delhi_bses_lifeline_subsidy():
    """Verify Delhi BSES 100% lifeline subsidy for consumption <= 200 kWh."""
    bill_delhi = calculate_tariff_bill(150.0, state="Delhi", discom="BSES Rajdhani")
    assert bill_delhi.state == "Delhi"
    # Energy charges: 150 * 3.00 = 450.00; Subsidies should fully cover energy charges
    assert bill_delhi.subsidies_inr.value == 450.00
    # Consumer only pays base charges and statutory surcharges
    assert bill_delhi.total_bill_inr.value < 100.00


def test_karnataka_bescom_tariff():
    """Verify Karnataka BESCOM 2-tier residential tariff schedule."""
    bill_kar = calculate_tariff_bill(120.0, state="Karnataka", discom="BESCOM")
    assert bill_kar.state == "Karnataka"
    # Slab 1 (100 @ 4.75 = 475.00) + Slab 2 (20 @ 7.00 = 140.00) = 615.00
    assert bill_kar.energy_charges_inr.value == 615.00


def test_tariff_input_validation():
    """Verify negative and extreme consumption values are properly rejected."""
    with pytest.raises(ValueError):
        calculate_tariff_bill(-10.0)

    is_valid, errors = validate_billing_input(-50.0, "Maharashtra", "MSEDCL", "Domestic")
    assert is_valid is False
    assert any("negative" in e.lower() for e in errors)


def test_tariff_clarification_response():
    """Verify structured clarification when user state/DISCOM is missing."""
    clarification = get_tariff_clarification_response(missing_fields=["state", "discom"])
    assert clarification.status == "NEEDS_CLARIFICATION"
    assert "Maharashtra" in clarification.available_states
    assert "Uttar Pradesh" in clarification.available_states


def test_tariff_schedule_structure_validator():
    """Verify validation of tariff schedule monotonicity and required keys."""
    valid_sched = OFFICIAL_TARIFF_REGISTRY["MAHARASHTRA_MSEDCL_DOMESTIC"]
    errors = validate_tariff_schedule_structure(valid_sched)
    assert len(errors) == 0

    bad_sched = {
        "state": "TestState",
        "discom": "TestDISCOM",
        "tariff_order_id": "TEST/01",
        "effective_from": "2024-04-01",
        "slabs": [
            {"slab_number": 1, "label": "S1", "min_units": 50, "max_units": 100, "rate": 3.0}, # Doesn't start at 0
        ],
    }
    bad_errors = validate_tariff_schedule_structure(bad_sched)
    assert any("start at 0" in e for e in bad_errors)


# ==============================================================================
# 2. CEA Grounded Carbon Emissions & Relatable Equivalents
# ==============================================================================
def test_carbon_emissions_calculation():
    """Verify carbon calculations using CEA 0.82 kg/kWh baseline."""
    res = calculate_carbon_metrics(units_kwh=100.0, avoided_kwh=50.0)
    # Total emissions: 100 * 0.82 = 82.0 kg CO2
    assert res.total_emissions_kg.value == 82.00
    # Avoided emissions: 50 * 0.82 = 41.0 kg CO2
    assert res.avoided_emissions_kg.value == 41.00
    # Trees: 41.0 / 21.77 ~= 1.88 trees/year
    assert res.tree_equivalents_year.value == pytest.approx(1.88, abs=0.05)
    # EV km: 50 * 7.0 = 350.0 km
    assert res.ev_km_equivalent.value == 350.0
    # Trace attached
    assert res.trace.operation == "cea_grid_carbon_emissions_and_offsets"


def test_carbon_negative_units_rejection():
    with pytest.raises(ValueError):
        calculate_carbon_metrics(units_kwh=-20.0)


# ==============================================================================
# 3. Deterministic Load Shifting & Savings Simulation
# ==============================================================================
def test_savings_simulation():
    """Verify appliance shifting savings and thermostat reduction."""
    res = calculate_savings_simulation(
        current_projected_kwh=225.0,
        shifted_appliance_ids=["washing_machine", "water_heater"],
        thermostat_reduction_kwh=15.0,
        budget_cap_inr=2500.0,
    )
    # Washing machine (95) + Water heater (185) = 280 INR
    assert res.appliance_shifting_savings_inr.value == 280.00
    assert res.adjusted_projected_kwh.value == 210.00
    assert res.total_savings_inr.value >= 280.00
    assert res.within_budget is True
    assert res.simulated_bill.value < res.original_projected_bill.value
    assert res.trace.operation == "appliance_and_thermostat_savings_simulation"


# ==============================================================================
# 4. Deterministic Demand Metrics, Aggregation & Conversions
# ==============================================================================
def test_kwh_to_mw_aggregation():
    """Verify dimensional energy to power conversion: MW = (kWh / interval) / 1000."""
    val = aggregate_kwh_to_mw(kwh_total=5000.0, interval_hours=1.0)
    assert val.value == 5.0
    assert val.unit == "MW"

    val_2hr = aggregate_kwh_to_mw(kwh_total=5000.0, interval_hours=2.0)
    assert val_2hr.value == 2.5


def test_mw_to_kwh_aggregation():
    """Verify power to energy conversion: kWh = MW * 1000 * interval."""
    val = aggregate_mw_to_kwh(mw_demand=7.5, interval_hours=2.0)
    assert val.value == 15000.0
    assert val.unit == "kWh"


def test_demand_metrics_load_factor():
    """Verify peak, average, and load factor calculation."""
    series = [6000.0, 7000.0, 8000.0, 5000.0]
    res = calculate_demand_metrics(demand_series=series)
    assert res.peak_demand_mw.value == 8000.0
    assert res.average_demand_mw.value == 6500.0
    # Load factor = 6500 / 8000 = 0.8125
    assert res.load_factor.value == 0.8125


def test_forecast_comparison():
    """Verify forecast error, residuals, and bound breach checks."""
    comp = calculate_forecast_comparison(
        actual_mw=7500.0,
        forecast_mw=7000.0,
        lower_bound_mw=6500.0,
        upper_bound_mw=7300.0,
    )
    assert comp["residual_mw"].value == 500.0
    assert comp["abs_error_mw"].value == 500.0
    assert comp["percent_error"].value == pytest.approx(7.14, abs=0.01)
    assert comp["is_within_bounds"] is False
    assert comp["breach_type"] == "UPPER_BREACH"


# ==============================================================================
# 5. Statistical Anomaly Metrics & 3-Sigma Checks
# ==============================================================================
def test_anomaly_metrics():
    """Verify Z-score and 3-sigma severity tiers."""
    anom = calculate_anomaly_metrics(
        actual_demand=7500.0,
        expected_demand=6800.0,
        rolling_std=140.0,
    )
    # Z-score = (7500 - 6800) / 140 = 700 / 140 = 5.0
    assert anom["z_score"].value == 5.0
    assert anom["is_3sigma_breach"] is True
    assert anom["severity"] == "Critical"
    assert anom["is_anomaly"] is True


# ==============================================================================
# 6. Traceability and Audit Trail Verification
# ==============================================================================
def test_calculation_traceability_lifecycle():
    """Verify calculation trace registration and retrieval."""
    trace = CalculationTrace(
        operation="test_calculation",
        inputs={"param1": 10},
        formula="param1 * 2",
        intermediate_steps=[{"step": "mul", "value": 20}],
    )
    register_trace(trace)
    retrieved = get_trace(trace.trace_id)
    assert retrieved is not None
    assert retrieved.trace_id == trace.trace_id
    assert retrieved.operation == "test_calculation"


def test_calculation_audit_service():
    """Verify persistent audit logging and input checksums."""
    inputs = {"kwh": 250, "state": "Maharashtra"}
    checksum = compute_input_checksum(inputs)
    assert len(checksum) == 16

    record = log_calculation_audit(
        operation="test_audit",
        caller="pytest",
        inputs=inputs,
        trace_id="TRC-TEST",
        summary={"result": 123},
    )
    assert record.operation == "test_audit"
    assert record.input_checksum == checksum

    queried = query_calculation_audits(operation="test_audit")
    assert len(queried) >= 1
    assert queried[0].caller == "pytest"


# ==============================================================================
# 7. Numerical Consistency & Unit Formatting
# ==============================================================================
def test_unit_duplication_sanitizer():
    """Verify prevention of duplicated unit representations like ₹ ₹ or MW MW."""
    text1 = "Your estimated monthly bill is ₹ ₹1,450.00"
    had_dup, sanitized1 = validate_and_sanitize_unit_formatting(text1)
    assert had_dup is True
    assert "₹ ₹" not in sanitized1
    assert "₹1,450.00" in sanitized1

    text2 = "Peak generation reached 7,420 MW MW at 19:00"
    had_dup2, sanitized2 = validate_and_sanitize_unit_formatting(text2)
    assert had_dup2 is True
    assert "MW MW" not in sanitized2
    assert "7,420 MW" in sanitized2


def test_safe_percentage_change():
    """Verify safe percentage computation without division by zero."""
    assert calculate_percentage_change_safe(100.0, 110.0) == 10.0
    assert calculate_percentage_change_safe(100.0, 85.0) == -15.0
    assert calculate_percentage_change_safe(0.0, 0.0) == 0.0
    assert calculate_percentage_change_safe(0.0, 50.0) == 100.0


def test_ai_claim_grounding_verifier():
    """Verify AI claim grounding against deterministic metrics."""
    gt = {
        "peak_mw": 7420.0,
        "bill_rs": 2012.0,
        "deviation_pct": 8.3,
    }

    # Grounded response
    grounded_text = "The grid peaked at 7,420 MW with an 8.3% surge. Your bill is ₹2,012."
    audit_grounded = verify_ai_numerical_claims(grounded_text, gt)
    assert audit_grounded["is_fully_grounded"] is True
    assert audit_grounded["grounding_score"] == 100.0

    # Hallucinated response
    hallucinated_text = "The grid peaked at 9,850 MW with a 45.2% deviation. Your bill is ₹8,990."
    audit_hallucinated = verify_ai_numerical_claims(hallucinated_text, gt)
    assert audit_hallucinated["is_fully_grounded"] is False
    assert len(audit_hallucinated["unverified_claims"]) >= 2


# ==============================================================================
# 8. FastAPI API Calculation Endpoints
# ==============================================================================
def test_api_calculations_endpoints():
    """Integration test: FastAPI calculations router."""
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)

    # 1. POST /api/calculations/bill
    res_bill = client.post(
        "/api/calculations/bill",
        json={"units_kwh": 150.0, "state": "Maharashtra", "discom": "MSEDCL"},
    )
    assert res_bill.status_code == 200
    data_bill = res_bill.json()
    assert data_bill["total_bill_inr"]["value"] == 1015.00
    assert "trace" in data_bill
    trace_id = data_bill["trace"]["trace_id"]

    # 2. GET /api/calculations/trace/{trace_id}
    res_trace = client.get(f"/api/calculations/trace/{trace_id}")
    assert res_trace.status_code == 200
    data_trace = res_trace.json()
    assert data_trace["trace_id"] == trace_id

    # 3. POST /api/calculations/simulate-savings
    res_sim = client.post(
        "/api/calculations/simulate-savings",
        json={
            "current_projected_kwh": 240.0,
            "shifted_appliance_ids": ["washing_machine"],
            "thermostat_reduction_kwh": 10.0,
            "budget_cap_inr": 2500.0,
        },
    )
    assert res_sim.status_code == 200
    assert res_sim.json()["total_savings_inr"]["value"] > 0

    # 4. POST /api/calculations/carbon
    res_carb = client.post(
        "/api/calculations/carbon",
        json={"units_kwh": 200.0, "avoided_kwh": 30.0},
    )
    assert res_carb.status_code == 200
    assert res_carb.json()["total_emissions_kg"]["value"] == 164.00

    # 5. POST /api/calculations/demand-metrics
    res_dm = client.post(
        "/api/calculations/demand-metrics",
        json={"demand_series": [6500.0, 7200.0, 6800.0]},
    )
    assert res_dm.status_code == 200
    assert res_dm.json()["peak_demand_mw"]["value"] == 7200.0

    # 6. GET /api/calculations/tariffs
    res_tariffs = client.get("/api/calculations/tariffs")
    assert res_tariffs.status_code == 200
    assert res_tariffs.json()["total_schedules"] >= 4

    # 7. POST /api/calculations/verify-claim
    res_verify = client.post(
        "/api/calculations/verify-claim",
        json={
            "text": "Your bill is ₹ ₹1,015.00 with 150 kWh consumption.",
            "ground_truth_metrics": {"bill": 1015.0, "kwh": 150.0},
        },
    )
    assert res_verify.status_code == 200
    data_v = res_verify.json()
    assert data_v["had_duplicate_unit_formatting"] is True
    assert data_v["is_fully_grounded"] is True
