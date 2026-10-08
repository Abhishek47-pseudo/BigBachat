import pytest


def test_root_endpoint(client):
    """Test root health/status endpoint."""
    res = client.get("/")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "OPERATIONAL"
    assert "BigBachat" in data["system"]


def test_chat_endpoint(client):
    """Test grounded RAG chat endpoint with telemetry context."""
    payload = {
        "message": "Why was demand high yesterday at 14:30?",
        "context": {
            "currentDemand": "7,420 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+8.3%"
        }
    }
    res = client.post("/api/chat", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "text" in data or "reply" in data
    assert "sources" in data
    assert isinstance(data["sources"], list)
    assert "liveContext" in data


def test_demand_forecast_horizons(client):
    """Test 24h, 48h, and 7d demand forecast horizons."""
    for horizon in ["24h", "48h", "7d"]:
        res = client.get(f"/api/demand/forecast?range={horizon}")
        assert res.status_code == 200
        data = res.json()
        assert data["range"] == horizon
        assert "summary" in data
        assert "points" in data
        assert len(data["points"]) > 0
        assert "confidenceInterval" in data["summary"]
        # Check point structure
        first_pt = data["points"][0]
        assert "time" in first_pt


def test_forecast_insights(client):
    """Test AI forecast peak advisory endpoint."""
    payload = {
        "range": "24h",
        "summary": {
            "peakMW": 7420,
            "averageMW": 6850,
            "changePercent": 8.3
        }
    }
    res = client.post("/api/ai/forecast-insights", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "peakRiskAssessment" in data
    assert "operationalChecklist" in data
    assert "recommendedShiftingHours" in data
    assert "sources" in data


def test_anomalies_list_and_metrics(client):
    """Test GET /api/anomalies and GET /api/anomalies/metrics."""
    res = client.get("/api/anomalies?limit=10")
    assert res.status_code == 200
    anomalies = res.json()
    assert isinstance(anomalies, list)
    assert len(anomalies) > 0

    res_metrics = client.get("/api/anomalies/metrics")
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert "benchmark" in metrics
    assert "precision" in metrics["benchmark"]
    assert "recall" in metrics["benchmark"]
    assert "f1_score" in metrics["benchmark"]


def test_detect_anomalies_scoring(client):
    """Test real-time Isolation Forest scoring for single and batch inputs."""
    # Single normal observation
    payload_normal = {
        "demand_mw": 6500.0,
        "rolling_mean_24h": 6500.0,
        "rolling_std_24h": 150.0,
        "hour": 14,
        "day_of_week": 2
    }
    res_normal = client.post("/api/anomalies/detect", json=payload_normal)
    assert res_normal.status_code == 200
    data_normal = res_normal.json()
    assert isinstance(data_normal, dict)
    assert data_normal["severity"] in ["Normal", "Low"]
    assert 0.0 <= data_normal["anomaly_score"] <= 1.0

    # Batch test with an extreme outlier
    payload_batch = [
        payload_normal,
        {
            "demand_mw": 9800.0,
            "rolling_mean_24h": 6500.0,
            "rolling_std_24h": 150.0,
            "hour": 14,
            "day_of_week": 2
        }
    ]
    res_batch = client.post("/api/anomalies/detect", json=payload_batch)
    assert res_batch.status_code == 200
    data_batch = res_batch.json()
    assert len(data_batch) == 2
    # Second item should have higher anomaly score and Z-score
    assert data_batch[1]["anomaly_score"] > data_batch[0]["anomaly_score"]
    assert data_batch[1]["z_score"] > 3.0


def test_explain_anomaly_rca(client):
    """Test POST /api/ai/explain-anomaly endpoint."""
    payload = {
        "actualDemand": 7420,
        "expectedDemand": 6850,
        "deviationPercent": 8.3,
        "severity": "High",
        "zScore": 4.28
    }
    res = client.post("/api/ai/explain-anomaly", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "summary" in data
    assert "rootCauses" in data
    assert "regulatoryCompliance" in data
    assert "recommendedMitigations" in data
    assert "sources" in data


def test_smart_meter_lifecycle_and_telemetry(client):
    """Test smart meter ingestion, retrieval, intervals, and diagnostics."""
    # 1. Ingest telemetry
    batch = [
        {
            "timestamp": "2026-09-20T14:00:00",
            "meter_id": "MH_TEST_001",
            "kwh": 0.42,
            "status": "ok",
            "forecast": 0.40,
            "anomaly": False
        },
        {
            "timestamp": "2026-09-20T14:00:00",
            "meter_id": "MH_TEST_002",
            "kwh": 1.25,
            "status": "spike",
            "forecast": 0.35,
            "anomaly": True,
            "reason": "spike"
        }
    ]
    res_ingest = client.post("/api/readings", json=batch)
    assert res_ingest.status_code == 200
    assert res_ingest.json()["ingested"] == 2

    # 2. List meters
    res_meters = client.get("/api/meters")
    assert res_meters.status_code == 200
    meters = res_meters.json()
    meter_ids = [m["id"] for m in meters]
    assert "MH_TEST_001" in meter_ids
    assert "MH_TEST_002" in meter_ids

    # 3. Get single meter details
    res_m1 = client.get("/api/meters/MH_TEST_001")
    assert res_m1.status_code == 200
    m1_data = res_m1.json()
    assert m1_data["id"] == "MH_TEST_001"
    assert len(m1_data["instantaneousReadings"]) > 0

    # 4. Get meter intervals
    res_intervals = client.get("/api/meters/MH_TEST_001/intervals")
    assert res_intervals.status_code == 200
    intervals = res_intervals.json()
    assert len(intervals) >= 1
    assert intervals[0]["consumption_kwh"] == 0.42

    # 5. Check alerts generated from anomaly
    res_alerts = client.get("/api/alerts?meter_id=MH_TEST_002")
    assert res_alerts.status_code == 200
    alerts = res_alerts.json()
    assert len(alerts) >= 1
    assert alerts[0]["meter_id"] == "MH_TEST_002"
    assert alerts[0]["type"] == "spike"

    # 6. Meter diagnostic endpoint
    res_diag = client.post("/api/ai/meter-diagnostic/MH_TEST_001", json={
        "activePowerKw": 0.42,
        "reactivePowerKvar": 0.12,
        "voltageV": 230.0,
        "currentA": 1.9,
        "frequencyHz": 50.01
    })
    assert res_diag.status_code == 200
    diag = res_diag.json()
    assert "powerFactor" in diag
    assert "status" in diag
    assert "voltageStatus" in diag


def test_metrics_and_ai_health(client):
    """Test GET /api/metrics and GET /api/ai/health."""
    res_metrics = client.get("/api/metrics")
    assert res_metrics.status_code == 200
    metrics = res_metrics.json()
    assert "currentDemand" in metrics
    assert "expectedDemand" in metrics
    assert "deviationPercent" in metrics
    assert "modelEvaluation" in metrics

    res_health = client.get("/api/ai/health")
    assert res_health.status_code == 200
    health = res_health.json()
    assert "vector_store" in health
    assert "llm_engine" in health
    assert health["regulatory_documents_indexed"] >= 5
