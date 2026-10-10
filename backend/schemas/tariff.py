from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class TariffChunkMetadata(BaseModel):
    id: str
    state: str
    discom: str
    consumer_category: str  # "Residential", "Commercial", "High-Tension Commercial", "Industrial"
    tariff_order_id: str
    effective_from: str
    effective_to: Optional[str] = None
    is_active: bool = True
    tod_peak_surcharge_percent: Optional[float] = None
    tod_peak_start_hour: Optional[int] = None
    tod_peak_end_hour: Optional[int] = None
    source_url: Optional[str] = None
    page: Optional[int] = None


class BillCalculationRequest(BaseModel):
    units_kwh: float
    state: Optional[str] = "Maharashtra"
    discom: Optional[str] = "MSEDCL"
    category: Optional[str] = "Residential"
    sanctioned_load_kw: Optional[float] = 2.0


class BillBreakdown(BaseModel):
    fixed_charges: float
    energy_charges: float
    tod_surcharge: float = 0.0
    subsidies: float = 0.0
    taxes_and_duty: float = 0.0
    total_bill_inr: float
    currency: str = "INR"
    calculation_notes: List[str] = Field(default_factory=list)


class TariffAdviceResponse(BaseModel):
    query_analyzed: str
    applicable_order: Optional[str] = None
    state: Optional[str] = None
    discom: Optional[str] = None
    consumer_category: Optional[str] = None
    requires_more_context: bool = False
    missing_fields: List[str] = Field(default_factory=list)
    advice_text: str
    citations: List[str] = Field(default_factory=list)
    actionable_savings_inr: Optional[float] = None
