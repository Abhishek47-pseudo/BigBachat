import pytest
from services.billing_service import (
    calculate_tariff_breakdown,
    estimate_monthly_bill,
    simulate_tariff_impact,
    SLAB_1_LIMIT,
    SLAB_2_LIMIT,
    SLAB_1_RATE,
    SLAB_2_RATE,
    SLAB_3_RATE,
)


def test_tariff_progressive_breakdown():
    # Test Lifeline tier (e.g. 50 kWh)
    res50 = calculate_tariff_breakdown(50.0)
    assert res50["totalKwh"] == 50.0
    assert res50["slabs"][0]["consumedKwh"] == 50.0
    assert res50["slabs"][0]["cost"] == 50.0 * SLAB_1_RATE
    assert res50["slabs"][1]["consumedKwh"] == 0.0

    # Test Slab 2 crossing (e.g. 150 kWh)
    res150 = calculate_tariff_breakdown(150.0)
    assert res150["slabs"][0]["consumedKwh"] == 100.0
    assert res150["slabs"][0]["cost"] == 100.0 * SLAB_1_RATE
    assert res150["slabs"][1]["consumedKwh"] == 50.0
    assert res150["slabs"][1]["cost"] == 50.0 * SLAB_2_RATE
    assert res150["slabs"][2]["consumedKwh"] == 0.0

    # Test Slab 3 crossing (e.g. 350 kWh)
    res350 = calculate_tariff_breakdown(350.0)
    assert res350["slabs"][0]["consumedKwh"] == 100.0
    assert res350["slabs"][1]["consumedKwh"] == 200.0
    assert res350["slabs"][2]["consumedKwh"] == 50.0
    assert res350["slabs"][2]["cost"] == 50.0 * SLAB_3_RATE
    assert res350["totalBill"] > res150["totalBill"]


def test_billing_estimate_api(client):
    res = client.get("/api/billing/estimate?meter_id=MTR-001&budget_cap=2500")
    assert res.status_code == 200
    data = res.json()

    # Core Module 1 capabilities
    assert "projectedMonthBill" in data
    assert "projectedMonthKwh" in data
    assert "mtdKwh" in data
    assert "mtdBill" in data
    assert data["projectedMonthBill"] > 0

    # Previous Month Comparison
    assert "previousMonthBill" in data
    assert "billDeltaRs" in data
    assert "billDeltaPercent" in data
    assert "trendStatement" in data
    assert "Trending" in data["trendStatement"] or "on-par" in data["trendStatement"]

    # Interactive Tariff Slab Progress Tracker
    assert "currentActiveSlab" in data
    assert data["currentActiveSlab"] in [1, 2, 3]
    assert "unitsRemainingInSlab" in data
    assert "slabsBreakdown" in data
    assert len(data["slabsBreakdown"]) == 3
    assert "progressiveCostDetails" in data
    assert "fuelAdjustmentCharges" in data["progressiveCostDetails"]
    assert "fixedCharges" in data["progressiveCostDetails"]

    # Time-of-Day (ToD) Surcharge Calculator
    assert "todAnalysis" in data
    assert data["todAnalysis"]["peakWindow"] == "18:00 – 22:00"
    assert "projectedPeakSurchargeRs" in data["todAnalysis"]
    assert "totalShiftingPotentialRs" in data["todAnalysis"]
    assert data["todAnalysis"]["totalShiftingPotentialRs"] > 0
    assert len(data["todAnalysis"]["applianceRecommendations"]) >= 2

    # Monthly Budget Ceiling & Alerts
    assert "budgetCeiling" in data
    assert data["budgetCeiling"]["budgetCapRs"] == 2500.0
    assert data["budgetCeiling"]["status"] in ["ON_TRACK", "WARNING", "CRITICAL"]
    assert "alertMessage" in data["budgetCeiling"]


def test_billing_budget_exceeded_warning(client):
    # Set low budget cap to trigger warning/critical velocity
    res = client.get("/api/billing/estimate?meter_id=MTR-001&budget_cap=500")
    assert res.status_code == 200
    data = res.json()
    assert data["budgetCeiling"]["status"] in ["WARNING", "CRITICAL"]
    assert data["budgetCeiling"]["exceedsBy10Percent"] is True
    assert "Over-Budget" in data["budgetCeiling"]["alertMessage"] or "Caution" in data["budgetCeiling"]["alertMessage"]


def test_billing_simulate_api(client):
    payload = {
        "currentProjectedKwh": 240.0,
        "shiftedApplianceIds": ["washing_machine", "water_heater"],
        "thermostatReductionKwh": 15.0,
        "budgetCap": 2200.0,
    }
    res = client.post("/api/billing/simulate", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "simulatedBill" in data
    assert "totalSavingsRs" in data
    assert data["totalSavingsRs"] > 0
    assert data["simulatedBill"] < data["originalProjectedBill"]


def test_tariff_schedule_api(client):
    res = client.get("/api/billing/tariffs")
    assert res.status_code == 200
    data = res.json()
    assert len(data["slabs"]) == 3
    assert data["fixedChargesMonthly"] > 0
    assert data["fuelAdjustmentChargePerKwh"] > 0
    assert "18:00 – 22:00" in data["todPeakWindow"]
