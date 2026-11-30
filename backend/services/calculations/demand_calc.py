"""
BigBachat — Central Deterministic Demand & Aggregation Calculation Service
Phase 19: Deterministic Calculations & Numerical Trust

Provides deterministic calculations for:
- Energy to Power dimensional conversions (kWh <-> kW/MW)
- Grid demand aggregation (Peak, Average, Load Factor)
- Consumption deviations and forecast residual comparisons
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import math

from schemas.numerical_result import (
    NumericalValue,
    NumericalStatus,
    CalculationTrace,
    DeterministicDemandMetricsResult,
)


def aggregate_kwh_to_mw(
    kwh_total: float,
    interval_hours: float = 1.0,
    source_id: str = "src-ceew-smart-meter",
    status: NumericalStatus = NumericalStatus.DERIVED,
) -> NumericalValue:
    """
    Converts aggregated energy (kWh) over an interval into average power demand in Megawatts (MW).
    Formula: MW = (kWh / interval_hours) / 1000.0
    """
    if interval_hours <= 0:
        raise ValueError("interval_hours must be strictly positive.")
    if kwh_total < 0:
        raise ValueError("Energy consumption (kWh) cannot be negative.")

    avg_kw = kwh_total / interval_hours
    avg_mw = avg_kw / 1000.0

    return NumericalValue(
        value=round(avg_mw, 4),
        unit="MW",
        status=status,
        precision=4,
        source_id=source_id,
        timestamp=datetime.now(timezone.utc),
    )


def aggregate_mw_to_kwh(
    mw_demand: float,
    interval_hours: float = 1.0,
    source_id: str = "src-grid-telemetry",
    status: NumericalStatus = NumericalStatus.DERIVED,
) -> NumericalValue:
    """
    Converts power demand (MW) over an interval into total energy consumption (kWh).
    Formula: kWh = MW * 1000.0 * interval_hours
    """
    if interval_hours <= 0:
        raise ValueError("interval_hours must be strictly positive.")
    if mw_demand < 0:
        raise ValueError("Power demand (MW) cannot be negative.")

    total_kwh = mw_demand * 1000.0 * interval_hours

    return NumericalValue(
        value=round(total_kwh, 2),
        unit="kWh",
        status=status,
        precision=2,
        source_id=source_id,
        timestamp=datetime.now(timezone.utc),
    )


def calculate_demand_metrics(
    demand_series: List[float],
    expected_series: Optional[List[float]] = None,
    interval_hours: float = 1.0,
    source_id: str = "src-grid-telemetry",
    status: NumericalStatus = NumericalStatus.OBSERVED,
) -> DeterministicDemandMetricsResult:
    """
    Computes deterministic grid operational metrics:
    - Peak Demand (MW)
    - Average Demand (MW)
    - Load Factor = Average Demand / Peak Demand (0.0 to 1.0)
    - Deviation from Expected
    """
    if not demand_series:
        raise ValueError("demand_series cannot be empty.")

    peak_mw = max(demand_series)
    avg_mw = sum(demand_series) / len(demand_series)
    load_factor = (avg_mw / peak_mw) if peak_mw > 0 else 0.0

    current_val = demand_series[-1]
    expected_val = expected_series[-1] if expected_series and len(expected_series) >= len(demand_series) else avg_mw

    dev_mw = current_val - expected_val
    dev_pct = ((dev_mw / expected_val) * 100.0) if expected_val != 0 else 0.0

    trace = CalculationTrace(
        operation="grid_demand_metrics_aggregation",
        inputs={
            "series_length": len(demand_series),
            "interval_hours": interval_hours,
            "current_mw": round(current_val, 2),
            "expected_mw": round(expected_val, 2),
        },
        formula="load_factor = avg_mw / peak_mw; deviation_pct = ((current - expected) / expected) * 100",
        intermediate_steps=[
            {"step": "peak_search", "value": round(peak_mw, 2)},
            {"step": "mean_calculation", "value": round(avg_mw, 2)},
            {"step": "load_factor_ratio", "value": round(load_factor, 4)},
            {"step": "deviation_mw", "value": round(dev_mw, 2)},
            {"step": "deviation_percent", "value": round(dev_pct, 2)},
        ],
        timestamp=datetime.now(timezone.utc),
        assumptions=["Continuous steady-state power across measurement intervals."],
    )

    return DeterministicDemandMetricsResult(
        interval_hours=interval_hours,
        peak_demand_mw=NumericalValue(
            value=peak_mw, unit="MW", status=status, precision=2, source_id=source_id
        ),
        average_demand_mw=NumericalValue(
            value=avg_mw, unit="MW", status=status, precision=2, source_id=source_id
        ),
        load_factor=NumericalValue(
            value=load_factor, unit="ratio", status=NumericalStatus.DERIVED, precision=4, source_id=source_id
        ),
        current_demand_mw=NumericalValue(
            value=current_val, unit="MW", status=status, precision=2, source_id=source_id
        ),
        expected_demand_mw=NumericalValue(
            value=expected_val, unit="MW", status=NumericalStatus.FORECAST, precision=2, source_id=source_id
        ),
        deviation_mw=NumericalValue(
            value=dev_mw, unit="MW", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        deviation_percent=NumericalValue(
            value=dev_pct, unit="%", status=NumericalStatus.DERIVED, precision=2, source_id=source_id
        ),
        trace=trace,
    )


def calculate_forecast_comparison(
    actual_mw: float,
    forecast_mw: float,
    lower_bound_mw: Optional[float] = None,
    upper_bound_mw: Optional[float] = None,
    source_id: str = "src-xgboost-v1.2",
) -> Dict[str, Any]:
    """
    Computes deterministic forecast error metrics:
    - Absolute Error (MW)
    - Percentage Error (%)
    - Quantile Bound Breach Flag
    """
    residual = actual_mw - forecast_mw
    abs_error = abs(residual)
    pct_error = (residual / forecast_mw * 100.0) if forecast_mw != 0 else 0.0

    in_bounds = True
    breach_type = "NONE"
    if lower_bound_mw is not None and actual_mw < lower_bound_mw:
        in_bounds = False
        breach_type = "LOWER_BREACH"
    elif upper_bound_mw is not None and actual_mw > upper_bound_mw:
        in_bounds = False
        breach_type = "UPPER_BREACH"

    trace = CalculationTrace(
        operation="forecast_comparison_residual",
        inputs={
            "actual_mw": actual_mw,
            "forecast_mw": forecast_mw,
            "lower_bound_mw": lower_bound_mw,
            "upper_bound_mw": upper_bound_mw,
        },
        formula="residual = actual - forecast; pct_error = (residual / forecast) * 100",
        intermediate_steps=[
            {"step": "residual_mw", "value": round(residual, 2)},
            {"step": "abs_error_mw", "value": round(abs_error, 2)},
            {"step": "pct_error", "value": round(pct_error, 2)},
            {"step": "in_bounds", "value": in_bounds},
        ],
        model_version="xgboost-v1.2",
    )

    return {
        "actual_mw": NumericalValue(value=actual_mw, unit="MW", status=NumericalStatus.OBSERVED, precision=2, source_id=source_id),
        "forecast_mw": NumericalValue(value=forecast_mw, unit="MW", status=NumericalStatus.FORECAST, precision=2, source_id=source_id),
        "residual_mw": NumericalValue(value=residual, unit="MW", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "abs_error_mw": NumericalValue(value=abs_error, unit="MW", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "percent_error": NumericalValue(value=pct_error, unit="%", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "is_within_bounds": in_bounds,
        "breach_type": breach_type,
        "trace": trace,
    }
