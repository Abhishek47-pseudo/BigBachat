#!/usr/bin/env python3
"""
BigBachat Energy Intelligence — Multi-Agent System Demonstration Script
Demonstrates the autonomous specialist agents, intent routing, and collaborative consensus.
"""

import os
import sys
import json
import time

# Ensure UTF-8 output on Windows console
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Add root and backend to python path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND_DIR = os.path.join(ROOT_DIR, "backend")
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from services.multi_agent import (
    EnergySupervisorOrchestrator,
    GridDispatcherAgent,
    RevenueTamperAgent,
    RegulatoryEconomistAgent,
    ForecastAnalystAgent,
)


def print_banner():
    banner = """
================================================================================
⚡ BIGBACHAT MULTI-AGENT ENERGY OPERATIONS NETWORK ⚡
Autonomous Multi-Agent Deliberation, Statutory Grounding & Consensus System
================================================================================
    """
    print(banner)


def demonstrate_specialist_agents():
    print("\n--- 1. SPECIALIST AGENT INTROSPECTION & AUDIT ---")
    orchestrator = EnergySupervisorOrchestrator.get_instance()
    registry = orchestrator.get_registry()

    for agent_meta in registry:
        print(f"\n🔹 Agent ID: {agent_meta['agent_id']}")
        print(f"   Name:     {agent_meta['name']}")
        print(f"   Role:     {agent_meta['role']}")
        print(f"   Focus:    {', '.join(agent_meta['focus_areas'][:2])}")
        print(f"   Codes:    {', '.join(agent_meta['assigned_doc_ids'])}")


def demonstrate_single_deliberations():
    print("\n\n--- 2. SPECIALIST SINGLE-DOMAIN DELIBERATIONS ---")

    # A. Grid Dispatcher: Reserve Breach
    print("\n[A] Testing GridDispatcherAgent (Reserve Threshold Analysis)...")
    dispatcher = GridDispatcherAgent()
    d_trace = dispatcher.deliberate(
        query="Demand surge detected across northern feeders",
        telemetry_context={
            "actualDemand": "7,520 MW",
            "expectedDemand": "6,800 MW",
            "deviation": "+10.6%",
        },
        retrieved_docs=[],
    )
    print(f"   Perspective: {d_trace.perspective}")
    print(f"   Mandate:     {d_trace.recommended_action}")
    print(f"   Citations:   {d_trace.regulatory_citations}")
    print(f"   Confidence:  {d_trace.confidence * 100:.1f}%")

    # B. Revenue & Tamper Investigator: Bypass
    print("\n[B] Testing RevenueTamperAgent (Telemetry Forensics)...")
    tamper = RevenueTamperAgent()
    t_trace = tamper.deliberate(
        query="Zero load recorded on industrial feeder meter MH_IND_098",
        telemetry_context={
            "meterId": "MH_IND_098",
            "voltage": 234.2,
            "activePowerKw": 0.0,
            "powerFactor": 0.74,
            "tamperDetected": True,
        },
        retrieved_docs=[],
    )
    print(f"   Perspective: {t_trace.perspective}")
    print(f"   Mandate:     {t_trace.recommended_action}")
    print(f"   Citations:   {t_trace.regulatory_citations}")
    print(f"   Confidence:  {t_trace.confidence * 100:.1f}%")

    # C. Regulatory Economist: ToD Peak & DSM
    print("\n[C] Testing RegulatoryEconomistAgent (Tariff & Penalty Evaluation)...")
    economist = RegulatoryEconomistAgent()
    e_trace = economist.deliberate(
        query="Calculate tariff surcharge for evening ramp",
        telemetry_context={
            "hour": 19,
            "actualDemand": "7,420 MW",
            "expectedDemand": "6,850 MW",
            "deviation": "+8.3%",
        },
        retrieved_docs=[],
    )
    print(f"   Perspective: {e_trace.perspective}")
    print(f"   Mandate:     {e_trace.recommended_action}")
    print(f"   Citations:   {e_trace.regulatory_citations}")
    print(f"   Confidence:  {e_trace.confidence * 100:.1f}%")

    # D. Forecasting Analyst: Quantile Breach
    print("\n[D] Testing ForecastAnalystAgent (ML Uncertainty Audit)...")
    forecaster = ForecastAnalystAgent()
    f_trace = forecaster.deliberate(
        query="Evaluate XGBoost forward envelope",
        telemetry_context={
            "actualDemand": "7,850 MW",
            "expectedDemand": "6,850 MW",
            "upperBound": 7250.0,
            "zScore": 4.12,
        },
        retrieved_docs=[],
    )
    print(f"   Perspective: {f_trace.perspective}")
    print(f"   Mandate:     {f_trace.recommended_action}")
    print(f"   Citations:   {f_trace.regulatory_citations}")
    print(f"   Confidence:  {f_trace.confidence * 100:.1f}%")


def demonstrate_collaborative_consensus():
    print("\n\n--- 3. MULTI-AGENT COLLABORATIVE PANEL DEBATE & CONSENSUS ---")
    orchestrator = EnergySupervisorOrchestrator.get_instance()

    incident_data = {
        "actualDemand": 7480.0,
        "expectedDemand": 6850.0,
        "deviationPercent": 9.2,
        "severity": "High",
        "zScore": 4.35,
        "time": "19:30",
        "date": "20 Sep",
        "voltage": 226.5,
        "powerFactor": 0.81,
    }

    print(f"Simulating Critical Multi-Dimensional Grid Incident at {incident_data['time']}...")
    print(f"Actual: {incident_data['actualDemand']} MW | Expected: {incident_data['expectedDemand']} MW | Dev: +{incident_data['deviationPercent']}%")

    consensus = orchestrator.collaborative_anomaly_rca(incident_data)

    print(f"\nConsensus Agreement: {consensus.consensus_score:.1f}%")
    print(f"Participating Specialists: {len(consensus.deliberation_traces)} agents")
    print(f"Statutory Citations: {', '.join(consensus.all_citations)}")

    print("\nSynthesized Executive Directive:")
    print(consensus.synthesized_directive)

    print("\nUnified Operational Action Plan:")
    for idx, action in enumerate(consensus.action_plan, 1):
        print(f"  {idx}. {action}")


if __name__ == "__main__":
    print_banner()
    demonstrate_specialist_agents()
    demonstrate_single_deliberations()
    demonstrate_collaborative_consensus()
    print("\n================================================================================")
    print("✅ MULTI-AGENT SYSTEM DEMONSTRATION COMPLETE: ALL AGENTS OPERATIONAL")
    print("================================================================================\n")
