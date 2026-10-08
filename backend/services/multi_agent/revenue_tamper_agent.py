import json
import re
from typing import Dict, Any, List
from .base_agent import BaseEnergyAgent, AgentDeliberation


class RevenueTamperAgent(BaseEnergyAgent):
    """
    Revenue Protection & Tamper Investigator Agent:
    Specializes in smart meter telemetry forensics, phase imbalance detection,
    zero-consumption bypass fraud (BIS IS 16444), and voltage/power factor compliance (CEA Section 5.3).
    """

    def __init__(self):
        super().__init__(
            agent_id="agent_tamper",
            name="Revenue & Tamper Investigator",
            role="Revenue Protection & Meter Forensics Specialist",
            icon="shield-checkmark-outline",
            focus_areas=[
                "Voltage sag/swell compliance (CEA 230V ± 6%: 216.2V - 243.8V)",
                "Power factor penalty triggers (<0.85 lag surcharge)",
                "Zero-consumption bypass & neutral disturbance fraud",
                "BIS IS 16444 anti-tamper telemetry and optical seal logs",
                "Physical enforcement & Electricity Act Sec 135 scheduling",
            ],
            assigned_doc_ids=["src-4", "src-6"],
        )

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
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

        system_prompt = f"""You are the Revenue Protection & Tamper Investigator Agent in the BigBachat Multi-Agent Network.
You enforce Central Electricity Authority (CEA) Power Quality Code Section 5.3 and BIS IS 16444 Anti-Tamper Protocols.
Analyze this meter telemetry:
- Meter Identifier: {meter_id}
- Bus Voltage: {voltage:.1f} V (Nominal: 230V ± 6%: 216.2V - 243.8V)
- Power Factor: {pf:.2f} (Penalty threshold: <0.85 lag)
- Active Load: {power_kw:.2f} kW
- Bypass / Tamper Suspicion: {"CRITICAL TAMPER RISK" if bypass_risk else "NORMAL"}

Your responsibilities:
1. Identify if voltage sags/swells violate CEA single-phase thresholds (216.2V - 243.8V).
2. Flag reactive penalty surcharges if power factor drops below 0.85.
3. Diagnose potential illegal meter bypass if voltage is live (>215V) but current/load is persistent 0 kWh.
4. Recommend formal field audit under Section 135 of Electricity Act if tampering suspected.
5. Provide response strictly as valid JSON:
{{
  "perspective": "tamper & power quality analysis narrative",
  "key_findings": ["finding 1", "finding 2"],
  "recommended_action": "enforcement or audit directive",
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

        # Deterministic Heuristic Fallback
        findings = []
        citations = ["src-4"]
        if bypass_risk:
            perspective = (
                f"Severe anomaly detected on meter {meter_id}: Terminal bus voltage is energized at {voltage:.1f}V "
                f"while recorded active load is {power_kw:.2f} kW. Under CEA Section 5.3 and BIS IS 16444, persistent zero-load "
                f"with nominal line voltage is a high-probability indicator of shunt bypass or CT circuit disconnection."
            )
            action = f"Issue immediate dispatch order for Revenue Protection Squad. Perform optical seal audit on {meter_id}."
            findings.append("Active bus voltage detected with zero active energy consumption.")
            findings.append("Suspicion of physical meter shunt or neutral loop manipulation.")
        elif voltage_abnormal:
            perspective = (
                f"Meter {meter_id} recorded voltage of {voltage:.1f}V, violating CEA Section 5.3 statutory band "
                f"(216.2V to 243.8V). Feeder exhibits localized phase voltage unbalance."
            )
            action = "Dispatch distribution transformer technician to adjust off-circuit tap changer (OCTC)."
            findings.append(f"Voltage excursion: {voltage:.1f}V outside 216.2V - 243.8V statutory tolerance.")
        elif pf_penalty:
            perspective = (
                f"Operating power factor is {pf:.2f}, breaching CEA minimum standard of 0.85 lag. "
                f"Consumer is inducing excessive inductive reactive load (kVAR)."
            )
            action = "Levy reactive power surcharge on upcoming billing cycle; mandate capacitor bank installation."
            findings.append(f"Power factor {pf:.2f} breaches 0.85 threshold, incurring reactive surcharge.")
        else:
            perspective = (
                f"Power quality parameters for {meter_id} comply fully with CEA Section 5.3. "
                f"Voltage ({voltage:.1f}V) and Power Factor ({pf:.2f}) reside comfortably within statutory limits."
            )
            action = "No revenue or power quality infractions detected. Continue automated interval logging."
            findings.append("Voltage and power factor within CEA statutory limits.")

        return AgentDeliberation(
            agent_id=self.agent_id,
            agent_name=self.name,
            agent_role=self.role,
            perspective=perspective,
            key_findings=findings,
            recommended_action=action,
            regulatory_citations=citations,
            confidence=0.91,
            metrics_evaluated={
                "voltage_v": voltage,
                "voltage_compliant": not voltage_abnormal,
                "power_factor": pf,
                "pf_penalty_triggered": pf_penalty,
                "bypass_tamper_flag": bypass_risk,
            },
        )
