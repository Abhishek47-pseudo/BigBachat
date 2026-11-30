"""
BigBachat — Central Deterministic Savings Simulation Service
Phase 19: Deterministic Calculations & Numerical Trust

Calculates load-shifting and efficiency savings deterministically,
guaranteeing separation between actual observed usage, estimated run-rates,
and simulated optimization scenarios.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional, Callable

from schemas.numerical_result import (
    NumericalValue,
    NumericalStatus,
    CalculationTrace,
    DeterministicSavingsResult,
)


STANDARD_APPLIANCE_SPECS = [
    {
        "id": "washing_machine",
        "name": "Washing Machine",
        "monthly_saving_rs": 95.0,
        "kwh_per_cycle": 1.2,
        "monthly_cycles": 20,
    },
    {
        "id": "water_heater",
        "name": "Geyser / Water Heater",
        "monthly_saving_rs": 185.0,
        "kwh_per_cycle": 2.0,
        "monthly_cycles": 30,
    },
    {
        "id": "heavy_iron_dishwasher",
        "name": "Dishwasher & Ironing",
        "monthly_saving_rs": 100.0,
        "kwh_per_cycle": 1.5,
        "monthly_cycles": 25,
    },
    {
        "id": "ev_charger_home",
        "name": "Home EV Charger (Slow)",
        "monthly_saving_rs": 240.0,
        "kwh_per_cycle": 3.5,
        "monthly_cycles": 15,
    },
]


def calculate_savings_simulation(
    current_projected_kwh: float,
    shifted_appliance_ids: List[str],
    thermostat_reduction_kwh: float = 0.0,
    budget_cap_inr: float = 2500.0,
    bill_calculation_func: Optional[Callable[[float], float]] = None,
    source_id: str = "src-bachat-simulation-engine",
) -> DeterministicSavingsResult:
    """
    Computes deterministic load shifting and thermostat savings simulation.
    """
    if current_projected_kwh < 0 or thermostat_reduction_kwh < 0:
        raise ValueError("Consumption and thermostat reduction must be non-negative.")

    appliance_savings = 0.0
    matched_appliances = []
    for app in STANDARD_APPLIANCE_SPECS:
        if app["id"] in shifted_appliance_ids:
            appliance_savings += app["monthly_saving_rs"]
            matched_appliances.append(app["id"])

    adjusted_kwh = max(0.0, current_projected_kwh - thermostat_reduction_kwh)

    # If no custom bill func provided, use standard progressive slab tariff
    if bill_calculation_func is None:
        from services.calculations.tariff_engine import calculate_tariff_bill
        baseline_bill = calculate_tariff_bill(units_kwh=current_projected_kwh).total_bill_inr.value
        bill_at_adjusted_kwh = calculate_tariff_bill(units_kwh=adjusted_kwh).total_bill_inr.value
    else:
        baseline_bill = bill_calculation_func(current_projected_kwh)
        bill_at_adjusted_kwh = bill_calculation_func(adjusted_kwh)

    thermostat_savings = max(0.0, baseline_bill - bill_at_adjusted_kwh)
    simulated_bill = max(0.0, round(bill_at_adjusted_kwh - appliance_savings, 2))
    total_savings = round(baseline_bill - simulated_bill, 2)
    budget_headroom = round(budget_cap_inr - simulated_bill, 2)
    within_budget = simulated_bill <= budget_cap_inr

    trace = CalculationTrace(
        operation="appliance_and_thermostat_savings_simulation",
        inputs={
            "current_projected_kwh": current_projected_kwh,
            "shifted_appliance_ids": shifted_appliance_ids,
            "thermostat_reduction_kwh": thermostat_reduction_kwh,
            "budget_cap_inr": budget_cap_inr,
        },
        formula=(
            "adjusted_kwh = current_kwh - thermostat_kwh; "
            "simulated_bill = bill(adjusted_kwh) - appliance_savings; "
            "total_savings = baseline_bill - simulated_bill"
        ),
        intermediate_steps=[
            {"step": "matched_appliances", "value": matched_appliances},
            {"step": "appliance_savings_rs", "value": round(appliance_savings, 2)},
            {"step": "thermostat_savings_rs", "value": round(thermostat_savings, 2)},
            {"step": "baseline_bill_rs", "value": round(baseline_bill, 2)},
            {"step": "simulated_bill_rs", "value": round(simulated_bill, 2)},
            {"step": "budget_headroom_rs", "value": round(budget_headroom, 2)},
        ],
        timestamp=datetime.now(timezone.utc),
        assumptions=[
            "Appliance shifting assumes complete displacement from 18:00-22:00 peak hours to off-peak or solar hours.",
            "Thermostat reduction assumes 1-2 degrees C higher setpoint on air conditioning during hot spells.",
        ],
    )

    return DeterministicSavingsResult(
        original_projected_kwh=NumericalValue(
            value=current_projected_kwh, unit="kWh", status=NumericalStatus.ESTIMATED_RUN_RATE, precision=2, source_id=source_id
        ),
        adjusted_projected_kwh=NumericalValue(
            value=adjusted_kwh, unit="kWh", status=NumericalStatus.SIMULATED, precision=2, source_id=source_id
        ),
        original_projected_bill=NumericalValue(
            value=baseline_bill, unit="INR", status=NumericalStatus.ESTIMATED_RUN_RATE, precision=2, source_id=source_id
        ),
        simulated_bill=NumericalValue(
            value=simulated_bill, unit="INR", status=NumericalStatus.SIMULATED, precision=2, source_id=source_id
        ),
        total_savings_inr=NumericalValue(
            value=total_savings, unit="INR", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        appliance_shifting_savings_inr=NumericalValue(
            value=appliance_savings, unit="INR", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        thermostat_savings_inr=NumericalValue(
            value=thermostat_savings, unit="INR", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        within_budget=within_budget,
        budget_cap_inr=budget_cap_inr,
        budget_headroom_inr=budget_headroom,
        trace=trace,
    )
