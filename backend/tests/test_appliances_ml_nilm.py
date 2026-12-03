"""Tests for Realistic Multi-Unit Appliance Catalog, Randomizer, Blocking & ML NILM."""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)


def test_14_realistic_appliances_seeded():
    res = client.get("/api/appliances/state", params={"household_id": "HH-ML-01", "meter_id": "MTR-ML-01", "mode": "normal"})
    assert res.status_code == 200
    data = res.json()
    appliances = data["appliances"]
    ids = {a["appliance_id"] for a in appliances}
    assert len(appliances) == 14
    assert {"ceiling_fan", "led_lights", "air_conditioner", "water_heater", "microwave_oven", "induction_cooktop"}.issubset(ids)

    fan = next(a for a in appliances if a["appliance_id"] == "ceiling_fan")
    assert fan["quantity"] == 4
    lights = next(a for a in appliances if a["appliance_id"] == "led_lights")
    assert lights["quantity"] == 8


def test_multi_unit_toggle_and_power_calculation():
    res = client.post(
        "/api/appliances/dev/toggle",
        json={
            "household_id": "HH-ML-02",
            "meter_id": "MTR-ML-02",
            "appliance_id": "ceiling_fan",
            "target_state": "ON",
            "active_count": 3,
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["current_state"] == "ON"
    assert body["active_count"] == 3
    assert body["quantity"] == 4
    assert abs(body["power_kw"] - 0.225) < 0.005


def test_randomize_respects_blocked_appliances():
    # Ensure appliances exist and block air_conditioner while OFF
    client.post(
        "/api/appliances/dev/toggle",
        json={
            "household_id": "HH-ML-03",
            "meter_id": "MTR-ML-03",
            "appliance_id": "air_conditioner",
            "target_state": "OFF",
            "active_count": 0,
        },
    )
    cfg = client.post(
        "/api/appliances/dev/configure",
        json={
            "household_id": "HH-ML-03",
            "meter_id": "MTR-ML-03",
            "appliance_id": "air_conditioner",
            "is_blocked": True,
        },
    )
    assert cfg.status_code == 200
    assert cfg.json()["is_blocked"] is True

    # Run evening_peak scenario (normally turns AC on) — blocked AC must stay OFF
    rand_res = client.post(
        "/api/appliances/dev/randomize",
        json={
            "household_id": "HH-ML-03",
            "meter_id": "MTR-ML-03",
            "scenario": "evening_peak",
        },
    )
    assert rand_res.status_code == 200
    dev_apps = rand_res.json()["developer_view"]["appliances"]
    ac = next(a for a in dev_apps if a["appliance_id"] == "air_conditioner")
    assert ac["state"] == "OFF"
    assert ac["active_count"] == 0


def test_ml_nilm_infers_appliances_from_raw_reading():
    # Emit a 2.45 kW reading and verify Normal Mode ML NILM turns multiple appliances ON
    tel = client.post(
        "/api/appliances/dev/telemetry",
        json={
            "household_id": "HH-ML-04",
            "meter_id": "MTR-ML-04",
            "aggregate_kw": 2.45,
        },
    )
    assert tel.status_code == 200
    nilm_view = tel.json()["nilm_view"]
    assert nilm_view["nilm_method"] == "ml_random_forest_nilm_v2"
    on_apps = [a for a in nilm_view["appliances"] if a["state"] == "ON"]
    assert len(on_apps) >= 2
    inferred_sum = sum(a["power_kw"] for a in on_apps)
    assert inferred_sum > 1.5
