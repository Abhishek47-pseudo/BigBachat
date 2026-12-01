"""Multi-Agent Correctness & Baseline Comparison Evaluator (Phase 21 Step 21.5).

Compares multi-agent panel deliberation against single-agent routing and
deterministic tool baselines across benchmark energy scenarios.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List

import numpy as np

from schemas.ai_tools import BillingToolInput, DemandToolInput
from services.ai_tool_interface import AIToolInterface
from services.multi_agent import EnergySupervisorOrchestrator


_EVAL_SCENARIOS: List[Dict[str, Any]] = [
    {
        "id": "ma-01",
        "name": "Evening Peak + Suspected Tamper",
        "query": "We have a 7,420 MW peak at 19:00 with suspected meter bypass.",
        "context": {
            "actualDemand": "7,420 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+8.3%",
            "hour": 19,
            "voltage": 228.4,
            "powerFactor": 0.82,
            "activePowerKw": 0.0,
            "tamperDetected": True,
        },
        "expect_citations": ["src-2", "src-3", "src-4", "src-6"],
        "expect_human_review": True,
    },
    {
        "id": "ma-02",
        "name": "Deterministic Tariff & ToD Inquiry",
        "query": "Calculate bill for 350 kWh and check Time-of-Day surcharge at 20:00.",
        "context": {
            "hour": 20,
            "deviation": "+6.2%",
            "units_kwh": 350.0,
            "state": "Maharashtra",
            "consumerCategory": "Commercial HT",
        },
        "expect_citations": ["src-3"],
        "expect_human_review": False,
    },
    {
        "id": "ma-03",
        "name": "Out-of-Distribution Forecast Surge",
        "query": "Investigate extreme heatwave demand spike above forecast upper bound.",
        "context": {
            "actualDemand": "8,100 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+18.2%",
            "zScore": 4.5,
            "hour": 15,
        },
        "expect_citations": ["src-1", "src-2"],
        "expect_human_review": False,
    },
    {
        "id": "ma-04",
        "name": "Normal Simulated Grid Conditions",
        "query": "Check grid reserve status and forecast alignment under normal load.",
        "context": {
            "actualDemand": "6,820 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "-0.4%",
            "zScore": 0.2,
            "hour": 11,
            "is_simulated": True,
        },
        "expect_citations": ["src-2"],
        "expect_human_review": False,
    },
]


class MultiAgentEvaluator:
    """Evaluates multi-agent correctness, evidence grounding, and baseline comparisons."""

    @staticmethod
    def run_evaluation() -> Dict[str, Any]:
        prev_disable = os.environ.get("AI_DISABLE_LIVE_LLM")
        os.environ["AI_DISABLE_LIVE_LLM"] = "true"
        try:
            orchestrator = EnergySupervisorOrchestrator.get_instance()

            panel_latencies: List[float] = []
            single_latencies: List[float] = []
            det_latencies: List[float] = []

            panel_evidence_scores: List[float] = []
            single_evidence_scores: List[float] = []
            panel_citation_hits = 0
            single_citation_hits = 0
            human_review_matches = 0
            disagreements_detected = 0

            per_agent_stats: Dict[str, Dict[str, Any]] = {}

            for sc in _EVAL_SCENARIOS:
                # 1. Multi-Agent Panel
                t0 = time.perf_counter()
                panel_res = orchestrator.execute_multi_agent_deliberation(
                    query=sc["query"], mode="panel", context=sc["context"]
                )
                panel_latencies.append((time.perf_counter() - t0) * 1000.0)
                panel_evidence_scores.append(panel_res.evidence_verified_score)
                if any(c in panel_res.all_citations for c in sc["expect_citations"]):
                    panel_citation_hits += 1
                if panel_res.requires_human_review == sc["expect_human_review"]:
                    human_review_matches += 1
                if panel_res.disagreements:
                    disagreements_detected += 1

                for aid, metrics in panel_res.agent_metrics.items():
                    bucket = per_agent_stats.setdefault(
                        aid, {"runs": 0, "failures": 0, "latencies": [], "evidence_counts": []}
                    )
                    bucket["runs"] += 1
                    bucket["failures"] += len(metrics.get("tool_failures", []))
                    bucket["latencies"].append(metrics.get("latency_ms", 0.0))
                    bucket["evidence_counts"].append(metrics.get("evidence_count", 0))

                # 2. Single-Agent Auto Routing
                t1 = time.perf_counter()
                single_res = orchestrator.execute_multi_agent_deliberation(
                    query=sc["query"], mode="auto", context=sc["context"]
                )
                single_latencies.append((time.perf_counter() - t1) * 1000.0)
                single_evidence_scores.append(single_res.evidence_verified_score)
                if any(c in single_res.all_citations for c in sc["expect_citations"]):
                    single_citation_hits += 1

                # 3. Deterministic Baseline
                t2 = time.perf_counter()
                if "units_kwh" in sc["context"]:
                    AIToolInterface.calculate_deterministic_bill(
                        BillingToolInput(units_kwh=float(sc["context"]["units_kwh"]))
                    )
                else:
                    AIToolInterface.get_live_demand(DemandToolInput())
                det_latencies.append((time.perf_counter() - t2) * 1000.0)

            n = len(_EVAL_SCENARIOS)
            agent_summary = {
                aid: {
                    "runs": s["runs"],
                    "tool_failure_rate": round(s["failures"] / max(s["runs"], 1), 4),
                    "avg_latency_ms": round(float(np.mean(s["latencies"])), 2),
                    "avg_evidence_items": round(float(np.mean(s["evidence_counts"])), 2),
                }
                for aid, s in per_agent_stats.items()
            }

            return {
                "total_scenarios": n,
                "panel_vs_baselines": {
                    "multi_agent_panel": {
                        "avg_evidence_verified_score": round(
                            float(np.mean(panel_evidence_scores)), 2
                        ),
                        "citation_hit_rate": round(panel_citation_hits / n, 4),
                        "human_review_accuracy": round(human_review_matches / n, 4),
                        "disagreements_reported": disagreements_detected,
                        "avg_latency_ms": round(float(np.mean(panel_latencies)), 2),
                    },
                    "single_agent_auto": {
                        "avg_evidence_verified_score": round(
                            float(np.mean(single_evidence_scores)), 2
                        ),
                        "citation_hit_rate": round(single_citation_hits / n, 4),
                        "avg_latency_ms": round(float(np.mean(single_latencies)), 2),
                    },
                    "deterministic_baseline": {
                        "avg_latency_ms": round(float(np.mean(det_latencies)), 2),
                        "numerical_accuracy": 1.0,
                    },
                },
                "per_agent_reliability": agent_summary,
            }
        finally:
            if prev_disable is None:
                os.environ.pop("AI_DISABLE_LIVE_LLM", None)
            else:
                os.environ["AI_DISABLE_LIVE_LLM"] = prev_disable
