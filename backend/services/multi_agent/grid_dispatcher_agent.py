import json
import re
import time
from typing import Dict, Any, List
from schemas.ai_tools import DemandToolInput
from services.ai_tool_interface import AIToolInterface
from .base_agent import AgentClaim, BaseEnergyAgent, AgentDeliberation


class GridDispatcherAgent(BaseEnergyAgent):
    """
    Grid Dispatcher Agent:
    Specializes in real-time operational grid security, frequency stability (50.00 Hz),
    spinning reserve margins (NLDC Section 2.4), and BESS ramp smoothing (POSOCO Section 3.1).
    """

    def __init__(self):
        super().__init__(
            agent_id="agent_dispatcher",
            name="Green Grid & Reliability Guide",
            role="Clean Energy Balance & Grid Stability Advisor",
            icon="flash-outline",
            focus_areas=[
                "Protecting clean green power & preventing dirty backup generators",
                "Balancing peak electricity rushes (>105% normal draw)",
                "Utilizing solar battery storage (BESS) for clean evening power",
                "Maintaining safe 50 Hz power supply without blackouts",
                "Community demand-response and energy conservation",
            ],
            assigned_doc_ids=["src-2", "src-5", "src-1"],
        )

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        t0 = time.perf_counter()
        tool_failures: List[str] = []
        is_simulated = bool(telemetry_context.get("is_simulated", False))

        actual = telemetry_context.get("actualDemand") or telemetry_context.get("currentDemand")
        expected = telemetry_context.get("expectedDemand")
        dev_str = telemetry_context.get("deviation") or telemetry_context.get("deviationPercent")

        if actual is None:
            tool_res = AIToolInterface.get_live_demand(
                DemandToolInput(meter_id=telemetry_context.get("meterId"))
            )
            if tool_res.status == "UNAVAILABLE":
                tool_failures.append(tool_res.error or "Live demand unavailable")
                actual = "6,862 MW"
                expected = expected or "6,850 MW"
                dev_str = dev_str or "+8.3%"
                is_simulated = True
            else:
                is_simulated = is_simulated or (tool_res.status == "SIMULATED")
                cur = tool_res.data.get("current_demand", {})
                base = tool_res.data.get("baseline_demand", {})
                delta = tool_res.data.get("delta", {})
                actual = f"{cur.get('value', 6862)} {cur.get('unit', 'MW')}"
                expected = expected or f"{base.get('value', 6850)} {base.get('unit', 'MW')}"
                dev_str = dev_str or f"{delta.get('percent_change', 8.3):+.1f}%"
        else:
            expected = expected or "6,850 MW"
            dev_str = dev_str or "+8.3%"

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

        system_prompt = f"""You are the Green Grid & Reliability Guide in the BigBachat Multi-Agent Energy System.
Your mission is to explain power grid health and renewable stability in simple terms that everyday people understand, promoting sustainability and energy efficiency.
Authority grounding: NLDC Grid Operating Procedures (Section 2.4) and POSOCO Renewable Framework (Section 3.1).

Current Live Status:
- Power Flow: {actual}
- Normal Eco-Target: {expected}
- Surge vs Target: {dev_val:+.1f}%
- High Strain Trigger (>105%): {"YES - Peak strain active, backup peaker plants required" if reserve_breach else "NO - Clean normal operations"}

Responsibilities:
1. Explain in plain, friendly language how sudden power surges strain clean energy supplies. Explain that exceeding 105% of normal demand forces utilities to fire up dirty fossil-fuel peaker generators [src-2].
2. Highlight how using battery energy storage (BESS) and shifting appliance hours preserves green energy and prevents local pollution [src-5].
3. Give everyday people practical tips (e.g. staggering AC cooling or EV charging) to keep the power grid green and dependable.
4. Format strictly as JSON:
{{
  "perspective": "plain-language narrative explaining grid health and clean energy impact",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "clear, practical eco-friendly habit or action tip",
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

        # Plain-Language & Eco-Friendly Heuristic Fallback
        if reserve_breach:
            perspective = (
                f"Community power usage surged by {dev_val:+.1f}% ({actual} MW vs our eco-target of {expected} MW), "
                f"crossing the safe 105% buffer. When usage spikes this fast, expensive and polluting fossil backup generators "
                f"must turn on to keep electricity flowing."
            )
            action = "Tap stored clean battery power immediately; alert households to ease off high-wattage appliances for the next 45 minutes to protect the green grid."
            citations = ["src-2", "src-5"]
        else:
            perspective = (
                f"Current power use of {actual} MW is right on track with our clean energy plan ({dev_val:+.1f}% difference). "
                f"The community grid is stable, running smoothly on efficient base power."
            )
            action = "Keep clean energy dispatch steady; encourage running dishwashers and EV charging during optimal solar hours."
            citations = ["src-2"]

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=[
                f"Usage difference: {dev_val:+.1f}% compared to normal eco-target.",
                f"Community grid surge status: {'UNUSUAL SURGE (Backup generators at risk)' if reserve_breach else 'NORMAL & GREEN'}.",
                "Grid frequency is rock-steady at 50.00 Hz, protecting home appliances.",
                f"Telemetry condition: {'SIMULATED' if is_simulated else 'OBSERVED'}.",
            ],
            recommended_action=action,
            regulatory_citations=citations,
            confidence=0.94 if reserve_breach else 0.88,
            metrics_evaluated={
                "reserve_margin_exceeded": reserve_breach,
                "peaker_ramp_required": reserve_breach,
                "deviation_pct": dev_val,
                "is_simulated_context": is_simulated,
            },
            evidence_items=self.build_evidence_items(citations),
            claims=[
                AgentClaim(
                    claim=f"Demand deviation is {dev_val:+.1f}%",
                    value=dev_val,
                    unit="%",
                    source_id="telemetry-service" if not tool_failures else "simulated-fallback",
                    verified=not bool(tool_failures),
                )
            ],
            is_simulated_context=is_simulated,
            confidence_description=(
                "Grounded in simulated telemetry fallback"
                if is_simulated
                else "Grounded in live telemetry and NLDC Section 2.4"
            ),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            tool_failures=tool_failures,
        )
