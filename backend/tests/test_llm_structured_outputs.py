import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from pydantic import BaseModel

from services.anomaly_detection import explain_anomaly_rca
from services.forecasting import generate_forecast_insights_ai
from services.llm_client import (
    ResilientLLMClient,
    extract_json_payload,
    normalize_markdown_for_chat,
)


def _mock_groq_response(content: str, finish_reason: str = "stop"):
    msg = SimpleNamespace(content=content)
    choice = SimpleNamespace(message=msg, finish_reason=finish_reason)
    return SimpleNamespace(choices=[choice])


def test_extract_json_payload_handles_fences_preamble_and_trailing_commas():
    fenced = 'Here is the JSON:\n```json\n{"a": 1, "b": ["x",],}\n```\nThanks!'
    assert extract_json_payload(fenced) == {"a": 1, "b": ["x"]}
    assert extract_json_payload("plain prose without braces") is None
    assert extract_json_payload("{broken: json") is None


def test_normalize_markdown_for_chat():
    raw = "# Big Title\n\n## Sub Section\n---\nLoad is 100 MW MW.\n\n\n\n• Item 1"
    norm = normalize_markdown_for_chat(raw)
    assert "### Big Title" in norm
    assert "### Sub Section" in norm
    assert "---" not in norm
    assert "MW MW" not in norm
    assert "\n\n\n" not in norm


def test_resilient_client_complete_structured_retries_without_response_format(monkeypatch):
    monkeypatch.setenv("AI_DISABLE_LIVE_LLM", "false")
    class _SampleSchema(BaseModel):
        answer: str
        count: int

    mock_client = MagicMock()
    mock_client.chat.completions.create.side_effect = [
        Exception("400 response_format is not supported by this model"),
        _mock_groq_response('{"answer": "ok", "count": 2}'),
    ]

    llm = ResilientLLMClient(client_factory=lambda: mock_client)
    validated, res = llm.complete_structured(
        messages=[{"role": "user", "content": "hi"}],
        schema_model=_SampleSchema,
        models=["test-model"],
    )
    assert validated is not None
    assert validated.answer == "ok"
    assert validated.count == 2
    assert not res.is_fallback
    assert mock_client.chat.completions.create.call_count == 2


def test_chat_rag_returns_structured_sections_and_markdown(client, monkeypatch):
    monkeypatch.setenv("AI_DISABLE_LIVE_LLM", "false")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    payload = {
        "summary": "Peak evening demand rises because solar drops off while home cooling ramps up [src-5].",
        "keyPoints": [
            "**Solar Ramp**: Solar output drops rapidly between 17:30 and 19:30 [src-5].",
            "**Battery Support**: BESS discharges to stabilize grid frequency at 50.00 Hz [src-5].",
        ],
        "actionableTips": [
            "Shift washing machine cycles to 11:00 AM - 2:00 PM.",
            "Set AC thermostat to 24°C before 6 PM.",
        ],
        "ecoSavingsNote": "💰 Shifting 2 heavy loads avoids peak surcharges and 🌱 cuts fossil peaker use.",
        "sources": ["src-5"],
        "isInsufficient": False,
        "suggestedFollowUps": ["How does BESS help evening peak?"],
    }
    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_response(json.dumps(payload))

    with patch("services.rag.get_groq_client", return_value=mock_client):
        res = client.post("/api/chat", json={"message": "Explain the duck curve solar ramp and BESS"})

    assert res.status_code == 200
    data = res.json()
    assert "### ⚡ Key Insights" in data["reply"]
    assert "### 💰 Smart Savings & Action Steps" in data["reply"]
    assert "### 🌱 Eco & Cost Impact" in data["reply"]
    assert "src-5" in data["sources"]
    assert data["uiFormatted"] is not None
    assert "sections" in data["uiFormatted"]
    assert len(data["uiFormatted"]["sections"]["keyPoints"]) == 2
    _, kwargs = mock_client.chat.completions.create.call_args
    assert kwargs.get("response_format") == {"type": "json_object"}


def test_chat_rag_never_leaks_broken_json(client, monkeypatch):
    monkeypatch.setenv("AI_DISABLE_LIVE_LLM", "false")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    mock_client = MagicMock()
    mock_client.chat.completions.create.return_value = _mock_groq_response('{"summary": "broken json without closing')

    with patch("services.rag.get_groq_client", return_value=mock_client):
        res = client.post("/api/chat", json={"message": "Explain spinning reserve protocols"})

    assert res.status_code == 200
    data = res.json()
    assert not data["reply"].lstrip().startswith("{")
    assert data["modelUsed"] == "local-fallback"


def test_anomaly_rca_and_forecast_insights_use_structured_json(monkeypatch):
    monkeypatch.setenv("AI_DISABLE_LIVE_LLM", "false")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")

    rca_payload = {
        "summary": "Evening AC load pushed demand above target.",
        "rootCauses": ["Heatwave cooling load"],
        "regulatoryCompliance": "Crossed 105% threshold [src-2].",
        "recommendedMitigations": ["Set AC to 24°C"],
        "sources": ["src-1", "src-2"],
        "confidenceScore": 1.5,  # should clamp to 1.0
    }
    mock_rca_client = MagicMock()
    mock_rca_client.chat.completions.create.return_value = _mock_groq_response(
        f"```json\n{json.dumps(rca_payload)}\n```"
    )
    with patch("services.anomaly_detection.get_groq_client", return_value=mock_rca_client):
        rca = explain_anomaly_rca({"actualDemand": 7500, "expectedDemand": 6800, "deviationPercent": 10.3})
    assert rca["summary"] == rca_payload["summary"]
    assert rca["confidenceScore"] == 1.0
    assert rca["rootCauses"] == ["Heatwave cooling load"]

    fc_payload = {
        "peakRiskAssessment": "Peak at 21:00 raises costs.",
        "recommendedShiftingHours": "Run heavy loads 11 AM - 2 PM.",
        "tariffImpact": "Avoids +25% ToD surcharge.",
        "operationalChecklist": ["Pre-cool rooms before 5 PM"],
        "sources": ["src-2", "src-3"],
    }
    mock_fc_client = MagicMock()
    mock_fc_client.chat.completions.create.return_value = _mock_groq_response(json.dumps(fc_payload))
    with patch("services.forecasting.get_groq_client", return_value=mock_fc_client):
        fc = generate_forecast_insights_ai("24h", {"peakMW": 8400, "peakTime": "21:00", "changePercent": 4.1})
    assert fc["peakRiskAssessment"] == fc_payload["peakRiskAssessment"]
    assert fc["operationalChecklist"] == ["Pre-cool rooms before 5 PM"]
