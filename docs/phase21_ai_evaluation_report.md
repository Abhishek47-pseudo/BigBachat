# Phase 21 — Trustworthy AI, RAG & Multi-Agent Evaluation Report

**Generated:** 2026-12-01T14:52:23.400429+00:00  
**Golden Benchmark Queries:** 31 across 7 categories  
**Knowledge Registry Documents:** 7 (versioned, effective-dated)

---

## 1. Retrieval Mode Comparison (Dense vs Lexical vs Hybrid)

| Mode | Hit Rate@1 | Hit Rate@3 | MRR | Superseded Avoidance | Avg Latency (ms) | P95 Latency (ms) |
|---|---:|---:|---:|---:|---:|---:|
| Lexical | 95.00% | 100.00% | 0.9750 | 100.00% | 0.11 | 0.14 |
| Dense | 95.00% | 100.00% | 0.9750 | 100.00% | 201.81 | 205.84 |
| **Hybrid (RRF)** | **90.00%** | **100.00%** | **0.9500** | **100.00%** | **14.11** | **16.98** |

---

## 2. End-to-End RAG Quality & Safety Metrics

- **Answer Faithfulness:** 70.42%
- **Citation Correctness:** 80.00%
- **Unanswerable Refusal Accuracy:** 100.00%
- **Clarification Behaviour Accuracy:** 85.71%
- **Average End-to-End Latency:** 4.05 ms (P95: 14.13 ms)

---

## 3. Multi-Agent vs Single-Agent vs Deterministic Baselines

| Architecture | Evidence Verified Score | Citation Hit Rate | Human Review Accuracy | Avg Latency (ms) |
|---|---:|---:|---:|---:|
| Multi-Agent Panel | 97.5% | 100.00% | 100.00% | 316.53 |
| Single-Agent Auto | 100.0% | 75.00% | N/A | 0.16 |
| Deterministic Baseline | 100.0% (Exact) | N/A | N/A | 0.09 |

Disagreements explicitly surfaced by orchestrator across scenarios: **1**.
