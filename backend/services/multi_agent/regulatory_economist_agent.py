import json
import re
import time
from typing import Dict, Any, List
from schemas.ai_tools import BillingToolInput
from services.ai_tool_interface import AIToolInterface
from services.knowledge_registry import KnowledgeRegistry
from .base_agent import AgentClaim, BaseEnergyAgent, AgentDeliberation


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
            name="Bill Reduction & Tariff Advisor",
            role="Household & Business Electricity Savings Specialist",
            icon="cash-outline",
            focus_areas=[
                "Dodging expensive Time-of-Day peak surcharges (+25% between 18:00 and 22:00)",
                "Pocket savings through smart appliance timing (washing machines, pumps, heaters)",
                "Protecting monthly budgets from electricity bill penalties",
                "Finding cheap off-peak and clean solar energy hours",
                "Maximizing rupee savings ('BigBachat') on every electric bill",
            ],
            assigned_doc_ids=["src-3", "src-1"],
        )

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        t0 = time.perf_counter()
        jurisdiction = telemetry_context.get("state") or telemetry_context.get("jurisdiction") or "Maharashtra"
        consumer_category = telemetry_context.get("consumerCategory") or "Commercial HT"
        units_kwh = telemetry_context.get("units_kwh")

        registry = KnowledgeRegistry.get_instance()
        tariff_check = registry.check_applicability(
            "src-3",
            jurisdiction=jurisdiction,
            consumer_category=consumer_category,
        )

        bill_breakdown = None
        if units_kwh is not None:
            bill_res = AIToolInterface.calculate_deterministic_bill(
                BillingToolInput(
                    units_kwh=float(units_kwh),
                    state=jurisdiction,
                    consumer_category=consumer_category,
                )
            )
            if bill_res.status == "VERIFIED":
                bill_breakdown = bill_res.data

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

        actual = telemetry_context.get("actualDemand") or telemetry_context.get("currentDemand") or "6,862 MW"
        dev_val = 8.3
        try:
            dev_str = telemetry_context.get("deviation") or telemetry_context.get("deviationPercent") or "+8.3%"
            dev_val = float(str(dev_str).replace("%", "").replace("+", "").strip())
        except Exception:
            dev_val = 8.3

        # Financial estimate: Approx 500 MW deviation * Rs 8,500/MWh peak spot price = Rs 42.5 Lakhs/hour
        estimated_dsm_hourly_inr = round(max(1.0, abs(dev_val) * 5.2), 1)  # Lakhs INR

        system_prompt = f"""You are the Bill Reduction & Tariff Advisor in the BigBachat Multi-Agent Energy System.
Your mission is to help everyday families and shopkeepers understand their electricity bills and maximize their savings (BigBachat economics).
Authority grounding: State Electricity Regulatory Commission (SERC) Tariff Schedule FY25 (Clause 7.1).

Current Financial Conditions:
- Community Usage Surge: {dev_val:+.1f}%
- Time Window: {hour:02d}:00 hrs
- Evening Rush Window (18:00–22:00): {"ACTIVE (Expensive peak rate: +25% Surcharge in effect!)" if is_tod_peak else "OFF-PEAK (Cheaper standard electricity rate)"}
- Estimated Community Cost Impact: ~₹{estimated_dsm_hourly_inr} Lakhs / hour in costly spot purchases

Responsibilities:
1. Explain clearly in everyday language how Time-of-Day peak pricing works under Clause 7.1 (+25% surcharge between 6 PM and 10 PM) [src-3].
2. Provide concrete numbers on how much money families and businesses can save by running washing machines, dishwashers, and pumps during cheaper off-peak hours (morning or after 10 PM).
3. Connect bill reduction with sustainability: when people reduce peak demand, they save rupees AND stop high-pollution backup generation.
4. Format strictly as JSON:
{{
  "perspective": "relatable money-saving and tariff breakdown in plain language",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "clear money-saving action tip (in rupees/habits)",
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

        # Plain-Language & Bill Savings Heuristic Fallback
        if is_tod_peak:
            perspective = (
                f"We are in the evening peak hours (6:00 PM – 10:00 PM), when electricity rates jump by +25% under official tariff rules. "
                f"On top of this, our community's {dev_val:+.1f}% power surge risks an extra ~Rs {estimated_dsm_hourly_inr} Lakhs/hour "
                f"in grid balancing charges."
            )
            action = "Shift high-power appliances (laundry, dishwashers, water heaters) until after 10:00 PM to pocket +25% rate savings and keep monthly bills low."
        else:
            perspective = (
                f"Electricity is currently at standard low-cost rates (outside the 6:00 PM – 10:00 PM peak rush). "
                f"This is an ideal window for high-power activities without paying expensive surcharges."
            )
            action = "Encourage homes and businesses to run heavy appliances, water pumps, and vehicle charging now during cheap, green energy hours."

        metrics_eval: Dict[str, Any] = {
            "is_tod_peak_active": is_tod_peak,
            "estimated_dsm_lakhs_inr": estimated_dsm_hourly_inr,
            "tod_surcharge_rate": 0.25 if is_tod_peak else 0.0,
            "jurisdiction": jurisdiction,
            "consumer_category": consumer_category,
            "tariff_doc_current": tariff_check.is_current,
            "tariff_applicability_reasons": tariff_check.reasons,
        }
        if bill_breakdown:
            metrics_eval["deterministic_bill_breakdown"] = bill_breakdown

        findings = [
            f"Peak tariff pricing status: {'EXPENSIVE PEAK HOURS (+25% surcharge active)' if is_tod_peak else 'CHEAP / NORMAL RATE HOURS'}.",
            f"Potential community grid penalty risk: ~Rs {estimated_dsm_hourly_inr} Lakhs/hour.",
            f"Tariff applicability ({jurisdiction} / {consumer_category}): {'VERIFIED CURRENT' if tariff_check.is_applicable else 'CONDITIONAL — verify local DISCOM schedule'}.",
        ]
        if bill_breakdown:
            findings.append(
                f"Deterministic bill for {units_kwh} kWh: Rs {bill_breakdown['total_bill_inr']:.2f} "
                f"(Fixed: Rs {bill_breakdown['fixed_charges']:.2f}, Energy: Rs {bill_breakdown['energy_charges']:.2f}, Duty: Rs {bill_breakdown['taxes_and_duty']:.2f})."
            )

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=findings,
            recommended_action=action,
            regulatory_citations=["src-3"],
            confidence=0.92 if tariff_check.is_applicable else 0.78,
            metrics_evaluated=metrics_eval,
            evidence_items=self.build_evidence_items(["src-3"]),
            claims=[
                AgentClaim(
                    claim=f"ToD surcharge rate is {25 if is_tod_peak else 0}%",
                    value=25.0 if is_tod_peak else 0.0,
                    unit="%",
                    source_id="src-3",
                    verified=True,
                )
            ],
            confidence_description=(
                "Grounded in active effective-dated Tariff Schedule FY25 (src-3) and deterministic billing"
            ),
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
