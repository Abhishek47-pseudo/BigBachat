"""
BigBachat — Central Deterministic Calculation Layer Package
Phase 19: Deterministic Calculations & Numerical Trust
"""

from services.calculations.demand_calc import (
    aggregate_kwh_to_mw,
    aggregate_mw_to_kwh,
    calculate_demand_metrics,
    calculate_forecast_comparison,
)
from services.calculations.emissions_calc import (
    calculate_carbon_metrics,
    DEFAULT_CEA_EMISSION_FACTOR,
)
from services.calculations.savings_calc import (
    calculate_savings_simulation,
    STANDARD_APPLIANCE_SPECS,
)
from services.calculations.anomaly_calc import (
    calculate_anomaly_metrics,
)
from services.calculations.tariff_engine import (
    calculate_tariff_bill,
    lookup_tariff_schedule,
    get_tariff_clarification_response,
    OFFICIAL_TARIFF_REGISTRY,
)

__all__ = [
    "aggregate_kwh_to_mw",
    "aggregate_mw_to_kwh",
    "calculate_demand_metrics",
    "calculate_forecast_comparison",
    "calculate_carbon_metrics",
    "DEFAULT_CEA_EMISSION_FACTOR",
    "calculate_savings_simulation",
    "STANDARD_APPLIANCE_SPECS",
    "calculate_anomaly_metrics",
    "calculate_tariff_bill",
    "lookup_tariff_schedule",
    "get_tariff_clarification_response",
    "OFFICIAL_TARIFF_REGISTRY",
]
