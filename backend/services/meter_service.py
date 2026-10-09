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

    voltage_status = "Safe & Stable (230V)"
    if voltage_v < 216.2:
        voltage_status = "Low Voltage (Below 216V - Appliance Risk)"
    elif voltage_v > 243.8:
        voltage_status = "High Voltage (Above 244V - Surge Risk)"

    theft_risk = "LOW"
    status = "HEALTHY"
    notes = []
    recs = []

    if rounded_pf < 0.85:
        status = "WARNING"
        notes.append(f"Low appliance efficiency ({rounded_pf}): Inefficient equipment wastes energy and can trigger reactive penalty surcharges on electricity bills.")
        recs.append("Service older motor-driven appliances (like pumps or compressors) or install power-factor capacitors to stop bill leakage.")

    if voltage_v < 210 or voltage_v > 245:
        status = "CRITICAL"
        notes.append(f"Voltage is outside safe household limits ({voltage_v:.1f}V), risking damage to sensitive electronics like refrigerators and TVs.")
        recs.append("Use a voltage stabilizer or request a local line inspection to protect costly home appliances.")

    if active_power_kw < 0.05 and voltage_v > 220 and current_a > 1.0:
        theft_risk = "HIGH"
        status = "CRITICAL"
        notes.append("Power registers near zero despite live voltage, indicating a dangerous wiring fault or meter bypass that may cause hazardous short circuits or billing disputes.")
        recs.append("Schedule an urgent smart meter technician inspection to ensure safety and fair billing.")

    if not notes:
        notes.append("All electrical levels are safe, steady, and operating at peak energy efficiency.")
        recs.append("Your meter is measuring accurately, keeping billing transparent and appliances protected.")

    return {
        "status": status,
        "powerFactor": rounded_pf,
        "voltageStatus": voltage_status,
        "diagnosticNotes": notes,
        "theftOrTamperRisk": theft_risk,
        "recommendations": recs,
    }
