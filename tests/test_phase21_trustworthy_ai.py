"""Phase 21 Test Suite — Trustworthy AI, RAG & Multi-Agent Evaluation."""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ["AI_DISABLE_LIVE_LLM"] = "true"

from main import app
from schemas.ai_tools import (
    AnomalyToolInput,
    BillingToolInput,
    DemandToolInput,
    ForecastToolInput,
    NumericFact,
)
from schemas.chat import ChatMessageRequest
from schemas.response_contract import ResponseStatus, SourceType, StructuredAIResponse
from services.ai_tool_interface import AIToolInterface
from services.knowledge_registry import (
    AuthorityLevel,
    DocumentStatus,
    KnowledgeDocument,
    KnowledgeRegistry,
)
from services.llm_client import ResilientLLMClient
from services.multi_agent import EnergySupervisorOrchestrator, RevenueTamperAgent
from services.multi_agent_evaluator import MultiAgentEvaluator
from services.rag import hybrid_retrieve_docs, lexical_retrieve_docs
from services.rag_evaluator import RAGEvaluator
from services.response_formatter import ResponseFormatter
from routing.dispatcher import RequestDispatcher
from validation.ai_response_validator import validate_structured_response


# ---------------------------------------------------------------------------
# Step 21.1 — Typed AI Tool Interface
# ---------------------------------------------------------------------------

def test_typed_ai_tool_interfaces():
    schemas = AIToolInterface.get_tool_schemas()
    assert set(schemas.keys()) == {
        "get_live_demand",
        "get_demand_forecast",
        "calculate_deterministic_bill",
        "detect_demand_anomaly",
        "get_meter_telemetry",
    }

    bill_res = AIToolInterface.calculate_deterministic_bill(
        BillingToolInput(units_kwh=250.0)
    )
    assert bill_res.status == "VERIFIED"
    assert any(f.key == "total_bill_inr" and f.value > 0 for f in bill_res.numeric_facts)

    null_demand = AIToolInterface.get_live_demand(DemandToolInput(force_null=True))
    assert null_demand.status == "UNAVAILABLE"
    assert null_demand.numeric_facts == []

    fc_res = AIToolInterface.get_demand_forecast(ForecastToolInput(horizon="24h"))
    assert fc_res.status in ("ESTIMATED", "UNAVAILABLE")

    anom_res = AIToolInterface.detect_demand_anomaly(
        AnomalyToolInput(demand_mw=7500.0, expected_mw=6800.0, hour=19)
    )
    assert anom_res.status == "VERIFIED"


# ---------------------------------------------------------------------------
# Step 21.2 & 21.3 — Structured Response Contracts, Validation & Failure Handling
# ---------------------------------------------------------------------------

def test_structured_response_rejects_unsupported_numeric_claims():
    facts = [
        NumericFact(key="total_bill_inr", value=1800.0, unit="INR", source_id="billing")
    ]
    contract = StructuredAIResponse(
        request_id="req-1",
        answer_text="Your verified bill is ₹1800.00, and your neighbor paid ₹9999.00 [src-3].",
        source_type=SourceType.DETERMINISTIC_BILLING,
        response_status=ResponseStatus.VERIFIED,
    )
    validated = validate_structured_response(
        contract,
        authoritative_facts=facts,
        retrieved_docs=[{"id": "src-3", "excerpt": "Tariff Schedule FY25"}],
        strict=True,
    )
    assert validated.validation_passed is False
    assert len(validated.rejected_claims) == 1
    assert validated.rejected_claims[0].value == 9999.0


def test_response_validation_detects_stale_and_incomplete_and_formats_ui():
    old_ts = (datetime.now(timezone.utc) - timedelta(hours=10)).isoformat()
    contract = StructuredAIResponse(
        request_id="req-2",
        answer_text="Demand is 6850 MW ```unclosed",
        data_freshness_timestamp=old_ts,
        source_type=SourceType.LIVE_TELEMETRY,
        response_status=ResponseStatus.VERIFIED,
    )
    validated = validate_structured_response(
        contract,
        authoritative_facts=[
            NumericFact(key="demand", value=6850.0, unit="MW", source_id="scada")
        ],
    )
    assert validated.is_complete is False
    assert validated.response_status in (ResponseStatus.STALE, ResponseStatus.UNAVAILABLE)
    ui = ResponseFormatter.format_for_ui(validated)
    assert "could not complete" in ui["formattedText"].lower()
    assert ui["statusBadge"]["tone"] in ("warning", "danger")


def test_resilient_llm_controlled_fallback_never_fabricates_metrics():
    fallback = ResilientLLMClient.controlled_fallback("timeout")
    assert fallback.is_fallback is True
    assert "no estimated or synthetic metrics" in fallback.content.lower()


def test_dispatcher_attaches_response_contract():
    resp = RequestDispatcher.dispatch_request(
        ChatMessageRequest(message="Is electricity 25% higher after 6 PM?")
    )
    assert resp.responseContract is not None
    assert resp.uiFormatted is not None
    assert resp.responseContract.response_status in (
        ResponseStatus.VERIFIED,
        ResponseStatus.SIMULATED,
    )


# ---------------------------------------------------------------------------
# Step 21.4 — Expanded RAG Evaluation & Hybrid Retrieval
# ---------------------------------------------------------------------------

