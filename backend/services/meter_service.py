import math
from typing import Dict, Any

def diagnose_meter(
    active_power_kw: float,
    reactive_power_kvar: float,
    voltage_v: float,
    current_a: float,
    frequency_hz: float,
) -> Dict[str, Any]:
    apparent_power = math.sqrt(active_power_kw**2 + reactive_power_kvar**2)
    pf = active_power_kw / apparent_power if apparent_power > 0 else 1.0
    rounded_pf = min(1.0, max(0.1, round(pf, 2)))

    voltage_status = "Normal (230V ± 6%)"
    if voltage_v < 216.2:
        voltage_status = "Undervoltage (Sag < 216.2V)"
    elif voltage_v > 243.8:
        voltage_status = "Overvoltage (Swell > 243.8V)"

    theft_risk = "LOW"
    status = "HEALTHY"
    notes = []
    recs = []

    if rounded_pf < 0.85:
        status = "WARNING"
        notes.append(f"Low power factor ({rounded_pf}) incurs reactive penalty surcharges under CEA code.")
        recs.append("Install power factor correction (PFC) capacitor bank at the consumer bus.")

    if voltage_v < 210 or voltage_v > 245:
        status = "CRITICAL"
        notes.append(f"Voltage outside safe operational limits ({voltage_v:.1f}V).")
        recs.append("Inspect distribution transformer tap settings and phase line impedance.")

    if active_power_kw < 0.05 and voltage_v > 220 and current_a > 1.0:
        theft_risk = "HIGH"
        status = "CRITICAL"
        notes.append("Active power is near zero despite active bus voltage and current flow; suspected phase bypass or meter tampering.")
        recs.append("Dispatch field crew for immediate physical smart meter audit.")

    if not notes:
        notes.append("All electrical parameters operate within statutory tolerances.")
        recs.append("Continue continuous 15-minute interval telemetry monitoring.")

    return {
        "status": status,
        "powerFactor": rounded_pf,
        "voltageStatus": voltage_status,
        "diagnosticNotes": notes,
        "theftOrTamperRisk": theft_risk,
        "recommendations": recs,
    }
