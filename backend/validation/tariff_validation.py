"""
BigBachat — Tariff & Billing Validation Suite
Phase 19: Deterministic Calculations & Numerical Trust

Validates tariff schedule monotonicity, non-negative progressive rates,
regulatory filing metadata, and billing input integrity.
"""

from __future__ import annotations
from typing import Dict, Any, List, Tuple
from datetime import datetime


def validate_tariff_schedule_structure(schedule: Dict[str, Any]) -> List[str]:
    """
    Validates regulatory tariff schedule integrity:
    - Monotonically increasing slab limits
    - Contiguous slab boundaries (no gaps, no overlaps)
    - Non-negative rates and fixed charges
    - Presence of regulatory order ID and effective dates
    """
    errors: List[str] = []

    required_fields = ["state", "discom", "tariff_order_id", "effective_from", "slabs"]
    for f in required_fields:
        if f not in schedule or not schedule[f]:
            errors.append(f"Missing required tariff schedule field: '{f}'")

    slabs = schedule.get("slabs", [])
    if not slabs:
        errors.append("Tariff schedule must have at least one consumption slab.")
        return errors

    prev_max = -1
    for i, slab in enumerate(slabs):
        min_u = slab.get("min_units")
        max_u = slab.get("max_units")
        rate = slab.get("rate")

        if min_u is None or rate is None:
            errors.append(f"Slab {i+1} is missing min_units or rate.")
            continue

        if rate < 0:
            errors.append(f"Slab {i+1} has negative rate ({rate}).")

        if i == 0 and min_u != 0:
            errors.append(f"First slab must start at 0 units, found {min_u}.")

        if i > 0 and prev_max is not None and prev_max != float("inf") and min_u != prev_max + 1:
            errors.append(f"Slab {i+1} min_units ({min_u}) does not follow previous max ({prev_max}).")

        if max_u is not None and max_u != float("inf") and max_u < min_u:
            errors.append(f"Slab {i+1} max_units ({max_u}) is less than min_units ({min_u}).")

        prev_max = max_u

    fixed_charges = schedule.get("fixed_charges_inr", 0.0)
    if fixed_charges < 0:
        errors.append(f"Fixed charges cannot be negative ({fixed_charges}).")

    duty_pct = schedule.get("electricity_duty_percent", 0.0)
    if duty_pct < 0 or duty_pct > 100.0:
        errors.append(f"Electricity duty percentage must be between 0 and 100 ({duty_pct}).")

    return errors


def validate_billing_input(
    units_kwh: float,
    state: str,
    discom: str,
    category: str,
) -> Tuple[bool, List[str]]:
    """
    Validates input parameters before initiating deterministic bill calculation.
    """
    errors: List[str] = []

    if units_kwh < 0:
        errors.append("Electricity consumption (kWh) cannot be negative.")
    if units_kwh > 500000:
        errors.append(f"Physically implausible household consumption ({units_kwh} kWh).")

    if not state or not state.strip():
        errors.append("State is required for tariff identification.")

    if not discom or not discom.strip():
        errors.append("DISCOM is required for tariff identification.")

    return len(errors) == 0, errors
