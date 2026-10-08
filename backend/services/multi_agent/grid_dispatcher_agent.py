import json
import re
from typing import Dict, Any, List
from .base_agent import BaseEnergyAgent, AgentDeliberation


class GridDispatcherAgent(BaseEnergyAgent):
    """
    Grid Dispatcher Agent:
    Specializes in real-time operational grid security, frequency stability (50.00 Hz),
    spinning reserve margins (NLDC Section 2.4), and BESS ramp smoothing (POSOCO Section 3.1).
    """

    def __init__(self):
        super().__init__(
            agent_id="agent_dispatcher",
            name="Grid Dispatcher",
            role="Operational Dispatch & Reserves Specialist",
            icon="flash-outline",
            focus_areas=[
                "Spinning reserve thresholds (>105% baseline)",
                "Peaker plant activation (Western Substation Units 3 & 4)",
                "BESS discharge dispatch (0.8C rate ramp smoothing)",
                "Frequency stabilization (50.00 ± 0.05 Hz)",
                "Dynamic load shedding & islanding contingencies",
            ],
            assigned_doc_ids=["src-2", "src-5", "src-1"],
        )

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        actual = telemetry_context.get("actualDemand") or telemetry_context.get("currentDemand") or "7,420 MW"
        expected = telemetry_context.get("expectedDemand") or "6,850 MW"
        dev_str = telemetry_context.get("deviation") or telemetry_context.get("deviationPercent") or "+8.3%"

        # Numeric extraction for heuristic validation
        dev_val = 8.3
        try:
            if isinstance(dev_str, (int, float)):
                dev_val = float(dev_str)
            else:
                dev_val = float(str(dev_str).replace("%", "").replace("+", "").strip())
        except Exception:
            dev_val = 8.3

        reserve_breach = dev_val > 5.0  # >105% baseline triggers NLDC Section 2.4

        system_prompt = f"""You are the Grid Dispatcher Agent in the BigBachat Multi-Agent Energy Operations System.
Your authority is derived from NLDC Grid Operating Procedures (Section 2.4) and POSOCO Renewable Integration Framework (Section 3.1).
Analyze the query and telemetry from an operational dispatch perspective:
- System Demand: {actual}
- Expected Baseline: {expected}
- Deviation: {dev_val:+.1f}%
- Reserve Breach (>105%): {"YES - Immediate Reserve Dispatch Mandated" if reserve_breach else "NO - Normal Reserve Margins"}

Your responsibilities:
1. Assess frequency stability, ramping strain, and spinning reserve margins.
2. If demand exceeds 105% baseline (+5% deviation), mandate Western Substation Peaker Units 3 & 4 activation within 15 minutes.
3. Recommend BESS discharge at 0.8C rate during net-load ramp transitions (17:30-19:30).
4. Cite authoritative codes like [src-2] or [src-5].
5. Format your response strictly as valid JSON:
{{
  "perspective": "operational dispatch narrative",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "operational dispatch command",
  "regulatory_citations": ["src-2", "src-5"],
  "confidence": 0.95
}}"""

        user_prompt = f"Inquiry / Event: {query}\nTelemetry Context: {json.dumps(telemetry_context)}"

        raw_llm = self._call_llm(system_prompt, user_prompt)
        if raw_llm:
            try:
                match = re.search(r"\{[\s\S]*\}", raw_llm)
                if match:
                    parsed = json.loads(match.group(0))
                    raw_cits = parsed.get("regulatory_citations", ["src-2"])
                    cits = list(raw_cits)
                    if any("2.4" in str(c) or "nldc" in str(c).lower() or "reserve" in str(c).lower() for c in raw_cits) or not cits:
                        if "src-2" not in cits:
                            cits.append("src-2")
                    if any("3.1" in str(c) or "posoco" in str(c).lower() or "bess" in str(c).lower() for c in raw_cits):
                        if "src-5" not in cits:
                            cits.append("src-5")

                    return AgentDeliberation(
                        agent_id=self.agent_id,
                        agent_name=self.name,
                        agent_role=self.role,
                        perspective=parsed.get("perspective", ""),
                        key_findings=parsed.get("key_findings", []),
                        recommended_action=parsed.get("recommended_action", ""),
                        regulatory_citations=cits,
                        confidence=float(parsed.get("confidence", 0.92)),
                        metrics_evaluated={
                            "reserve_margin_exceeded": reserve_breach,
                            "peaker_ramp_required": reserve_breach,
                            "deviation_pct": dev_val,
                        },
                    )
            except Exception:
                pass

        # Deterministic Domain-Grounded Heuristic Fallback
        if reserve_breach:
            perspective = (
                f"Grid telemetry indicates an operational demand surge of {dev_val:+.1f}% ({actual} vs {expected} baseline), "
                f"breaching the 105% day-ahead operating envelope stipulated in NLDC Section 2.4. Western Substation peaker units "
                f"must transition to primary ramp status immediately."
            )
            action = "Dispatch Western Substation Peaker Units 3 and 4 within 15 minutes; trigger 0.8C rate BESS discharge to buffer frequency at 50.00 Hz."
            citations = ["src-2", "src-5"]
        else:
            perspective = (
                f"Current load of {actual} remains within nominal spinning reserve tolerances ({dev_val:+.1f}% deviation). "
                f"Primary frequency control reserves remain adequate at 50.00 Hz (±0.05 Hz)."
            )
            action = "Maintain baseline economic dispatch; continue monitoring 15-minute net-load ramp gradients."
            citations = ["src-2"]

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=[
                f"Demand deviation calculated at {dev_val:+.1f}%.",
                f"NLDC 105% reserve threshold breach status: {'CRITICAL' if reserve_breach else 'NOMINAL'}.",
                "Grid frequency target set to 50.00 Hz with ±0.05 Hz statutory band.",
            ],
            recommended_action=action,
            regulatory_citations=citations,
            confidence=0.94 if reserve_breach else 0.88,
            metrics_evaluated={
                "reserve_margin_exceeded": reserve_breach,
                "peaker_ramp_required": reserve_breach,
                "deviation_pct": dev_val,
            },
        )
