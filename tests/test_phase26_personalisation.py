"""Phase 26: Personalised Energy Intelligence & Optimisation Test Suite."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
    return TestClient(app)


def test_profile_upsert_compare_and_privacy_erase(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONALISATION_STORAGE_DIR", str(tmp_path))
    from config.settings import get_settings
    get_settings(force_reload=True)

    # Create profile with 7 days of 24h readings
    readings = [0.5] * (7 * 24)
    res = client.put(
        "/api/personalisation/profile",
        json={
            "household_id": "HH-TEST-1",
            "archetype": "wfh_family",
            "occupants": 4,
            "has_ac": True,
            "has_geyser": True,
            "has_ev": True,
            "targets": {
                "monthly_kwh_target": 400.0,
                "monthly_budget_inr": 3200.0,
                "peak_hour_share_max_pct": 25.0,
            },
            "hourly_readings_kwh": readings,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["household_id"] == "HH-TEST-1"
    assert data["baseline"]["sample_days"] == 7
    assert data["baseline"]["data_sufficiency"] == "sufficient"

    # Compare current usage vs baseline
    cmp_res = client.post(
        "/api/personalisation/profile/HH-TEST-1/compare",
        json={"current_24h_kwh": [0.6] * 24},
    )
    assert cmp_res.status_code == 200
    cmp_data = cmp_res.json()
    assert cmp_data["status"] == "above_baseline"
    assert cmp_data["observation_type"] == "observed_vs_baseline"

    # Privacy erasure
    del_res = client.delete("/api/personalisation/profile/HH-TEST-1")
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True


def test_nilm_disaggregation_never_claims_direct_telemetry(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONALISATION_STORAGE_DIR", str(tmp_path))
    from config.settings import get_settings
    get_settings(force_reload=True)

    res = client.post(
        "/api/personalisation/appliances/HH-NILM/disaggregate",
        json={},
    )
    assert res.status_code == 200
    body = res.json()
    assert len(body["appliances"]) >= 2
    assert "NOT direct sub-meter telemetry" in body["disclaimer"]
    for app_item in body["appliances"]:
        assert app_item["measurement_type"] == "inferred"
        assert app_item["is_direct_telemetry"] is False
        assert app_item["confidence_low_kwh"] <= app_item["estimated_daily_kwh"] <= app_item["confidence_high_kwh"]

    bench_res = client.get("/api/personalisation/appliances/nilm-benchmark")
    assert bench_res.status_code == 200
    assert len(bench_res.json()["approaches"]) == 3


def test_recommendations_simulation_and_realised_savings(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONALISATION_STORAGE_DIR", str(tmp_path))
    from config.settings import get_settings
    get_settings(force_reload=True)

    recs_res = client.get("/api/personalisation/recommendations/HH-REC")
    assert recs_res.status_code == 200
    recs = recs_res.json()["recommendations"]
    assert len(recs) >= 2
    assert all(len(r["assumptions"]) > 0 for r in recs)
    # Priority sorted descending
    scores = [r["priority_score"] for r in recs]
    assert scores == sorted(scores, reverse=True)

    sim_res = client.post(
        "/api/personalisation/recommendations/simulate",
        json={
            "household_id": "HH-REC",
            "recommendation_ids": [recs[0]["recommendation_id"]],
            "custom_thermostat_reduction_kwh": 10.0,
        },
    )
    assert sim_res.status_code == 200
    sim = sim_res.json()
    assert sim["measurement_type"] == "simulated"
    assert sim["simulated_monthly_bill_inr"] <= sim["baseline_monthly_bill_inr"]

    # Record realised savings and evaluate
    log_res = client.post(
        "/api/personalisation/savings/realised",
        json={
            "household_id": "HH-REC",
            "period_label": "2026-11",
            "estimated_savings_inr": 250.0,
            "realised_savings_inr": 225.0,
            "estimated_savings_kwh": 25.0,
            "realised_savings_kwh": 22.0,
        },
    )
    assert log_res.status_code == 200
    assert log_res.json()["realisation_ratio"] == 0.9

    eval_res = client.get("/api/personalisation/savings/evaluation?household_id=HH-REC")
    assert eval_res.status_code == 200
    assert eval_res.json()["total_records"] == 1
    assert eval_res.json()["mean_realisation_ratio"] == 0.9


def test_constrained_milp_optimisation_with_solar_battery_and_safety_guard(client, tmp_path, monkeypatch):
    monkeypatch.setenv("PERSONALISATION_STORAGE_DIR", str(tmp_path))
    from config.settings import get_settings
    get_settings(force_reload=True)

    res = client.post(
        "/api/personalisation/optimise",
        json={
            "household_id": "HH-OPT",
            "solar_battery": {
                "solar_capacity_kw": 3.0,
                "battery_capacity_kwh": 5.0,
                "battery_max_charge_kw": 2.0,
                "initial_soc_pct": 30.0,
                "min_soc_pct": 15.0,
            },
            "max_household_peak_kw": 5.0,
            "authorize_automation": True,  # Should still be blocked by APPLIANCE_AUTOMATION_ALLOWED=false
        },
    )
    assert res.status_code == 200
    opt = res.json()
    assert opt["solver_status"] == "optimal"
    assert opt["automation_executed"] is False
    assert opt["optimised_daily_cost_inr"] <= opt["baseline_daily_cost_inr"]
    assert opt["peak_demand_after_kw"] <= 5.0
    assert opt["solar_self_consumption_kwh"] > 0.0
    assert len(opt["hourly_grid_import_kw"]) == 24
    assert len(opt["hourly_battery_soc_pct"]) == 24
