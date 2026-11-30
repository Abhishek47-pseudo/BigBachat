"""
BigBachat — Central Deterministic Anomaly Scoring & Deviation Service
Phase 19: Deterministic Calculations & Numerical Trust

Calculates deterministic anomaly statistics, Z-scores, deviation percentages,
and 3-sigma confidence bounds for smart meter and grid telemetry.
"""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Dict, Any, Optional

from schemas.numerical_result import (
    NumericalValue,
    NumericalStatus,
    CalculationTrace,
)


def calculate_anomaly_metrics(
    actual_demand: float,
    expected_demand: float,
    rolling_std: Optional[float] = None,
    source_id: str = "src-isolation-forest-v1.1",
) -> Dict[str, Any]:
    """
    Computes deterministic statistical deviation and Z-score metrics.
    """
    if expected_demand <= 0:
        raise ValueError("expected_demand must be positive.")

    deviation_val = actual_demand - expected_demand
    deviation_pct = (deviation_val / expected_demand) * 100.0

    std = rolling_std if (rolling_std is not None and rolling_std > 0) else (0.05 * expected_demand)
    z_score = deviation_val / std

    abs_z = abs(z_score)
    is_3sigma_breach = abs_z >= 3.0

    if abs_z >= 4.0 or abs(deviation_pct) >= 25.0:
        severity = "Critical"
    elif abs_z >= 3.0 or abs(deviation_pct) >= 15.0:
        severity = "High"
    elif abs_z >= 2.0 or abs(deviation_pct) >= 8.0:
        severity = "Medium"
    else:
        severity = "Low"

    is_anomaly = is_3sigma_breach or abs_z >= 2.5

    trace = CalculationTrace(
        operation="telemetry_anomaly_deviation_scoring",
        inputs={
            "actual_demand": actual_demand,
            "expected_demand": expected_demand,
            "rolling_std": std,
        },
        formula="deviation_pct = ((actual - expected) / expected) * 100; z_score = (actual - expected) / std",
        intermediate_steps=[
            {"step": "deviation_mw", "value": round(deviation_val, 2)},
            {"step": "deviation_percent", "value": round(deviation_pct, 2)},
            {"step": "z_score", "value": round(z_score, 2)},
            {"step": "is_3sigma_breach", "value": is_3sigma_breach},
            {"step": "severity_tier", "value": severity},
        ],
        timestamp=datetime.now(timezone.utc),
        model_version="isolation-forest-v1.1",
    )

    return {
        "actual_demand": NumericalValue(value=actual_demand, unit="MW", status=NumericalStatus.OBSERVED, precision=2, source_id=source_id),
        "expected_demand": NumericalValue(value=expected_demand, unit="MW", status=NumericalStatus.FORECAST, precision=2, source_id=source_id),
        "deviation_mw": NumericalValue(value=deviation_val, unit="MW", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "deviation_percent": NumericalValue(value=deviation_pct, unit="%", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "z_score": NumericalValue(value=z_score, unit="ratio", status=NumericalStatus.DERIVED, precision=2, source_id=source_id),
        "is_3sigma_breach": is_3sigma_breach,
        "is_anomaly": is_anomaly,
        "severity": severity,
        "trace": trace,
    }
