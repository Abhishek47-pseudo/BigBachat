"""Typed AI Tool Interface Schemas (Phase 21 Step 21.1).

Defines structured input/output contracts for demand, forecast, billing,
anomaly, and meter services so LLM reasoning is strictly separated from
deterministic backend calculations and live telemetry retrieval.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


ToolStatus = Literal["VERIFIED", "ESTIMATED", "SIMULATED", "STALE", "UNAVAILABLE"]


class NumericFact(BaseModel):
    """Authoritative numeric fact returned by a backend tool."""

    key: str
    value: float
    unit: str
    source_id: str
    tolerance_pct: float = 1.0


class ToolExecutionResult(BaseModel):
    """Uniform envelope returned by every typed AI tool."""

    tool_name: str
    status: ToolStatus
    source_id: str
    data_freshness_timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    data: Dict[str, Any] = Field(default_factory=dict)
    numeric_facts: List[NumericFact] = Field(default_factory=list)
    error: Optional[str] = None


class DemandToolInput(BaseModel):
    meter_id: Optional[str] = None
    force_null: bool = False


class ForecastToolInput(BaseModel):
    horizon: str = "24h"
    region: Optional[str] = None


class BillingToolInput(BaseModel):
    units_kwh: float = Field(ge=0.0)
    sanctioned_load_kw: float = Field(default=2.0, gt=0.0)
    state: str = "Maharashtra"
    discom: str = "MSEDCL"
    consumer_category: str = "Domestic LT-I Residential"


class AnomalyToolInput(BaseModel):
    demand_mw: float
    expected_mw: float
    hour: int = Field(default=12, ge=0, le=23)
    day_of_week: int = Field(default=2, ge=0, le=6)
    rolling_std_24h: float = Field(default=150.0, gt=0.0)


class MeterToolInput(BaseModel):
    meter_id: Optional[str] = None
