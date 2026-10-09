import os
import re
import json
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field

from .base_agent import BaseEnergyAgent, AgentDeliberation
from .grid_dispatcher_agent import GridDispatcherAgent
from .revenue_tamper_agent import RevenueTamperAgent
from .regulatory_economist_agent import RegulatoryEconomistAgent
from .forecast_analyst_agent import ForecastAnalystAgent


class MultiAgentConsensusResponse(BaseModel):
    synthesized_directive: str
    consensus_score: float
    confidence: float
    primary_agent: str
    agents_participated: List[Dict[str, Any]]
    deliberation_traces: List[AgentDeliberation]
    all_citations: List[str]
    action_plan: List[str]
    live_context: Dict[str, Any]
    mode: str


class EnergySupervisorOrchestrator:
    """
    Central Multi-Agent Supervisor & Orchestrator for BigBachat Energy Intelligence.
    Coordinates specialized autonomous agents, manages collaborative panel debates,
    and synthesizes consensus operational directives grounded in statutory codes.
    """

    _instance: Optional["EnergySupervisorOrchestrator"] = None

    def __init__(self):
        self.dispatcher = GridDispatcherAgent()
        self.tamper = RevenueTamperAgent()
        self.economist = RegulatoryEconomistAgent()
        self.forecaster = ForecastAnalystAgent()

        self.agents_map: Dict[str, BaseEnergyAgent] = {
            self.dispatcher.agent_id: self.dispatcher,
            self.tamper.agent_id: self.tamper,
            self.economist.agent_id: self.economist,
            self.forecaster.agent_id: self.forecaster,
        }

    @classmethod
    def get_instance(cls) -> "EnergySupervisorOrchestrator":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_registry(self) -> List[Dict[str, Any]]:
        """Return metadata for all active specialist agents."""
        return [agent.get_metadata() for agent in self.agents_map.values()]

    def route_query_intent(self, query: str) -> str:
        """Classify query to select primary agent or multi-agent consensus."""
        q = query.lower()
        if any(k in q for k in ["tamper", "theft", "bypass", "meter", "voltage", "sag", "power factor", "pf"]):
            return "agent_tamper"
        if any(k in q for k in ["tariff", "tod", "surcharge", "cost", "bill", "dsm", "pricing", "inr", "rupee"]):
            return "agent_economist"
        if any(k in q for k in ["forecast", "prediction", "quantile", "xgboost", "horizon", "upper bound", "trend"]):
            return "agent_forecaster"
        if any(k in q for k in ["reserve", "peaker", "dispatch", "spinning", "frequency", "bess", "battery", "shedding"]):
            return "agent_dispatcher"
        return "panel"  # Default to collaborative consensus panel

    def execute_multi_agent_deliberation(
        self,
        query: str,
        mode: str = "auto",
        context: Optional[Dict[str, Any]] = None,
        docs: Optional[List[Dict[str, Any]]] = None,
    ) -> MultiAgentConsensusResponse:
        """
        Execute multi-agent deliberation:
        1. Select participating agents based on mode or dynamic intent.
        2. Execute individual specialist agent deliberations.
        3. Synthesize collaborative consensus directive.
        """
        telemetry = context or {}
        retrieved = docs or []

        # Determine target agents
        if mode == "auto":
            selected_route = self.route_query_intent(query)
            if selected_route == "panel":
                active_agents = list(self.agents_map.values())
            else:
                active_agents = [self.agents_map[selected_route]]
        elif mode in ["panel", "consensus", "collaborative"]:
            active_agents = list(self.agents_map.values())
        elif mode in self.agents_map:
            active_agents = [self.agents_map[mode]]
        else:
            active_agents = list(self.agents_map.values())

        # Collect deliberations from all participating agents
        deliberations: List[AgentDeliberation] = []
        for agent in active_agents:
            try:
                trace = agent.deliberate(query, telemetry, retrieved)
                deliberations.append(trace)
            except Exception as e:
                print(f"[Orchestrator] Error from {agent.name}: {e}")

        if not deliberations:
            # Fallback to dispatcher if empty
            deliberations.append(self.dispatcher.deliberate(query, telemetry, retrieved))

        # Synthesize consensus
        return self._synthesize_consensus(query, deliberations, telemetry, mode)

    def _synthesize_consensus(
        self,
        query: str,
        deliberations: List[AgentDeliberation],
        telemetry: Dict[str, Any],
        requested_mode: str,
    ) -> MultiAgentConsensusResponse:
        """Synthesize deliberations into an executive directive and action plan."""
        # Aggregate unique citations
        all_citations = []
        for d in deliberations:
            for cit in d.regulatory_citations:
                if cit not in all_citations:
                    all_citations.append(cit)

        # Calculate average confidence
        avg_conf = round(sum(d.confidence for d in deliberations) / len(deliberations), 2)

        # Derive consensus score based on confidence and agreement
        agreement_factor = 0.95 if len(deliberations) > 1 else 0.90
        consensus_score = round(avg_conf * agreement_factor * 100.0, 1)

        # Compile prioritized action plan
        action_plan = []
        for d in deliberations:
            if d.recommended_action and d.recommended_action not in action_plan:
                action_plan.append(f"**[{d.agent_name}]**: {d.recommended_action}")

        # If only 1 agent participated
        if len(deliberations) == 1:
            d = deliberations[0]
            directive = (
                f"### {d.agent_name} - Savings & Eco Guidance\n\n"
                f"{d.perspective}\n\n"
                f"**💡 Action Tip**: {d.recommended_action}\n\n"
                f"**Official Energy Guidance**: {', '.join(f'[{c}]' for c in d.regulatory_citations)}"
            )
            return MultiAgentConsensusResponse(
                synthesized_directive=directive,
                consensus_score=consensus_score,
                confidence=d.confidence,
                primary_agent=d.agent_name,
                agents_participated=[self.agents_map[d.agent_id].get_metadata()],
                deliberation_traces=deliberations,
                all_citations=all_citations,
                action_plan=[d.recommended_action],
                live_context=telemetry,
                mode=requested_mode,
            )

        # Multi-Agent Panel Synthesis
        participating_metadata = [
            self.agents_map[d.agent_id].get_metadata() for d in deliberations
        ]

        summary_points = "\n".join(
            [f"- **{d.agent_name}**: {d.perspective[:220]}..." for d in deliberations]
        )

        directive_text = (
            f"### 🤝 BigBachat Team Consensus (Savings & Eco Plan)\n\n"
            f"The **BigBachat Advisory Panel** ({len(deliberations)} energy & finance specialists) "
            f"has aligned on your query with a **{consensus_score:.1f}% Consensus Agreement**:\n\n"
            f"{summary_points}\n\n"
            f"#### 🌱 Pocket Savings & Planet Action Plan\n"
            + "\n".join([f"1. {a}" for a in action_plan])
            + f"\n\n**Official Energy Filings Consulted**: {', '.join(f'[{c}]' for c in all_citations)}"
        )

        return MultiAgentConsensusResponse(
            synthesized_directive=directive_text,
            consensus_score=consensus_score,
            confidence=avg_conf,
            primary_agent="Multi-Agent Panel",
            agents_participated=participating_metadata,
            deliberation_traces=deliberations,
            all_citations=all_citations,
            action_plan=action_plan,
            live_context=telemetry,
            mode=requested_mode,
        )

    def collaborative_anomaly_rca(self, anomaly_data: Dict[str, Any]) -> MultiAgentConsensusResponse:
        """Multi-agent investigation of a high-risk grid anomaly."""
        actual = anomaly_data.get("actualDemand", 7420)
        expected = anomaly_data.get("expectedDemand", 6850)
        dev = anomaly_data.get("deviationPercent", 8.3)
        dev_str = f"+{dev}%" if dev > 0 else f"{dev}%"

        query = f"Investigate severe demand anomaly: {actual} MW vs expected {expected} MW ({dev_str} deviation)"
        context = {
            "actualDemand": f"{actual} MW",
            "expectedDemand": f"{expected} MW",
            "deviation": dev_str,
            "deviationPercent": dev,
            "zScore": anomaly_data.get("zScore", 4.28),
            "severity": anomaly_data.get("severity", "High"),
            "hour": int(str(anomaly_data.get("time", "14:30")).split(":")[0]) if ":" in str(anomaly_data.get("time", "")) else 14,
        }
        return self.execute_multi_agent_deliberation(query, mode="panel", context=context)

    def collaborative_forecast_consensus(self, forecast_summary: Dict[str, Any]) -> MultiAgentConsensusResponse:
        """Multi-agent collaborative analysis of multi-horizon forecast peaks."""
        peak_mw = forecast_summary.get("peakMW", 7420)
        avg_mw = forecast_summary.get("averageMW", 6850)
        chg_pct = forecast_summary.get("changePercent", 8.3)
        peak_hour = forecast_summary.get("peakHour", "19:00")

        query = f"Assess forecast peak of {peak_mw} MW at {peak_hour} (+{chg_pct}% change vs baseline)"
        context = {
            "currentDemand": f"{peak_mw} MW",
            "expectedDemand": f"{avg_mw} MW",
            "deviation": f"+{chg_pct}%",
            "deviationPercent": chg_pct,
            "hour": int(str(peak_hour).split(":")[0]) if ":" in str(peak_hour) else 19,
            "upperBound": float(peak_mw) * 1.05,
        }
        return self.execute_multi_agent_deliberation(query, mode="panel", context=context)
