import pytest
from services.multi_agent import (
    EnergySupervisorOrchestrator,
    GridDispatcherAgent,
    RevenueTamperAgent,
    RegulatoryEconomistAgent,
    ForecastAnalystAgent,
)


def test_agent_registry_endpoint(client):
    """Test GET /api/agents/registry returns all 4 active agents and metadata."""
    res = client.get("/api/agents/registry")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "OPERATIONAL"
    assert data["total_agents"] == 4
    agent_ids = [a["agent_id"] for a in data["agents"]]
    assert "agent_dispatcher" in agent_ids
    assert "agent_tamper" in agent_ids
    assert "agent_economist" in agent_ids
    assert "agent_forecaster" in agent_ids


def test_multi_agent_chat_panel(client):
    """Test POST /api/agents/chat in collaborative panel mode."""
    payload = {
        "message": "We have an emergency 7,420 MW peak at 19:00 with suspected meter bypass in sub-district 4.",
        "mode": "panel",
        "context": {
            "actualDemand": "7,420 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+8.3%",
            "hour": 19,
            "voltage": 228.4,
            "powerFactor": 0.82,
            "tamperDetected": True,
        },
    }
    res = client.post("/api/agents/chat", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "synthesized_directive" in data
    assert data["consensus_score"] > 0
    assert len(data["deliberation_traces"]) == 4
    assert len(data["action_plan"]) >= 2
    assert len(data["all_citations"]) >= 1


def test_multi_agent_chat_single_agent(client):
    """Test POST /api/agents/chat targeting a single specialized agent."""
    payload = {
        "message": "Calculate Time-of-Day surcharge and DSM penalty exposure.",
        "mode": "agent_economist",
        "context": {
            "hour": 20,
            "deviation": "+10.2%",
        },
    }
    res = client.post("/api/agents/chat", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["primary_agent"] in ["Regulatory Economist", "Bill Reduction & Tariff Advisor"]
    assert len(data["deliberation_traces"]) == 1
    assert "src-3" in data["all_citations"]


def test_collaborative_rca_endpoint(client):
    """Test POST /api/agents/collaborative-rca for multi-perspective incident audit."""
    payload = {
        "actualDemand": 7420.0,
        "expectedDemand": 6850.0,
        "deviationPercent": 8.3,
        "severity": "High",
        "zScore": 4.28,
        "time": "14:30",
        "date": "20 Sep",
    }
    res = client.post("/api/agents/collaborative-rca", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "synthesized_directive" in data
    assert data["consensus_score"] >= 80.0
    assert len(data["deliberation_traces"]) >= 3
    assert len(data["action_plan"]) >= 2


def test_forecast_consensus_endpoint(client):
    """Test POST /api/agents/forecast-consensus fusing ML bounds and dispatch."""
    payload = {
        "peakMW": 7450.0,
        "averageMW": 6700.0,
        "changePercent": 11.2,
        "peakHour": "21:00",
        "range": "24h",
    }
    res = client.post("/api/agents/forecast-consensus", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "synthesized_directive" in data
    assert data["primary_agent"] == "Multi-Agent Panel"
    assert len(data["deliberation_traces"]) == 4


def test_dispatcher_agent_direct():
    """Unit test: GridDispatcherAgent triggers 105% reserve protocol."""
    agent = GridDispatcherAgent()
    telemetry = {
        "actualDemand": "7,500 MW",
        "expectedDemand": "6,800 MW",
        "deviation": "+10.3%",
    }
    res = agent.deliberate("Assess spinning reserves", telemetry, [])
    assert res.agent_id == "agent_dispatcher"
    assert res.metrics_evaluated["reserve_margin_exceeded"] is True
    assert "src-2" in res.regulatory_citations


def test_tamper_agent_direct():
    """Unit test: RevenueTamperAgent detects bypass and low PF."""
    agent = RevenueTamperAgent()
    telemetry = {
        "meterId": "MH_TAMPER_01",
        "voltage": 232.0,
        "activePowerKw": 0.0,
        "powerFactor": 0.78,
    }
    res = agent.deliberate("Check meter tamper", telemetry, [])
    assert res.agent_id == "agent_tamper"
    assert res.metrics_evaluated["bypass_tamper_flag"] is True
    assert res.metrics_evaluated["pf_penalty_triggered"] is True
    assert "src-4" in res.regulatory_citations


def test_economist_agent_direct():
    """Unit test: RegulatoryEconomistAgent flags ToD peak surcharge."""
    agent = RegulatoryEconomistAgent()
    telemetry = {
        "hour": 19,
        "deviation": "+8.0%",
    }
    res = agent.deliberate("Evaluate tariff impact", telemetry, [])
    assert res.agent_id == "agent_economist"
    assert res.metrics_evaluated["is_tod_peak_active"] is True
    assert res.metrics_evaluated["tod_surcharge_rate"] == 0.25
    assert "src-3" in res.regulatory_citations


def test_forecaster_agent_direct():
    """Unit test: ForecastAnalystAgent checks quantile breach."""
    agent = ForecastAnalystAgent()
    telemetry = {
        "actualDemand": "7,900 MW",
        "expectedDemand": "6,800 MW",
        "upperBound": 7140.0,
        "zScore": 3.8,
    }
    res = agent.deliberate("Audit prediction bounds", telemetry, [])
    assert res.agent_id == "agent_forecaster"
    assert res.metrics_evaluated["upper_quantile_breached"] is True
    assert "src-1" in res.regulatory_citations


def test_multi_agent_offline_resilience(client, monkeypatch):
    """Test that if Groq API key is cleared/offline, Multi-Agent Panel still succeeds via heuristics."""
    from services.multi_agent.base_agent import BaseEnergyAgent
    monkeypatch.setattr(BaseEnergyAgent, "_call_llm", lambda self, s, u: None)

    payload = {
        "message": "Offline test: evaluate grid reserve status during sudden heat surge",
        "mode": "panel",
        "context": {
            "actualDemand": "7,600 MW",
            "expectedDemand": "6,800 MW",
            "deviation": "+11.8%",
            "hour": 20,
        },
    }
    res = client.post("/api/agents/chat", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert "synthesized_directive" in data
    assert data["consensus_score"] >= 75.0
    assert len(data["deliberation_traces"]) == 4
    assert len(data["all_citations"]) >= 2
    assert len(data["action_plan"]) >= 2
