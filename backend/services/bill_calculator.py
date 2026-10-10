from typing import Dict, Any, List
from schemas.tariff import BillBreakdown, BillCalculationRequest


def calculate_residential_bill_deterministic(
    units_kwh: float,
    sanctioned_load_kw: float = 2.0,
    state: str = "Maharashtra",
    discom: str = "MSEDCL",
) -> BillBreakdown:
    """
    Deterministic bill calculator implementing official MSEDCL LT-I Residential tariff:
    - Fixed charges: ₹115.0 per month (single phase)
    - Slab 0-100 units: ₹3.36 / unit
    - Slab 101-300 units: ₹7.34 / unit
    - Slab 301-500 units: ₹10.37 / unit
    - Slab > 500 units: ₹11.86 / unit
    - Electricity duty: 16% on total charges
    """
    if units_kwh < 0:
        raise ValueError("Units consumed cannot be negative.")

    fixed_charges = 115.0
    energy_charges = 0.0
    notes = [f"Base fixed monthly charge: ₹{fixed_charges:.2f} (Single-phase LT-I)"]

    remaining = units_kwh
    slabs = [
        (100, 3.36, "0-100 kWh @ ₹3.36"),
        (200, 7.34, "101-300 kWh @ ₹7.34"),
        (200, 10.37, "301-500 kWh @ ₹10.37"),
        (float("inf"), 11.86, ">500 kWh @ ₹11.86"),
    ]

    for slab_units, rate, desc in slabs:
        if remaining <= 0:
            break
        consumed_in_slab = min(remaining, slab_units)
        cost = consumed_in_slab * rate
        energy_charges += cost
        notes.append(f"{desc}: {consumed_in_slab:.1f} units = ₹{cost:.2f}")
        remaining -= consumed_in_slab

    subtotal = fixed_charges + energy_charges
    duty = round(subtotal * 0.16, 2)
    total = round(subtotal + duty, 2)

    return BillBreakdown(
        fixed_charges=fixed_charges,
        energy_charges=round(energy_charges, 2),
        tod_surcharge=0.0,
        subsidies=0.0,
        taxes_and_duty=duty,
        total_bill_inr=total,
        currency="INR",
        calculation_notes=notes,
    )
