"""Pydantic schemas for Phase 26: Personalised Energy Intelligence & Optimisation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


# ==============================================================================
# Step 26.1 — Personalised Consumption Profiles & Privacy
# ==============================================================================

class HouseholdTargets(BaseModel):
    monthly_kwh_target: float = Field(default=300.0, ge=10.0, le=50000.0)
    monthly_budget_inr: float = Field(default=2500.0, ge=100.0, le=500000.0)
    peak_hour_share_max_pct: float = Field(default=25.0, ge=0.0, le=100.0)


class HouseholdPreferences(BaseModel):
    comfort_priority: Literal["cost_first", "balanced", "comfort_first"] = "balanced"
    quiet_hours_start: int = Field(default=22, ge=0, le=23)
    quiet_hours_end: int = Field(default=7, ge=0, le=23)
    cost_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    carbon_weight: float = Field(default=0.3, ge=0.0, le=1.0)
    tariff_key: str = Field(default="MAHARASHTRA_MSEDCL_DOMESTIC")
    tod_opted_in: bool = Field(default=True)
    automation_authorized: bool = Field(
        default=False,
        description="Explicit user authorization required before any appliance automation.",
    )


class PrivacySettings(BaseModel):
    consent_granted: bool = Field(default=True)
    anonymise_in_benchmarks: bool = Field(default=True)
    retention_days: int = Field(default=90, ge=7, le=3650)
    allow_appliance_disaggregation: bool = Field(default=True)


class HouseholdBaseline(BaseModel):
    hourly_avg_kwh: List[float] = Field(..., min_length=24, max_length=24)
    weekday_avg_daily_kwh: float
    weekend_avg_daily_kwh: float
    monthly_baseline_kwh: float
    peak_hours: List[int] = Field(default_factory=list)
    off_peak_hours: List[int] = Field(default_factory=list)
    sample_days: int = Field(default=0, ge=0)
    data_sufficiency: Literal["insufficient", "partial", "sufficient"] = "sufficient"


class HouseholdProfile(BaseModel):
    household_id: str
    archetype: str = Field(default="standard_residential")
    occupants: int = Field(default=3, ge=1, le=20)
    has_ac: bool = True
    has_geyser: bool = True
    has_ev: bool = False
    has_solar: bool = False
    targets: HouseholdTargets = Field(default_factory=HouseholdTargets)
    preferences: HouseholdPreferences = Field(default_factory=HouseholdPreferences)
    privacy: PrivacySettings = Field(default_factory=PrivacySettings)
    baseline: Optional[HouseholdBaseline] = None
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ProfileUpsertRequest(BaseModel):
    household_id: str = Field(..., min_length=2, max_length=64)
    archetype: Optional[str] = None
    occupants: Optional[int] = Field(default=None, ge=1, le=20)
    has_ac: Optional[bool] = None
    has_geyser: Optional[bool] = None
    has_ev: Optional[bool] = None
    has_solar: Optional[bool] = None
    targets: Optional[HouseholdTargets] = None
    preferences: Optional[HouseholdPreferences] = None
    privacy: Optional[PrivacySettings] = None
    hourly_readings_kwh: Optional[List[float]] = Field(
        default=None,
        description="Optional flattened historical hourly kWh readings (multiples of 24).",
    )


class ProfileComparisonResult(BaseModel):
    household_id: str
    current_daily_kwh: float
    baseline_daily_kwh: float
    delta_kwh: float
    delta_pct: float
    projected_monthly_kwh: float
    target_monthly_kwh: float
    within_energy_target: bool
    projected_monthly_bill_inr: float
    target_budget_inr: float
    within_budget_target: bool
    hourly_deltas_kwh: List[float]
    status: Literal["below_baseline", "on_track", "above_baseline"]
    observation_type: Literal["observed_vs_baseline"] = "observed_vs_baseline"


# ==============================================================================
# Step 26.2 — Appliance-Level Energy Intelligence (NILM)
# ==============================================================================

class ApplianceEstimate(BaseModel):
    appliance_id: str
    name: str
    estimated_daily_kwh: float
    estimated_monthly_kwh: float
    share_of_total_pct: float
    confidence_low_kwh: float
    confidence_high_kwh: float
    uncertainty_pct: float
    active_hours: List[int]
    unusually_high: bool = False
    anomaly_reason: Optional[str] = None
    measurement_type: Literal["inferred"] = "inferred"
    is_direct_telemetry: bool = False


class NILMDisaggregationResult(BaseModel):
    household_id: str
    method: str
    data_days_analyzed: int
    data_sufficiency: Literal["insufficient", "partial", "sufficient"]
    total_daily_kwh: float
    estimated_sum_kwh: float
    unexplained_baseload_kwh: float
    appliances: List[ApplianceEstimate]
    disclaimer: str
    generated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class NILMMethodBenchmark(BaseModel):
    method_name: str
    mae_kwh: float
    f1_event_score: float
    explainability: str
    compute_cost: str
    recommended_for_production: bool


# ==============================================================================
# Step 26.3 — Intelligent Energy Recommendations & Realised Savings
# ==============================================================================

class EnergyRecommendation(BaseModel):
    recommendation_id: str
    title: str
    category: Literal["load_shifting", "thermostat", "standby_reduction", "solar_battery", "tariff_plan"]
    appliance_id: Optional[str] = None
    recommended_action: str
    estimated_monthly_savings_inr: float
    estimated_monthly_savings_kwh: float
    practicality_score: float = Field(..., ge=0.0, le=1.0)
    priority_score: float = Field(..., ge=0.0, le=100.0)
    assumptions: List[str]
    tariff_order_ref: str
    status: Literal["simulated", "recommended"] = "recommended"


class RecommendationSimulationRequest(BaseModel):
    household_id: str
    recommendation_ids: List[str] = Field(default_factory=list)
    custom_thermostat_reduction_kwh: float = Field(default=0.0, ge=0.0)


class RecommendationSimulationResult(BaseModel):
    household_id: str
    baseline_monthly_kwh: float
    simulated_monthly_kwh: float
    baseline_monthly_bill_inr: float
    simulated_monthly_bill_inr: float
    estimated_savings_inr: float
    estimated_savings_kwh: float
    within_budget_after: bool
    selected_recommendations: List[str]
    assumptions: List[str]
    measurement_type: Literal["simulated"] = "simulated"


class RealisedSavingsRecord(BaseModel):
    household_id: str
    period_label: str
    estimated_savings_inr: float
    realised_savings_inr: float
    estimated_savings_kwh: float
    realised_savings_kwh: float
    realisation_ratio: float
    variance_inr: float
    recorded_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RealisedSavingsInput(BaseModel):
    household_id: str
    period_label: str
    estimated_savings_inr: float = Field(..., ge=0.0)
    realised_savings_inr: float = Field(..., ge=0.0)
    estimated_savings_kwh: float = Field(..., ge=0.0)
    realised_savings_kwh: float = Field(..., ge=0.0)


# ==============================================================================
# Step 26.4 — Advanced Constrained Optimisation & Solar/Battery
# ==============================================================================

class ApplianceScheduleConstraint(BaseModel):
    appliance_id: str
    name: str
    power_kw: float = Field(..., gt=0.0, le=25.0)
    duration_hours: int = Field(..., ge=1, le=24)
    earliest_hour: int = Field(default=0, ge=0, le=23)
    latest_hour: int = Field(default=23, ge=0, le=23)
    interruptible: bool = Field(default=False)
    respect_quiet_hours: bool = Field(default=True)
    preferred_hour: Optional[int] = Field(default=None, ge=0, le=23)


class SolarBatteryConfig(BaseModel):
    solar_capacity_kw: float = Field(default=0.0, ge=0.0, le=50.0)
    battery_capacity_kwh: float = Field(default=0.0, ge=0.0, le=100.0)
    battery_max_charge_kw: float = Field(default=2.0, ge=0.0, le=20.0)
    battery_roundtrip_efficiency: float = Field(default=0.90, ge=0.5, le=1.0)
    initial_soc_pct: float = Field(default=30.0, ge=0.0, le=100.0)
    min_soc_pct: float = Field(default=15.0, ge=0.0, le=50.0)


class OptimisationRequest(BaseModel):
    household_id: str
    appliances: List[ApplianceScheduleConstraint] = Field(default_factory=list)
    solar_battery: SolarBatteryConfig = Field(default_factory=SolarBatteryConfig)
    max_household_peak_kw: float = Field(default=5.0, gt=0.5, le=50.0)
    authorize_automation: bool = Field(
        default=False,
        description="Must remain False unless user explicitly authorises automated dispatch.",
    )


class OptimisedScheduleItem(BaseModel):
    appliance_id: str
    name: str
    scheduled_hours: List[int]
    energy_kwh: float
    estimated_cost_inr: float
    shifted_from_peak: bool


class OptimisationResult(BaseModel):
    household_id: str
    solver_used: str
    solver_status: Literal["optimal", "heuristic_fallback", "infeasible"]
    automation_executed: bool = False
    safety_notice: str
    baseline_daily_cost_inr: float
    optimised_daily_cost_inr: float
    daily_savings_inr: float
    monthly_projected_savings_inr: float
    peak_demand_before_kw: float
    peak_demand_after_kw: float
    solar_self_consumption_kwh: float
    grid_import_kwh: float
    hourly_grid_import_kw: List[float]
    hourly_solar_kw: List[float]
    hourly_battery_soc_pct: List[float]
    schedule: List[OptimisedScheduleItem]
    constraints_respected: List[str]
