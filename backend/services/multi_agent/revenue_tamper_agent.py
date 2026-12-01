import json
import re
import time
from typing import Dict, Any, List
from .base_agent import AgentClaim, BaseEnergyAgent, AgentDeliberation


class RevenueTamperAgent(BaseEnergyAgent):
    """
    Revenue Protection & Tamper Investigator Agent:
    Specializes in smart meter telemetry forensics, phase imbalance detection,
    zero-consumption bypass fraud (BIS IS 16444), and voltage/power factor compliance (CEA Section 5.3).
    """

    def __init__(self):
        super().__init__(
            agent_id="agent_tamper",
            name="Meter Safety & Bill Accuracy Specialist",
            role="Appliance Safety & Accurate Billing Auditor",
            icon="shield-checkmark-outline",
            focus_areas=[
                "Safe home voltage (216V - 244V) to prevent appliance burnout and costly repairs",
                "Appliance energy efficiency (power factor) to avoid penalty surcharges",
                "Smart meter wiring health and preventing hazardous electrical faults",
                "Protecting consumer bills from measurement errors or illegal tampering",
                "Ensuring fair billing and long appliance lifespan",
            ],
            assigned_doc_ids=["src-4", "src-6"],
        )

    @staticmethod
    def evaluate_detection_rates(
        predictions: List[bool], ground_truth: List[bool]
    ) -> Dict[str, float]:
        """Track false-positive and false-negative rates for tamper investigation."""
        if not predictions or len(predictions) != len(ground_truth):
            return {"false_positive_rate": 0.0, "false_negative_rate": 0.0}
        fp = sum(1 for p, g in zip(predictions, ground_truth) if p and not g)
        fn = sum(1 for p, g in zip(predictions, ground_truth) if not p and g)
        neg = sum(1 for g in ground_truth if not g)
        pos = sum(1 for g in ground_truth if g)
        return {
            "false_positive_rate": round(fp / max(neg, 1), 4),
            "false_negative_rate": round(fn / max(pos, 1), 4),
        }

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        t0 = time.perf_counter()
        v_raw = telemetry_context.get("voltage")
        voltage = float(v_raw) if v_raw is not None else 230.0

        pf_raw = telemetry_context.get("powerFactor")
        pf = float(pf_raw) if pf_raw is not None else 0.92

        kw_raw = telemetry_context.get("activePowerKw")
        power_kw = float(kw_raw) if kw_raw is not None else 1.8

        tamper_flag = bool(telemetry_context.get("tamperDetected", False))
        meter_id = telemetry_context.get("meterId", "MH_MTR_UNKNOWN")

        # CEA Section 5.3 standards:
        voltage_abnormal = voltage < 216.2 or voltage > 243.8
        pf_penalty = pf < 0.85
        bypass_risk = tamper_flag or (voltage > 215.0 and power_kw <= 0.001)

        system_prompt = f"""You are the Meter Safety & Bill Accuracy Specialist in the BigBachat System.
Your mission is to protect consumer wallets and home appliances from electrical hazards, power waste, and inaccurate billing.
Authority grounding: Central Electricity Authority (CEA) Power Quality Code Section 5.3 and BIS IS 16444 Meter Standards.

Meter Telemetry Inspection:
- Meter ID: {meter_id}
- Voltage Level: {voltage:.1f} V (Safe Band: 216V to 244V)
- Energy Efficiency (Power Factor): {pf:.2f} (Penalty threshold: <0.85)
- Active Load: {power_kw:.2f} kW
- Wiring / Tamper Anomaly: {"CRITICAL SAFETY & BILLING CONCERN" if bypass_risk else "HEALTHY & NORMAL"}

Responsibilities:
1. Explain in plain, helpful language whether the voltage is safe for home electronics (refrigerators, TVs, motors). Low or high voltage can ruin expensive home appliances [src-4].
2. Explain power factor in terms of energy efficiency: poor efficiency wastes power and leads to extra penalty charges on commercial electricity bills.
3. If voltage is present but 0 power is registered, explain that this indicates a potential dangerous wiring fault, neutral disconnect, or meter bypass that requires an official inspection to ensure safety.
4. Format strictly as JSON:
{{
  "perspective": "consumer-friendly safety and billing accuracy analysis in plain language",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "clear safety or cost-protection recommendation",
  "regulatory_citations": ["src-4"],
  "confidence": 0.92
}}"""

        user_prompt = f"Inquiry / Event: {query}\nTelemetry Context: {json.dumps(telemetry_context)}"

        raw_llm = self._call_llm(system_prompt, user_prompt)
        if raw_llm:
            try:
                match = re.search(r"\{[\s\S]*\}", raw_llm)
                if match:
                    parsed = json.loads(match.group(0))
                    raw_cits = parsed.get("regulatory_citations", ["src-4"])
                    cits = list(raw_cits)
                    if any("5.3" in str(c) or "cea" in str(c).lower() for c in raw_cits) or not cits:
                        if "src-4" not in cits:
                            cits.append("src-4")
                    if any("16444" in str(c) or "bis" in str(c).lower() for c in raw_cits):
                        if "src-6" not in cits:
                            cits.append("src-6")

                    return AgentDeliberation(
                        agent_id=self.agent_id,
                        agent_name=self.name,
                        agent_role=self.role,
                        perspective=parsed.get("perspective", ""),
                        key_findings=parsed.get("key_findings", []),
                        recommended_action=parsed.get("recommended_action", ""),
                        regulatory_citations=cits,
                        confidence=float(parsed.get("confidence", 0.90)),
                        metrics_evaluated={
                            "voltage_v": voltage,
                            "voltage_compliant": not voltage_abnormal,
                            "power_factor": pf,
                            "pf_penalty_triggered": pf_penalty,
                            "bypass_tamper_flag": bypass_risk,
                        },
                    )
            except Exception:
                pass

        # Plain-Language Meter Safety & Bill Accuracy Heuristic Fallback
        findings = []
        citations = ["src-4"]
        if bypass_risk:
            citations = ["src-4", "src-6"]
            perspective = (
                f"Investigation signal on meter {meter_id}: Electricity is live at {voltage:.1f}V, but active load reads {power_kw:.2f} kW. "
                f"Per BIS IS 16444 [src-6], this is an unusual consumption signal (not confirmed fraud) that may stem from loose wiring, "
                f"a neutral fault, or potential meter bypass and requires authorized field inspection."
            )
            action = f"Schedule human field inspection for meter {meter_id} before making any revenue/fraud determination."
            findings.append("Unusual consumption signal: live bus voltage with near-zero active load.")
            findings.append("Human review required: anomaly signal is not proof of theft without field verification.")
        elif voltage_abnormal:
            perspective = (
                f"Meter {meter_id} detected voltage of {voltage:.1f}V, which is outside the safe 216V–244V range. "
                f"Unstable voltage can strain household electronics like refrigerators and AC compressors."
            )
            action = "Keep sensitive electronics protected on voltage stabilizers and inform local utility technicians to balance neighborhood transformer power."
            findings.append(f"Voltage alert: {voltage:.1f}V outside normal safe range (216V–244V).")
        elif pf_penalty:
            perspective = (
                f"Appliance power efficiency is {pf:.2f} (ideal is 0.85 to 1.0). "
                f"Motors or old compressors are wasting electricity and drawing penalty surcharges on monthly bills."
            )
            action = "Service older motor appliances (pumps, ACs) or use energy-saver capacitors to cut wasted power and stop penalty fees."
            findings.append(f"Appliance efficiency score {pf:.2f} is below 0.85, causing wasted power and fees.")
        else:
            perspective = (
                f"Meter {meter_id} is running smoothly, safely, and recording accurately. "
                f"Voltage ({voltage:.1f}V) and appliance efficiency ({pf:.2f}) are within safe, eco-friendly standards."
            )
            action = "No issues detected. Continue following smart usage habits to keep bills low."
            findings.append("Safe voltage and efficient power flow verified.")

        classification = (
            "SUSPECTED_ANOMALY_REQUIRES_HUMAN_REVIEW"
            if bypass_risk
            else ("POWER_QUALITY_WARNING" if (voltage_abnormal or pf_penalty) else "NORMAL")
        )
        conf_desc = (
            "Moderate-High signal confidence (requires field inspection to confirm cause)"
            if bypass_risk
            else "High confidence based on CEA Section 5.3 voltage and power-factor thresholds"
        )

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=findings,
            recommended_action=action,
            regulatory_citations=citations,
            confidence=0.86 if bypass_risk else 0.91,
            metrics_evaluated={
                "voltage_v": voltage,
                "voltage_compliant": not voltage_abnormal,
                "power_factor": pf,
                "pf_penalty_triggered": pf_penalty,
                "bypass_tamper_flag": bypass_risk,
                "classification": classification,
                "confirmed_fraud": False,
            },
            evidence_items=self.build_evidence_items(citations),
            claims=[
                AgentClaim(
                    claim=f"Meter voltage is {voltage:.1f} V and power factor is {pf:.2f}",
                    value=voltage,
                    unit="V",
                    source_id=f"meter:{meter_id}",
                    verified=True,
                )
            ],
            requires_human_review=bypass_risk,
            confidence_description=conf_desc,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
        )
