"""Run Phase 21 RAG & Multi-Agent Evaluations and generate report."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("AI_DISABLE_LIVE_LLM", "true")

from services.knowledge_registry import KnowledgeRegistry
from services.multi_agent_evaluator import MultiAgentEvaluator
from services.rag_evaluator import RAGEvaluator


def main() -> None:
    rag_eval = RAGEvaluator()
    rag_summary = rag_eval.evaluate_end_to_end()
    ma_summary = MultiAgentEvaluator.run_evaluation()
    kb_docs = KnowledgeRegistry.get_instance().list_documents(include_inactive=True)

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "rag_evaluation": rag_summary,
        "multi_agent_evaluation": ma_summary,
        "knowledge_base_documents": len(kb_docs),
    }

    out_json = ROOT / "data" / "evaluation" / "phase21_eval_summary.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    ret = rag_summary["retrieval_comparison"]
    e2e = rag_summary["end_to_end_metrics"]
    pvb = ma_summary["panel_vs_baselines"]

    report_md = f"""# Phase 21 — Trustworthy AI, RAG & Multi-Agent Evaluation Report

**Generated:** {summary['generated_at']}  
**Golden Benchmark Queries:** {rag_summary['total_queries']} across 7 categories  
**Knowledge Registry Documents:** {len(kb_docs)} (versioned, effective-dated)

---

## 1. Retrieval Mode Comparison (Dense vs Lexical vs Hybrid)

| Mode | Hit Rate@1 | Hit Rate@3 | MRR | Superseded Avoidance | Avg Latency (ms) | P95 Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Lexical | {ret['lexical']['hit_rate_at_1']:.2%} | {ret['lexical']['hit_rate_at_3']:.2%} | {ret['lexical']['mrr']:.4f} | {ret['lexical']['superseded_avoidance_rate']:.2%} | {ret['lexical']['avg_latency_ms']:.2f} | {ret['lexical']['p95_latency_ms']:.2f} |
| Dense | {ret['dense']['hit_rate_at_1']:.2%} | {ret['dense']['hit_rate_at_3']:.2%} | {ret['dense']['mrr']:.4f} | {ret['dense']['superseded_avoidance_rate']:.2%} | {ret['dense']['avg_latency_ms']:.2f} | {ret['dense']['p95_latency_ms']:.2f} |
| **Hybrid (RRF)** | **{ret['hybrid']['hit_rate_at_1']:.2%}** | **{ret['hybrid']['hit_rate_at_3']:.2%}** | **{ret['hybrid']['mrr']:.4f}** | **{ret['hybrid']['superseded_avoidance_rate']:.2%}** | **{ret['hybrid']['avg_latency_ms']:.2f}** | **{ret['hybrid']['p95_latency_ms']:.2f}** |

---

## 2. End-to-End RAG Quality & Safety Metrics

- **Answer Faithfulness:** {e2e['answer_faithfulness']:.2%}
- **Citation Correctness:** {e2e['citation_correctness']:.2%}
- **Unanswerable Refusal Accuracy:** {e2e['refusal_accuracy']:.2%}
- **Clarification Behaviour Accuracy:** {e2e['clarification_accuracy']:.2%}
- **Average End-to-End Latency:** {e2e['avg_e2e_latency_ms']:.2f} ms (P95: {e2e['p95_e2e_latency_ms']:.2f} ms)

---

## 3. Multi-Agent vs Single-Agent vs Deterministic Baselines

| Architecture | Evidence Verified Score | Citation Hit Rate | Human Review Accuracy | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| Multi-Agent Panel | {pvb['multi_agent_panel']['avg_evidence_verified_score']:.1f}% | {pvb['multi_agent_panel']['citation_hit_rate']:.2%} | {pvb['multi_agent_panel']['human_review_accuracy']:.2%} | {pvb['multi_agent_panel']['avg_latency_ms']:.2f} |
| Single-Agent Auto | {pvb['single_agent_auto']['avg_evidence_verified_score']:.1f}% | {pvb['single_agent_auto']['citation_hit_rate']:.2%} | N/A | {pvb['single_agent_auto']['avg_latency_ms']:.2f} |
| Deterministic Baseline | 100.0% (Exact) | N/A | N/A | {pvb['deterministic_baseline']['avg_latency_ms']:.2f} |

Disagreements explicitly surfaced by orchestrator across scenarios: **{pvb['multi_agent_panel']['disagreements_reported']}**.
"""

    out_md = ROOT / "docs" / "phase21_ai_evaluation_report.md"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text(report_md, encoding="utf-8")
    print(f"Phase 21 evaluation report written to {out_md}")


if __name__ == "__main__":
    main()
