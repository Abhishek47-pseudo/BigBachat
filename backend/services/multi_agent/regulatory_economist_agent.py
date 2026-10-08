import json
import re
from typing import Dict, Any, List
from .base_agent import BaseEnergyAgent, AgentDeliberation


class RegulatoryEconomistAgent(BaseEnergyAgent):
    """
    Regulatory Economist & Commercial Compliance Agent:
    Specializes in State Electricity Regulatory Commission (SERC) tariff matrices,
    Time-of-Day (ToD) peak surcharges (+25%), Deviation Settlement Mechanism (DSM) penalties,
    and financial arbitrage via load shifting.
    """

    def __init__(self):
        super().__init__(
            agent_id="agent_economist",
            name="Regulatory Economist",
            role="Tariff, Commercial & Compliance Specialist",
            icon="cash-outline",
            focus_areas=[
                "Time-of-Day (ToD) peak surcharges (+25% between 18:00 and 22:00)",
                "Deviation Settlement Mechanism (DSM) over/under-drawal penalties",
                "Contractual Maximum Demand (CMD) breach penalties",
                "Peak-shaving cost savings & BESS financial arbitrage",
                "Commercial consumer tariff optimization & demand response payouts",
            ],
            assigned_doc_ids=["src-3", "src-1"],
        )

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        hour = telemetry_context.get("hour")
        if hour is None:
            # Try to infer from time string if available
            time_str = telemetry_context.get("time", "")
            if ":" in time_str:
                try:
                    hour = int(time_str.split(":")[0])
                except Exception:
                    hour = 19
            else:
                hour = 19

        is_tod_peak = 18 <= hour <= 22  # SERC Clause 7.1 peak window

        actual = telemetry_context.get("actualDemand") or telemetry_context.get("currentDemand") or "7,420 MW"
        dev_val = 8.3
        try:
            dev_str = telemetry_context.get("deviation") or telemetry_context.get("deviationPercent") or "+8.3%"
            dev_val = float(str(dev_str).replace("%", "").replace("+", "").strip())
        except Exception:
            dev_val = 8.3

        # Financial estimate: Approx 500 MW deviation * Rs 8,500/MWh peak spot price = Rs 42.5 Lakhs/hour
        estimated_dsm_hourly_inr = round(max(1.0, abs(dev_val) * 5.2), 1)  # Lakhs INR

        system_prompt = f"""You are the Regulatory Economist Agent in the BigBachat Multi-Agent Energy Operations System.
Your authority is grounded in the State Electricity Regulatory Commission (SERC) Tariff Schedule FY25 (Clause 7.1) and Deviation Settlement Regulations.
Analyze the commercial and regulatory exposure:
- Demand Deviation: {dev_val:+.1f}%
- Active Hour: {hour:02d}:00 hrs
- ToD Peak Window (18:00–22:00): {"ACTIVE (+25% Tariff Surcharge in Effect)" if is_tod_peak else "OFF-PEAK (Base Commercial Rate)"}
- Estimated DSM Financial Exposure: ~Rs {estimated_dsm_hourly_inr} Lakhs / hour

Your responsibilities:
1. Compute commercial tariff exposure under ToD peak pricing rules (+25% surcharge under Clause 7.1).
2. Calculate Discom Deviation Settlement Mechanism (DSM) penalty risk from unforecasted load ramps.
3. Recommend demand response incentives and financial arbitrage (shifting discretionary load to off-peak slots 00:00-06:00).
4. Cite authoritative references like [src-3].
5. Format strictly as valid JSON:
{{
  "perspective": "commercial & tariff economic assessment",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "commercial policy or tariff arbitrage directive",
  "regulatory_citations": ["src-3"],
  "confidence": 0.94
}}"""

        user_prompt = f"Inquiry / Event: {query}\nTelemetry Context: {json.dumps(telemetry_context)}"

        raw_llm = self._call_llm(system_prompt, user_prompt)
        if raw_llm:
            try:
                match = re.search(r"\{[\s\S]*\}", raw_llm)
                if match:
                    parsed = json.loads(match.group(0))
                    raw_cits = parsed.get("regulatory_citations", ["src-3"])
                    cits = list(raw_cits)
                    if any("7.1" in str(c) or "serc" in str(c).lower() or "tariff" in str(c).lower() or "tod" in str(c).lower() for c in raw_cits) or not cits:
                        if "src-3" not in cits:
                            cits.append("src-3")

                    return AgentDeliberation(
                        agent_id=self.agent_id,
                        agent_name=self.name,
                        agent_role=self.role,
                        perspective=parsed.get("perspective", ""),
                        key_findings=parsed.get("key_findings", []),
                        recommended_action=parsed.get("recommended_action", ""),
                        regulatory_citations=cits,
                        confidence=float(parsed.get("confidence", 0.93)),
                        metrics_evaluated={
                            "is_tod_peak_active": is_tod_peak,
                            "estimated_dsm_lakhs_inr": estimated_dsm_hourly_inr,
                            "tod_surcharge_rate": 0.25 if is_tod_peak else 0.0,
                        },
                    )
            except Exception:
                pass

        # Deterministic Heuristic Fallback
        if is_tod_peak:
            perspective = (
                f"Operational telemetry falls squarely inside the SERC Time-of-Day (ToD) peak surcharge window "
                f"(18:00–22:00, Clause 7.1). A +25% commercial tariff surcharge applies. Concurrently, the {dev_val:+.1f}% "
                f"unforecasted demand surge exposes the distribution utility to Deviation Settlement Mechanism (DSM) penalties "
                f"estimated at ~Rs {estimated_dsm_hourly_inr} Lakhs per hour."
            )
            action = "Notify high-tension commercial subscribers of peak surcharge status; offer automated demand-response rebate of Rs 2.50/kWh for voluntary 15% load curtailment."
        else:
            perspective = (
                f"Current consumption occurs outside the statutory ToD peak window. Standard base tariff applies. "
                f"DSM penalty exposure is moderate (~Rs {estimated_dsm_hourly_inr} Lakhs) due to off-peak wholesale market liquidity."
            )
            action = "Incentivize commercial subscribers to pre-charge cold storage and EV fleets prior to the 18:00 ToD peak onset."

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=[
                f"ToD statutory status: {'PEAK SURCHARGE (+25%)' if is_tod_peak else 'BASE RATE'}.",
                f"Projected utility DSM penalty liability: ~Rs {estimated_dsm_hourly_inr} Lakhs/hour.",
                "Clause 7.1 contractual maximum demand monitoring active.",
            ],
            recommended_action=action,
            regulatory_citations=["src-3"],
            confidence=0.92,
            metrics_evaluated={
                "is_tod_peak_active": is_tod_peak,
                "estimated_dsm_lakhs_inr": estimated_dsm_hourly_inr,
                "tod_surcharge_rate": 0.25 if is_tod_peak else 0.0,
            },
        )
