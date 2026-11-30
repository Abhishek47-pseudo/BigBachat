"""
BigBachat — Central Numerical Result Schema & Calculation Traceability Models
Phase 19: Deterministic Calculations & Numerical Trust

Defines canonical types for every numerical output, calculation trace,
billing breakdown, carbon calculation, and audit trail record.
"""

from __future__ import annotations
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, Any, List, Optional, Union
import uuid
import re
from pydantic import BaseModel, Field, field_validator, model_validator


class NumericalStatus(str, Enum):
    OBSERVED = "OBSERVED"
    FORECAST = "FORECAST"
    ESTIMATED_RUN_RATE = "ESTIMATED_RUN_RATE"
    SIMULATED = "SIMULATED"
    DERIVED = "DERIVED"


class MeasurementUnit(str, Enum):
    KWH = "kWh"
    KW = "kW"
    MW = "MW"
    INR = "INR"
    KG_CO2 = "kg_CO2"
    PERCENT = "%"
    HOURS = "hours"
    RATIO = "ratio"
    KM = "km"
    COUNT = "count"


class NumericalValue(BaseModel):
    """
    Standard canonical representation of an important numerical metric.
    Prevents floating point ambiguity, guarantees unit provenance, and
    eliminates duplicated symbol formatting.
    """
    value: float = Field(..., description="Numerical value rounded to specified precision")
    unit: str = Field(..., description="Standardized measurement unit (e.g. kWh, MW, INR, kg_CO2)")
    status: NumericalStatus = Field(
        default=NumericalStatus.DERIVED,
        description="Data provenance tier: OBSERVED, FORECAST, ESTIMATED_RUN_RATE, SIMULATED, or DERIVED"
    )
    precision: int = Field(default=2, ge=0, le=6, description="Decimal places retained")
    source_id: str = Field(..., description="Regulatory, telemetry, or model source identifier")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Calculation or observation timestamp (UTC)"
    )
    formatted: str = Field(default="", description="Pre-rendered, duplicate-free presentation string")

    @model_validator(mode="after")
    def assemble_formatted_string(self) -> NumericalValue:
        rounded_val = round(self.value, self.precision)
        object.__setattr__(self, "value", rounded_val)

        if not self.formatted:
            # Deterministic, clean string representation
            if self.unit == "INR":
                fmt = f"₹{rounded_val:,.{self.precision}f}"
            elif self.unit == "%":
                fmt = f"{rounded_val:+.{self.precision}f}%" if rounded_val != 0 else f"{rounded_val:.{self.precision}f}%"
            elif self.unit == "ratio":
                fmt = f"{rounded_val:.{self.precision}f}"
            else:
                fmt = f"{rounded_val:,.{self.precision}f} {self.unit}"
            object.__setattr__(self, "formatted", fmt)
        else:
            # Clean any duplicated symbols like "₹₹" or "MW MW"
            cleaned = re.sub(r"₹\s*₹", "₹", self.formatted)
            cleaned = re.sub(r"(\b[A-Za-z_]+\b)(?:\s+\1)+", r"\1", cleaned)
            object.__setattr__(self, "formatted", cleaned)
        return self


class CalculationTrace(BaseModel):
    """
    Audit record enabling complete step-by-step inspection of how any number was derived.
    """
    trace_id: str = Field(default_factory=lambda: f"TRC-{uuid.uuid4().hex[:12].upper()}")
    operation: str = Field(..., description="Operation name (e.g. progressive_slab_billing, tod_surcharge)")
    inputs: Dict[str, Any] = Field(default_factory=dict, description="Inputs supplied to calculation")
    formula: str = Field(..., description="Mathematical formula applied")
    intermediate_steps: List[Dict[str, Any]] = Field(default_factory=list, description="Step-by-step intermediate figures")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    tariff_source: Optional[str] = Field(default=None, description="Regulatory filing order ID if applicable")
    tariff_effective_date: Optional[str] = Field(default=None, description="Effective tariff date")
    model_version: Optional[str] = Field(default=None, description="ML Model version if ML calculation")
    dataset_version: Optional[str] = Field(default=None, description="Dataset registry version if applicable")
    assumptions: List[str] = Field(default_factory=list, description="Explicit modeling or engineering assumptions")


class SlabBreakdownItem(BaseModel):
    """
    Individual slab level breakdown in progressive telescopic tariffs.
    """
    slab_number: int
    label: str
    range_str: str
    min_units: float
    max_units: Optional[float] = None
    rate_per_kwh: float
    units_consumed: float
    cost_inr: float
    is_filled: bool
    percent_filled: float


class DeterministicBillResult(BaseModel):
    """
    Deterministic bill breakdown representing a single source of truth for bill calculation.
    """
    meter_id: Optional[str] = None
    state: str
    discom: str
    consumer_category: str
    tariff_order_id: str
    billing_status: NumericalStatus
    effective_from: str
    effective_to: Optional[str] = None

    units_kwh: NumericalValue
    fixed_charges_inr: NumericalValue
    energy_charges_inr: NumericalValue
    fuel_adjustment_charges_inr: NumericalValue
    electricity_duty_inr: NumericalValue
    tod_surcharge_inr: NumericalValue
    subsidies_inr: NumericalValue
    total_bill_inr: NumericalValue

    currency: str = "INR"
    slabs_breakdown: List[SlabBreakdownItem]
    calculation_notes: List[str]
    trace: CalculationTrace


class DeterministicCarbonResult(BaseModel):
    """
    Deterministic carbon emissions and relatable offsets based on CEA Grid Baseline.
    """
    units_kwh: NumericalValue
    emission_factor_kg_per_kwh: float
    total_emissions_kg: NumericalValue
    avoided_emissions_kg: NumericalValue
    tree_equivalents_year: NumericalValue
    ev_km_equivalent: NumericalValue
    smartphone_charges_equivalent: NumericalValue
    led_hours_equivalent: NumericalValue
    source_citation: str
    trace: CalculationTrace


class DeterministicSavingsResult(BaseModel):
    """
    Deterministic appliance shifting and thermostat load optimization savings.
    """
    original_projected_kwh: NumericalValue
    adjusted_projected_kwh: NumericalValue
    original_projected_bill: NumericalValue
    simulated_bill: NumericalValue
    total_savings_inr: NumericalValue
    appliance_shifting_savings_inr: NumericalValue
    thermostat_savings_inr: NumericalValue
    within_budget: bool
    budget_cap_inr: float
    budget_headroom_inr: float
    trace: CalculationTrace


class DeterministicDemandMetricsResult(BaseModel):
    """
    Deterministic demand aggregation, peak vs average, load factor, and deviations.
    """
    interval_hours: float
    peak_demand_mw: NumericalValue
    average_demand_mw: NumericalValue
    load_factor: NumericalValue
    current_demand_mw: NumericalValue
    expected_demand_mw: NumericalValue
    deviation_mw: NumericalValue
    deviation_percent: NumericalValue
    trace: CalculationTrace


class TariffClarificationNeeded(BaseModel):
    """
    Structured response requesting user clarification when essential billing inputs are missing.
    """
    status: str = "NEEDS_CLARIFICATION"
    message: str
    missing_fields: List[str]
    available_states: List[str]
    available_discoms: Dict[str, List[str]]
    available_categories: List[str]


class AuditLogRecord(BaseModel):
    """
    Audit trail entry for tracking reproducible numerical executions.
    """
    audit_id: str = Field(default_factory=lambda: f"AUD-{uuid.uuid4().hex[:12].upper()}")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    operation: str
    caller: str
    input_checksum: str
    trace_id: str
    status: str = "VERIFIED"
    summary: Dict[str, Any]
