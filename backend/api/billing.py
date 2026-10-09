from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from sqlalchemy.orm import Session
from database import get_db
from services.billing_service import (
    estimate_monthly_bill,
    simulate_tariff_impact,
    SLAB_1_LIMIT,
    SLAB_2_LIMIT,
    SLAB_1_RATE,
    SLAB_2_RATE,
    SLAB_3_RATE,
    FIXED_CHARGES_PER_MONTH,
    FAC_PER_KWH,
    ELECTRICITY_DUTY_RATE,
    TOD_PEAK_SURCHARGE_RATE,
    APPLIANCE_SHIFTS,
)

router = APIRouter(prefix="/api/billing", tags=["Bachat Engine & Billing"])


class BillingSimulationRequest(BaseModel):
    currentProjectedKwh: float = Field(..., description="Projected monthly consumption in kWh")
    shiftedApplianceIds: List[str] = Field(default=[], description="List of appliance IDs shifted outside peak hours")
    thermostatReductionKwh: float = Field(default=0.0, description="KWh reduction from thermostat optimization")
    budgetCap: float = Field(default=2500.0, description="User monthly budget target in ₹")


@router.get("/estimate")
def get_billing_estimate(
    meter_id: str = Query("MTR-001", description="Smart Meter Hardware ID"),
    budget_cap: float = Query(2500.0, description="Configurable monthly budget ceiling in ₹"),
    db: Session = Depends(get_db),
):
    """
    Project month-end expenditure based on MTD run-rate, track SERC tariff slabs,
    calculate Time-of-Day (ToD) surcharges & appliance shifting savings,
    and alert when exceeding budget ceilings.
    """
    return estimate_monthly_bill(
        meter_id=meter_id,
        db=db,
        budget_cap=budget_cap,
    )


@router.post("/simulate")
def simulate_billing(payload: BillingSimulationRequest):
    """
    Simulate financial savings by shifting heavy appliances outside peak hours
    or optimizing AC thermostat settings.
    """
    return simulate_tariff_impact(
        current_projected_kwh=payload.currentProjectedKwh,
        shifted_appliance_ids=payload.shiftedApplianceIds,
        thermostat_reduction_kwh=payload.thermostatReductionKwh,
        budget_cap=payload.budgetCap,
    )


@router.get("/tariffs")
def get_tariff_schedule():
    """
    Retrieve active State Electricity Regulatory Commission (SERC) tariff slabs,
    statutory charges, and Time-of-Day windows.
    """
    return {
        "regulator": "State Electricity Regulatory Commission (SERC)",
        "consumerCategory": "Domestic LT Single Phase",
        "slabs": [
            {
                "slabNumber": 1,
                "label": "Lifeline Subsidized",
                "range": f"0 – {int(SLAB_1_LIMIT)} kWh",
                "ratePerKwh": SLAB_1_RATE,
            },
            {
                "slabNumber": 2,
                "label": "Standard Domestic",
                "range": f"{int(SLAB_1_LIMIT) + 1} – {int(SLAB_2_LIMIT)} kWh",
                "ratePerKwh": SLAB_2_RATE,
            },
            {
                "slabNumber": 3,
                "label": "Peak Tier",
                "range": f"{int(SLAB_2_LIMIT) + 1}+ kWh",
                "ratePerKwh": SLAB_3_RATE,
            },
        ],
        "fixedChargesMonthly": FIXED_CHARGES_PER_MONTH,
        "fuelAdjustmentChargePerKwh": FAC_PER_KWH,
        "electricityDutyPercent": int(ELECTRICITY_DUTY_RATE * 100),
        "todPeakWindow": "18:00 – 22:00",
        "todPeakSurchargePercent": int(TOD_PEAK_SURCHARGE_RATE * 100),
        "applianceShiftTemplates": APPLIANCE_SHIFTS,
    }
