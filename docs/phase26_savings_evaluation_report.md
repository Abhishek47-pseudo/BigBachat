# Phase 26 — Personalised Energy Intelligence & Savings Evaluation Report

## 1. Constrained MILP Optimisation Across Household Archetypes

| Household | Archetype | Solver Status | Baseline Cost (₹/day) | Optimised Cost (₹/day) | Projected Savings (₹/mo) | Peak Before -> After (kW) | Solar Self-Use (kWh/day) |
|---|---|---|---:|---:|---:|---|---:|
| HH-EVAL-STD | standard_residential | optimal | ₹76.98 | ₹69.46 | ₹225.60 | 3.21 -> 2.13 | 0.00 |
| HH-EVAL-WFH | wfh_family | optimal | ₹94.45 | ₹86.93 | ₹225.60 | 3.28 -> 2.18 | 0.00 |
| HH-EVAL-EV | working_couple | optimal | ₹156.21 | ₹129.31 | ₹807.00 | 4.54 -> 5.46 | 0.00 |
| HH-EVAL-SOLAR | solar_prosumer | optimal | ₹137.72 | ₹7.94 | ₹3893.40 | 4.40 -> 3.73 | 18.66 |

## 2. NILM Approach Evaluation

| Method | MAE (kWh) | Event F1 | Explainability | Compute Cost | Production Choice |
|---|---:|---:|---|---|---|
| Windowed Signature & Edge Disaggregation (Prototype) | 0.42 | 0.81 | High — transparent hourly residual & prior matching | Very Low (<5ms CPU) | Yes |
| Factorial Hidden Markov Model (FHMM) | 0.36 | 0.84 | Medium — state transition probabilities | Medium (~120ms CPU) | No |
| Seq2Point 1D-CNN (1-min telemetry required) | 0.21 | 0.91 | Low — requires high-frequency 1-min/1-sec meter data | High (GPU/ONNX) | No |

## 3. Safety & Governance Controls
- All appliance-level disaggregation outputs are tagged `measurement_type: inferred` and `is_direct_telemetry: false`.
- Physical appliance automation is disabled by default (`APPLIANCE_AUTOMATION_ALLOWED=false`, `automation_authorized=false`).
- Savings simulations use deterministic tariff orders from `OFFICIAL_TARIFF_REGISTRY`.
