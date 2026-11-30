"""
BigBachat — Central Deterministic Carbon Emissions & Offset Calculation Service
Phase 19: Deterministic Calculations & Numerical Trust

Calculates carbon emissions and eco-offsets using Central Electricity Authority (CEA)
India Grid Baseline Emission Factor v19 (0.82 kg CO2 / kWh).
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from schemas.numerical_result import (
    NumericalValue,
    NumericalStatus,
    CalculationTrace,
    DeterministicCarbonResult,
)

# Standard CEA CO2 Baseline Database v19
DEFAULT_CEA_EMISSION_FACTOR = 0.82  # kg CO2 / kWh
KG_CO2_PER_TREE_YEAR = 21.77        # ~21.77 kg CO2 / mature tree-year (Forest Survey of India / US EPA)
KM_EV_PER_KWH = 7.0                 # Standard 2W/4W Indian EV efficiency (km/kWh)
KG_CO2_PER_PHONE_CHARGE = 0.0082    # 8.2 grams CO2 per smartphone recharge cycle
HOURS_LED_PER_KWH = 100.0           # 10W LED bulb for 100 hours = 1 kWh


def calculate_carbon_metrics(
    units_kwh: float,
    avoided_kwh: float = 0.0,
    emission_factor_kg_per_kwh: float = DEFAULT_CEA_EMISSION_FACTOR,
    status: NumericalStatus = NumericalStatus.DERIVED,
    source_id: str = "src-cea-co2-v19",
) -> DeterministicCarbonResult:
    """
    Computes deterministic carbon emissions and tangible offset equivalents.
    """
    if units_kwh < 0 or avoided_kwh < 0:
        raise ValueError("Electricity consumption and avoided units cannot be negative.")
    if emission_factor_kg_per_kwh <= 0:
        raise ValueError("Grid emission factor must be positive.")

    total_emissions = units_kwh * emission_factor_kg_per_kwh
    avoided_emissions = avoided_kwh * emission_factor_kg_per_kwh

    trees_year = avoided_emissions / KG_CO2_PER_TREE_YEAR
    ev_km = avoided_kwh * KM_EV_PER_KWH
    phone_charges = avoided_emissions / KG_CO2_PER_PHONE_CHARGE
    led_hours = avoided_kwh * HOURS_LED_PER_KWH

    trace = CalculationTrace(
        operation="cea_grid_carbon_emissions_and_offsets",
        inputs={
            "units_kwh": units_kwh,
            "avoided_kwh": avoided_kwh,
            "emission_factor_kg_per_kwh": emission_factor_kg_per_kwh,
        },
        formula=(
            "total_emissions_kg = units_kwh * emission_factor; "
            "avoided_kg = avoided_kwh * emission_factor; "
            "trees_year = avoided_kg / 21.77"
        ),
        intermediate_steps=[
            {"step": "total_emissions_kg", "value": round(total_emissions, 2)},
            {"step": "avoided_emissions_kg", "value": round(avoided_emissions, 2)},
            {"step": "tree_equivalents_year", "value": round(trees_year, 2)},
            {"step": "ev_km_equivalent", "value": round(ev_km, 1)},
            {"step": "phone_charges_equivalent", "value": int(phone_charges)},
            {"step": "led_hours_equivalent", "value": round(led_hours, 1)},
        ],
        timestamp=datetime.now(timezone.utc),
        assumptions=[
            "National grid average weighted emission factor from CEA CO2 Baseline Database Version 19.",
            "Tree absorption rate benchmarked against Forest Survey of India mature broadleaf averages.",
        ],
    )

    return DeterministicCarbonResult(
        units_kwh=NumericalValue(
            value=units_kwh, unit="kWh", status=status, precision=2, source_id=source_id
        ),
        emission_factor_kg_per_kwh=emission_factor_kg_per_kwh,
        total_emissions_kg=NumericalValue(
            value=total_emissions, unit="kg_CO2", status=status, precision=2, source_id=source_id
        ),
        avoided_emissions_kg=NumericalValue(
            value=avoided_emissions, unit="kg_CO2", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        tree_equivalents_year=NumericalValue(
            value=trees_year, unit="count", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        ev_km_equivalent=NumericalValue(
            value=ev_km, unit="km", status=NumericalStatus.DERIVED, precision=1, source_id=source_id
        ),
        smartphone_charges_equivalent=NumericalValue(
            value=phone_charges, unit="count", status=NumericalStatus.DERIVED, precision=0, source_id=source_id
        ),
        led_hours_equivalent=NumericalValue(
            value=led_hours, unit="hours", status=NumericalStatus.DERIVED, precision=1, source_id=source_id
        ),
        source_citation="Central Electricity Authority (CEA) CO2 Baseline Database v19 (0.82 kg CO2/kWh)",
        trace=trace,
    )