def test_rag_golden_benchmark_and_hybrid_retrieval():
    evaluator = RAGEvaluator()
    queries = evaluator.load_benchmark()
    assert len(queries) >= 30
    categories = {q["category"] for q in queries}
    assert {
        "direct_factual",
        "paraphrased",
        "ambiguous_incomplete",
        "unanswerable",
        "conflicting_documents",
        "outdated_stale_sources",
        "clarification_required",
    }.issubset(categories)

    lex_docs = lexical_retrieve_docs("Tariff Schedule FY25 ToD surcharge 25%", limit=3)
    assert lex_docs[0]["id"] == "src-3"
    assert all(d["id"] != "src-3-fy24" for d in lex_docs)

    hyb_docs = hybrid_retrieve_docs("voltage 230V power factor CEA", limit=3)
    assert any(d["id"] == "src-4" for d in hyb_docs)

    summary = evaluator.evaluate_end_to_end()
    assert summary["retrieval_comparison"]["hybrid"]["hit_rate_at_3"] >= 0.85
    assert summary["retrieval_comparison"]["hybrid"]["superseded_avoidance_rate"] == 1.0
    assert summary["end_to_end_metrics"]["refusal_accuracy"] >= 0.75


# ---------------------------------------------------------------------------
# Step 21.5 & 21.6 — Multi-Agent Correctness & Specialist Improvements
# ---------------------------------------------------------------------------

def test_multi_agent_evidence_disagreement_and_human_review():
    orchestrator = EnergySupervisorOrchestrator.get_instance()
    res = orchestrator.execute_multi_agent_deliberation(
        query="Investigate 7420 MW peak with suspected meter bypass",
        mode="panel",
        context={
            "actualDemand": "7,420 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+8.3%",
            "hour": 19,
            "voltage": 228.4,
            "powerFactor": 0.82,
            "activePowerKw": 0.0,
            "tamperDetected": True,
            "units_kwh": 320.0,
            "state": "Maharashtra",
            "consumerCategory": "Commercial HT",
        },
    )
    assert res.consensus_is_not_proof is True
    assert res.evidence_validation_passed is True
    assert res.evidence_verified_score > 0
    assert res.requires_human_review is True
    assert len(res.disagreements) >= 1
    assert len(res.agent_metrics) == 4
    # Economist must include deterministic bill breakdown
    econ = next(d for d in res.deliberation_traces if d.agent_id == "agent_economist")
    assert "deterministic_bill_breakdown" in econ.metrics_evaluated


def test_tamper_agent_detection_rate_tracking():
    rates = RevenueTamperAgent.evaluate_detection_rates(
        predictions=[True, False, True, False],
        ground_truth=[True, False, False, True],
    )
    assert rates["false_positive_rate"] == 0.5
    assert rates["false_negative_rate"] == 0.5


def test_multi_agent_evaluator_baselines():
    report = MultiAgentEvaluator.run_evaluation()
    assert report["total_scenarios"] >= 4
    assert "multi_agent_panel" in report["panel_vs_baselines"]
    assert "single_agent_auto" in report["panel_vs_baselines"]
    assert "deterministic_baseline" in report["panel_vs_baselines"]


# ---------------------------------------------------------------------------
# Step 21.7 — Knowledge Base Maintenance & API Endpoints
# ---------------------------------------------------------------------------

def test_knowledge_registry_versioning_supersession_and_review():
    reg = KnowledgeRegistry(registry_path=str(ROOT / "data" / "knowledge" / "_test_reg.json"))
    fy24_check = reg.check_applicability("src-3-fy24")
    assert fy24_check.is_current is False
    assert fy24_check.status == DocumentStatus.SUPERSEDED
    assert fy24_check.superseded_by == "src-3"

    draft = KnowledgeDocument(
        doc_id="src-test-draft",
        version="1.0",
        title="Draft Solar Net Metering Policy",
        section="Section 1",
        author="SERC",
        doc_type="Policy",
        excerpt="Net metering cap 500 kW.",
        published_date=date.today().isoformat(),
        effective_from=date.today().isoformat(),
        authority_level=AuthorityLevel.REGULATORY,
    )
    pending = reg.submit_for_review(draft)
    assert pending.status == DocumentStatus.PENDING_REVIEW
    assert reg.check_applicability("src-test-draft").is_applicable is False

    approved = reg.approve_document("src-test-draft", reviewer="qa-lead")
    assert approved.status == DocumentStatus.ACTIVE
    assert reg.check_applicability("src-test-draft").is_applicable is True


def test_phase21_api_endpoints():
    client = TestClient(app)
    r1 = client.get("/api/ai/knowledge/registry")
    assert r1.status_code == 200
    assert r1.json()["active_documents"] >= 5

    r2 = client.get("/api/ai/tools/schema")
    assert r2.status_code == 200
    assert "calculate_deterministic_bill" in r2.json()["tools"]

    r3 = client.post("/api/ai/evaluate/rag")
    assert r3.status_code == 200
    assert "retrieval_comparison" in r3.json()

    r4 = client.post("/api/ai/evaluate/multi-agent")
    assert r4.status_code == 200
    assert "panel_vs_baselines" in r4.json()
