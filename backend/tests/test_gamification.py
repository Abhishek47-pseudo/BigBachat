import pytest
from services.gamification_service import (
    calculate_carbon_offset_metrics,
    evaluate_eco_badges,
    compute_neighborhood_benchmark,
    record_eco_action,
    INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH,
    NEIGHBORHOOD_AVG_MONTHLY_KWH,
    ECO_LEADER_TOP10_MONTHLY_KWH,
)


def test_carbon_offset_computation():
    """Verify greenhouse gas calculation against CEA 0.82 kg CO2/kWh benchmark."""
    consumed_kwh = 200.0
    baseline_kwh = 260.0
    metrics = calculate_carbon_offset_metrics(consumed_kwh, baseline_kwh)

    # 60 kWh saved
    assert metrics["unitsSavedKwh"] == 60.0
    # 60 * 0.82 = 49.2 kg CO2 avoided
    assert metrics["co2AvoidedKg"] == round(60.0 * INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH, 2)
    assert metrics["co2EmittedKg"] == round(200.0 * INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH, 2)
    assert metrics["gridEmissionFactorKgPerKwh"] == 0.82

    # Relatable metrics
    assert metrics["treesDisplayCount"] >= 1
    assert "trees" in metrics["relatableStatement"].lower()
    assert metrics["evKmEquivalent"] > 0
    assert metrics["smartphonesCharged"] > 1000


def test_eco_badges_criteria_evaluation():
    """Test unlock logic for Peak Shifter, Green Champion, and Vampire Hunter."""
    # Scenario A: Qualifying streak, high vampire load, over green target
    badges_a = evaluate_eco_badges(
        meter_id="MTR-001",
        projected_month_kwh=240.0,
        current_streak_days=6,
        measured_idle_watts=220.0,
        cumulative_co2_kg=20.0,
    )
    badge_map_a = {b["id"]: b for b in badges_a}

    # Peak Shifter should be unlocked (streak >= 5)
    assert badge_map_a["peak_shifter"]["unlocked"] is True
    # Green Champion should be locked (240 > 200)
    assert badge_map_a["green_champion"]["unlocked"] is False
    # Vampire Hunter should be locked (220 > 150W)
    assert badge_map_a["vampire_hunter"]["unlocked"] is False

    # Scenario B: Efficient household
    badges_b = evaluate_eco_badges(
        meter_id="MTR-001",
        projected_month_kwh=180.0,
        current_streak_days=2,
        measured_idle_watts=110.0,
        cumulative_co2_kg=65.0,
    )
    badge_map_b = {b["id"]: b for b in badges_b}

    # Peak Shifter locked (streak 2 < 5)
    assert badge_map_b["peak_shifter"]["unlocked"] is False
    # Green Champion unlocked (180 <= 200)
    assert badge_map_b["green_champion"]["unlocked"] is True
    # Vampire Hunter unlocked (110 <= 150W)
    assert badge_map_b["vampire_hunter"]["unlocked"] is True
    # Forest Guardian unlocked (65 >= 50 kg)
    assert badge_map_b["forest_guardian"]["unlocked"] is True


def test_neighborhood_benchmark_and_percentile():
    """Test community comparison against Mathura West feeder averages."""
    bench = compute_neighborhood_benchmark(projected_month_kwh=215.0, locality="Mathura West")

    assert bench["locality"] == "Mathura West"
    assert bench["userProjectedKwh"] == 215.0
    assert bench["neighborhoodAverageKwh"] == NEIGHBORHOOD_AVG_MONTHLY_KWH
    # Consuming 215 vs 262.5 is ~18.1% lower
    assert bench["differencePercent"] > 15.0
    assert "less electricity" in bench["comparisonStatement"]
    assert bench["performanceTier"] == "Eco-Leader"
    assert bench["percentileScore"] >= 50


def test_gamification_dashboard_api(client):
    """Test full dashboard integration endpoint."""
    res = client.get("/api/gamification/dashboard?meter_id=MTR-001")
    assert res.status_code == 200
    data = res.json()

    assert data["meterId"] == "MTR-001"
    assert "userProfile" in data
    assert data["userProfile"]["currentStreakDays"] >= 1
    assert data["userProfile"]["totalEcoPoints"] > 0
    assert "levelTitle" in data["userProfile"]

    assert "carbonMetrics" in data
    assert data["carbonMetrics"]["co2AvoidedKg"] > 0
    assert data["carbonMetrics"]["treesDisplayCount"] >= 1

    assert "badges" in data
    assert len(data["badges"]) >= 6

    assert "neighborhood" in data
    assert "Mathura West" in data["neighborhood"]["locality"]

    assert "streakHistory" in data
    assert len(data["streakHistory"]) == 7

    assert "dailyQuest" in data
    assert "actionOptions" in data


def test_log_eco_action_api(client):
    """Test logging an interactive eco action and points incrementation."""
    payload = {
        "meterId": "MTR-001",
        "actionId": "shifted_laundry",
    }
    res = client.post("/api/gamification/log-action", json=payload)
    assert res.status_code == 200
    data = res.json()

    assert data["status"] == "SUCCESS"
    assert data["pointsAwarded"] == 40
    assert data["co2SavedKg"] > 0
    assert "congratulationsMessage" in data
