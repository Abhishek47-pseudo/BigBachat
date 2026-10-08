import os
import pytest
from unittest.mock import patch
from services.anomaly_detection import detect_anomalies
from services.rag import query_energy_assistant


def test_groq_api_failure_graceful_fallback(client):
    """Test that if Groq API throws an error or key is invalid, /api/chat still returns HTTP 200 with local fallback."""
    with patch("services.rag.get_groq_client", side_effect=Exception("Simulated Groq Rate Limit / Invalid Key 429")):
        res = client.post("/api/chat", json={"message": "What is the peak reserve protocol?"})
        assert res.status_code == 200
        data = res.json()
        assert data["modelUsed"] == "local-fallback"
        assert len(data["sources"]) > 0
        assert "text" in data
        assert len(data["text"]) > 10


def test_groq_anomaly_rca_failure_fallback(client):
    """Test that if Groq fails, RCA endpoint returns deterministic regulatory fallback."""
    with patch("services.anomaly_detection.get_groq_client", side_effect=Exception("Connection refused")):
        res = client.post("/api/ai/explain-anomaly", json={
            "actualDemand": 8200,
            "expectedDemand": 6800,
            "deviationPercent": 20.5,
            "zScore": 5.1
        })
        assert res.status_code == 200
        data = res.json()
        assert "summary" in data
        assert "rootCauses" in data
        assert "recommendedMitigations" in data
        assert "src-1" in data["sources"] or "src-2" in data["sources"]


def test_missing_telemetry_imputation_in_anomaly_detection():
    """Test that missing, NaN, or non-numeric telemetry inputs are imputed without crashing."""
    corrupted_inputs = [
        # Missing demand_mw and other features
        {"hour": 15},
        # None and NaN values
        {"demand_mw": None, "rolling_mean_24h": None, "rolling_std_24h": 0.0},
        # String representations
        {"demand_mw": "7100.5", "rolling_mean_24h": "6800.0", "rolling_std_24h": "120.0", "hour": "18"},
        # Completely empty dict
        {}
    ]
    results = detect_anomalies(corrupted_inputs)
    assert len(results) == len(corrupted_inputs)
    for res in results:
        assert "is_anomaly" in res
        assert "anomaly_score" in res
        assert 0.0 <= res["anomaly_score"] <= 1.0
        assert "severity" in res
        assert res["severity"] in ["Normal", "Low", "Medium", "High"]
        assert isinstance(res["z_score"], float)


def test_nonexistent_meter_fallback(client):
    """Test that requesting an unknown meter returns safe default telemetry instead of crashing."""
    res = client.get("/api/meters/MH_UNKNOWN_999")
    assert res.status_code == 200
    data = res.json()
    assert data["id"] == "MH_UNKNOWN_999"
    assert data["status"] == "ONLINE"
    assert len(data["instantaneousReadings"]) > 0


def test_invalid_payload_validation(client):
    """Test that FastAPI returns standard 422 Unprocessable Entity on schema mismatch."""
    res = client.post("/api/ai/explain-anomaly", json={"invalidField": 123})
    assert res.status_code == 422
