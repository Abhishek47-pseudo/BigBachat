"""
BigBachat — Central Deterministic Calculations & Traceability API Router
Phase 19: Deterministic Calculations & Numerical Trust

Exposes central calculation services, calculation trace inspection,
and audit trail verification endpoints.
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Union

from schemas.numerical_result import (
    DeterministicBillResult,
    DeterministicCarbonResult,
    DeterministicSavingsResult,
    DeterministicDemandMetricsResult,
    TariffClarificationNeeded,
    CalculationTrace,
    AuditLogRecord,
)
from services.calculations import (
    calculate_tariff_bill,
    calculate_savings_simulation,
    calculate_carbon_metrics,
    calculate_demand_metrics,
    OFFICIAL_TARIFF_REGISTRY,
    get_tariff_clarification_response,
)
from services.calculation_traceability import (
    register_trace,
    get_trace,
    list_recent_traces,
)
from services.calculation_audit import (
    log_calculation_audit,
    query_calculation_audits,
)
from validation.numerical_consistency import (
    verify_ai_numerical_claims,
    validate_and_sanitize_unit_formatting,
)
from validation.tariff_validation import validate_billing_input

router = APIRouter(prefix="/api/calculations", tags=["Deterministic Calculations"])


# Request Models
class BillCalculationRequest(BaseModel):
    units_kwh: float = Field(..., description="Electricity consumption in kWh", ge=0.0)
    state: str = Field(default="Maharashtra", description="State name")
    discom: str = Field(default="MSEDCL", description="Distribution Company")
    category: str = Field(default="Domestic LT-I Residential", description="Consumer tariff category")
    meter_id: Optional[str] = Field(default=None, description="Smart Meter ID")
    enable_tod_surcharge: bool = Field(default=False, description="Enable Time-of-Day surcharge")
    peak_units_kwh: float = Field(default=0.0, description="Consumption during 18:00-22:00 peak hours")


class SavingsSimulationRequest(BaseModel):
    current_projected_kwh: float = Field(..., description="Current projected monthly consumption in kWh", ge=0.0)
    shifted_appliance_ids: List[str] = Field(default=[], description="List of appliance IDs shifted outside peak")
    thermostat_reduction_kwh: float = Field(default=0.0, description="KWh reduction from AC thermostat optimization", ge=0.0)
    budget_cap_inr: float = Field(default=2500.0, description="Monthly budget ceiling in INR", ge=0.0)


class CarbonCalculationRequest(BaseModel):
    units_kwh: float = Field(..., description="Electricity consumption in kWh", ge=0.0)
    avoided_kwh: float = Field(default=0.0, description="Avoided or shifted energy in kWh", ge=0.0)
    emission_factor: Optional[float] = Field(default=None, description="CEA Grid emission factor (kg CO2/kWh)")


class DemandMetricsRequest(BaseModel):
    demand_series: List[float] = Field(..., description="Series of demand observations in MW")
    expected_series: Optional[List[float]] = Field(default=None, description="Series of expected baseline values")
    interval_hours: float = Field(default=1.0, description="Measurement interval in hours", gt=0.0)


class NumericalClaimVerificationRequest(BaseModel):
    text: str = Field(..., description="AI generated text containing numerical claims")
    ground_truth_metrics: Dict[str, float] = Field(..., description="Deterministic backend metrics to ground against")
    tolerance: float = Field(default=0.05, description="Relative tolerance for match (default 5%)")


# Endpoints
@router.post("/bill", response_model=Union[DeterministicBillResult, TariffClarificationNeeded])
def calculate_bill_endpoint(payload: BillCalculationRequest):
    """
    Computes deterministic progressive slab bill for specified state/DISCOM
    and registers an inspectable calculation trace.
    """
    is_valid, errors = validate_billing_input(
        payload.units_kwh, payload.state, payload.discom, payload.category
    )
    if not is_valid:
        return get_tariff_clarification_response(missing_fields=errors)

    result = calculate_tariff_bill(
        units_kwh=payload.units_kwh,
        state=payload.state,
        discom=payload.discom,
        category=payload.category,
        meter_id=payload.meter_id,
        enable_tod_surcharge=payload.enable_tod_surcharge,
        peak_units_kwh=payload.peak_units_kwh,
    )

    register_trace(result.trace)
    log_calculation_audit(
        operation="progressive_slab_tariff_billing",
        caller="api/calculations/bill",
        inputs=payload.model_dump(),
        trace_id=result.trace.trace_id,
        summary={"total_bill_inr": result.total_bill_inr.value, "units_kwh": payload.units_kwh},
    )

    return result


@router.post("/simulate-savings", response_model=DeterministicSavingsResult)
def simulate_savings_endpoint(payload: SavingsSimulationRequest):
    """
    Simulates financial savings from appliance load shifting and thermostat optimization.
    """
    result = calculate_savings_simulation(
        current_projected_kwh=payload.current_projected_kwh,
        shifted_appliance_ids=payload.shifted_appliance_ids,
        thermostat_reduction_kwh=payload.thermostat_reduction_kwh,
        budget_cap_inr=payload.budget_cap_inr,
    )

    register_trace(result.trace)
    log_calculation_audit(
        operation="appliance_savings_simulation",
        caller="api/calculations/simulate-savings",
        inputs=payload.model_dump(),
        trace_id=result.trace.trace_id,
        summary={"total_savings_inr": result.total_savings_inr.value, "simulated_bill": result.simulated_bill.value},
    )

    return result


@router.post("/carbon", response_model=DeterministicCarbonResult)
def calculate_carbon_endpoint(payload: CarbonCalculationRequest):
    """
    Calculates carbon emissions and offset equivalents grounded in CEA CO2 Database v19.
    """
    kw = {}
    if payload.emission_factor:
        kw["emission_factor_kg_per_kwh"] = payload.emission_factor

    result = calculate_carbon_metrics(
        units_kwh=payload.units_kwh,
        avoided_kwh=payload.avoided_kwh,
        **kw,
    )

    register_trace(result.trace)
    log_calculation_audit(
        operation="cea_carbon_emissions",
        caller="api/calculations/carbon",
        inputs=payload.model_dump(),
        trace_id=result.trace.trace_id,
        summary={"total_emissions_kg": result.total_emissions_kg.value, "avoided_emissions_kg": result.avoided_emissions_kg.value},
    )

    return result


@router.post("/demand-metrics", response_model=DeterministicDemandMetricsResult)
def calculate_demand_metrics_endpoint(payload: DemandMetricsRequest):
    """
    Calculates deterministic peak, average, load factor, and deviations.
    """
    result = calculate_demand_metrics(
        demand_series=payload.demand_series,
        expected_series=payload.expected_series,
        interval_hours=payload.interval_hours,
    )

    register_trace(result.trace)
    return result


@router.get("/trace/{trace_id}", response_model=CalculationTrace)
def get_calculation_trace_endpoint(trace_id: str):
    """
    Retrieves full step-by-step mathematical trace and regulatory metadata
    for a specific numerical derivation.
    """
    trace = get_trace(trace_id)
    if not trace:
        raise HTTPException(status_code=404, detail=f"Calculation trace '{trace_id}' not found.")
    return trace


@router.get("/traces/recent", response_model=List[CalculationTrace])
def list_recent_traces_endpoint(limit: int = Query(20, ge=1, le=100)):
    """Lists recent calculation traces."""
    return list_recent_traces(limit=limit)


@router.get("/audit", response_model=List[AuditLogRecord])
def get_audit_log_endpoint(
    operation: Optional[str] = Query(None),
    caller: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=100),
):
    """Queries persistent calculation audit log."""
    return query_calculation_audits(operation=operation, caller=caller, limit=limit)


@router.get("/tariffs")
def get_tariff_registry_endpoint():
    """Lists all verified official State Electricity Regulatory Commission tariff schedules."""
    return {
        "status": "ACTIVE",
        "total_schedules": len(OFFICIAL_TARIFF_REGISTRY),
        "schedules": list(OFFICIAL_TARIFF_REGISTRY.values()),
    }


@router.post("/verify-claim")
def verify_claim_endpoint(payload: NumericalClaimVerificationRequest):
    """
    Audits AI generated text to ensure all cited numerical values
    match deterministic ground truth metrics within tolerance.
    """
    had_duplication, sanitized = validate_and_sanitize_unit_formatting(payload.text)
    audit = verify_ai_numerical_claims(
        ai_text=sanitized,
        ground_truth_metrics=payload.ground_truth_metrics,
        tolerance=payload.tolerance,
    )
    audit["had_duplicate_unit_formatting"] = had_duplication
    audit["sanitized_text"] = sanitized
    return audit
