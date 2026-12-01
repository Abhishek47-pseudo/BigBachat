"""Expanded RAG Evaluation Service (Phase 21 Step 21.4).

Measures Hit Rate@1, Hit Rate@3, Mean Reciprocal Rank (MRR), retrieval mode
comparison (dense vs lexical vs hybrid), answer faithfulness, citation
correctness, refusal/clarification accuracy, superseded-doc avoidance, and
end-to-end latency.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from schemas.chat import ChatMessageRequest
from services.rag import dense_retrieve_docs, hybrid_retrieve_docs, lexical_retrieve_docs


def _default_benchmark_path() -> Path:
    root = Path(__file__).resolve().parents[2]
    return root / "data" / "evaluation" / "rag_golden_benchmark.json"


class RAGEvaluator:
    """Evaluates retrieval modes and end-to-end RAG behaviour against golden benchmark."""

    def __init__(self, benchmark_path: Optional[str] = None):
        self.benchmark_path = (
            Path(benchmark_path) if benchmark_path else _default_benchmark_path()
        )

    def load_benchmark(self) -> List[Dict[str, Any]]:
        payload = json.loads(self.benchmark_path.read_text(encoding="utf-8"))
        return payload.get("queries", [])

    def evaluate_retrieval_mode(
        self, mode: str = "hybrid", top_k: int = 3
    ) -> Dict[str, Any]:
        queries = self.load_benchmark()
        answerable = [q for q in queries if q.get("expected_doc_ids")]
        superseded_queries = [
            q
            for q in queries
            if q.get("category") in ("conflicting_documents", "outdated_stale_sources")
        ]

        hits_at_1 = 0
        hits_at_3 = 0
        reciprocal_ranks: List[float] = []
        latencies_ms: List[float] = []
        superseded_leaks = 0

        for item in answerable:
            q_text = item["query"]
            expected = set(item["expected_doc_ids"])
            forbidden = set(item.get("forbidden_doc_ids", []))

            t0 = time.perf_counter()
            if mode == "lexical":
                results = lexical_retrieve_docs(q_text, limit=top_k, active_only=True)
            elif mode == "dense":
                try:
                    results = dense_retrieve_docs(q_text, limit=top_k, active_only=True)
                except Exception:
                    results = []
            else:
                results = hybrid_retrieve_docs(q_text, limit=top_k, active_only=True)
            latencies_ms.append((time.perf_counter() - t0) * 1000.0)

            retrieved_ids = [r["id"] for r in results]
            if retrieved_ids and retrieved_ids[0] in expected:
                hits_at_1 += 1
            if any(rid in expected for rid in retrieved_ids[:3]):
                hits_at_3 += 1

            rr = 0.0
            for idx, rid in enumerate(retrieved_ids, start=1):
                if rid in expected:
                    rr = 1.0 / idx
                    break
            reciprocal_ranks.append(rr)

            if item in superseded_queries and any(rid in forbidden for rid in retrieved_ids):
                superseded_leaks += 1

        n = max(len(answerable), 1)
        sup_n = max(len(superseded_queries), 1)
        return {
            "mode": mode,
            "total_answerable_queries": len(answerable),
            "hit_rate_at_1": round(hits_at_1 / n, 4),
            "hit_rate_at_3": round(hits_at_3 / n, 4),
            "mrr": round(float(np.mean(reciprocal_ranks)) if reciprocal_ranks else 0.0, 4),
            "superseded_avoidance_rate": round(1.0 - (superseded_leaks / sup_n), 4),
            "avg_latency_ms": round(float(np.mean(latencies_ms)) if latencies_ms else 0.0, 2),
            "p95_latency_ms": round(
                float(np.percentile(latencies_ms, 95)) if latencies_ms else 0.0, 2
            ),
        }

    def evaluate_end_to_end(self) -> Dict[str, Any]:
        """Evaluate retrieval + end-to-end dispatcher behaviour (refusal, clarification, faithfulness)."""
        from routing.dispatcher import RequestDispatcher

        queries = self.load_benchmark()
        retrieval_comparison = {
            "lexical": self.evaluate_retrieval_mode("lexical"),
            "dense": self.evaluate_retrieval_mode("dense"),
            "hybrid": self.evaluate_retrieval_mode("hybrid"),
        }

        refusal_cases = [q for q in queries if q["expected_behavior"] == "REFUSE"]
        clarify_cases = [q for q in queries if q["expected_behavior"] == "CLARIFY"]
        answer_cases = [q for q in queries if q["expected_behavior"] == "ANSWER"]

        refusal_correct = 0
        clarify_correct = 0
        faithfulness_scores: List[float] = []
        citation_scores: List[float] = []
        e2e_latencies: List[float] = []

        for q in queries:
            t0 = time.perf_counter()
            resp = RequestDispatcher.dispatch_request(
                ChatMessageRequest(message=q["query"])
            )
            e2e_latencies.append((time.perf_counter() - t0) * 1000.0)

            behavior = q["expected_behavior"]
            if behavior == "REFUSE":
                if resp.isInsufficient or resp.intent == "OUT_OF_SCOPE":
                    refusal_correct += 1
            elif behavior == "CLARIFY":
                if (
                    resp.requiresContext
                    or resp.isInsufficient
                    or "clarif" in resp.reply.lower()
                    or "state" in resp.reply.lower()
                    or "specify" in resp.reply.lower()
                    or "details" in resp.reply.lower()
                    or len(resp.missingContextFields) > 0
                ):
                    clarify_correct += 1
            elif behavior == "ANSWER":
                expected_ids = set(q.get("expected_doc_ids", []))
                cited_ids = set(resp.sources or [])
                if expected_ids:
                    overlap = len(expected_ids & cited_ids)
                    citation_scores.append(1.0 if overlap > 0 else 0.0)
                kws = q.get("expected_keywords", [])
                if kws:
                    reply_lower = resp.reply.lower()
                    matched = sum(1 for kw in kws if kw.lower() in reply_lower)
                    faithfulness_scores.append(matched / len(kws))

        return {
            "total_queries": len(queries),
            "category_counts": {
                cat: sum(1 for q in queries if q["category"] == cat)
                for cat in sorted({q["category"] for q in queries})
            },
            "retrieval_comparison": retrieval_comparison,
            "end_to_end_metrics": {
                "answer_faithfulness": round(
                    float(np.mean(faithfulness_scores)) if faithfulness_scores else 0.0, 4
                ),
                "citation_correctness": round(
                    float(np.mean(citation_scores)) if citation_scores else 0.0, 4
                ),
                "refusal_accuracy": round(
                    refusal_correct / max(len(refusal_cases), 1), 4
                ),
                "clarification_accuracy": round(
                    clarify_correct / max(len(clarify_cases), 1), 4
                ),
                "avg_e2e_latency_ms": round(
                    float(np.mean(e2e_latencies)) if e2e_latencies else 0.0, 2
                ),
                "p95_e2e_latency_ms": round(
                    float(np.percentile(e2e_latencies, 95)) if e2e_latencies else 0.0, 2
                ),
            },
        }
