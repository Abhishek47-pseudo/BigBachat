import pytest
from smart_meter.simulator import Fleet
from smart_meter.model import MeterModel


def test_end_to_end_simulation_to_ingestion(client):
    """
    End-to-End Simulation Pipeline Test:
    1. Initialize smart meter Fleet with 5 meters.
    2. Warm up Fleet and MeterModel for 2 days.
    3. Inject faults (spike on MH_002 and theft on MH_003).
    4. Tick simulated hours, compute online forecasts & anomaly flags.
    5. Post simulated batches to /api/readings.
    6. Verify database persistence in /api/meters, /api/alerts, and /api/metrics.
    """
    fleet = Fleet(n_meters=5, seed=123)
    model = MeterModel(warmup=1, z_thresh=2.5)

    # Warmup 14 days (336 hours) to cover all 168 weekly hour slots
    for _ in range(24 * 14):
        for reading in fleet.tick():
            model.update(reading)

    # Inject faults
    fleet.inject_fault("MH_002", "spike")
    fleet.inject_fault("MH_003", "theft")

    # Simulate 24 active hours
    total_ingested = 0
    anomalies_sent = 0

    for _ in range(24):
        batch = []
        for r in fleet.tick():
            res = model.update(r)
            combined = {**r, **res}
            batch.append(combined)
            if combined.get("anomaly"):
                anomalies_sent += 1

        res_post = client.post("/api/readings", json=batch)
        assert res_post.status_code == 200
        total_ingested += res_post.json()["ingested"]

    assert total_ingested == 24 * 5  # 120 readings
    assert anomalies_sent > 0

    # Verify all 5 meters are registered in the system
    res_meters = client.get("/api/meters")
    assert res_meters.status_code == 200
    meters = res_meters.json()
    assert len(meters) >= 5
    meter_ids = [m["id"] for m in meters]
    assert "MH_002" in meter_ids
    assert "MH_003" in meter_ids

    # Verify faults generated alerts in the database
    res_alerts = client.get("/api/alerts")
    assert res_alerts.status_code == 200
    alerts = res_alerts.json()
    assert len(alerts) > 0

    # Specifically check for MH_002 alerts
    m2_alerts = [a for a in alerts if a["meter_id"] == "MH_002"]
    assert len(m2_alerts) > 0
    assert m2_alerts[0]["type"] in ["spike", "anomaly", "low_usage", "outage"]

    # Verify system metrics reflect operational state
    res_metrics = client.get("/api/metrics")
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert metrics["currentDemand"] > 0
    assert "modelEvaluation" in metrics
