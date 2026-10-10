from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class DataSourceType(str, Enum):
    OBSERVED = "observed"
    FORECAST = "forecast"
    SIMULATED = "simulated"


class FreshnessStatus(str, Enum):
    FRESH = "fresh"
    STALE = "stale"
    UNAVAILABLE = "unavailable"


class DemandMeasurement(BaseModel):
    value_mw: float
    unit: str = "MW"
    timestamp: str
    region: str = "Western-Substation"
    data_type: DataSourceType = DataSourceType.OBSERVED
    source: str = "NLDC-SCADA"
    freshness: FreshnessStatus = FreshnessStatus.FRESH


class DemandDelta(BaseModel):
    actual_mw: float
    baseline_mw: float
    difference_mw: float
    change_percent: float
    unit: str = "MW"
    formula: str = "((actual_mw - baseline_mw) / baseline_mw) * 100"


class DemandTelemetryResponse(BaseModel):
    status: str = "AVAILABLE"  # "AVAILABLE" | "UNAVAILABLE"
    current_demand: Optional[DemandMeasurement] = None
    baseline_demand: Optional[DemandMeasurement] = None
    delta: Optional[DemandDelta] = None
    formatted_current: Optional[str] = None
    formatted_baseline: Optional[str] = None
    formatted_deviation: Optional[str] = None
    error_message: Optional[str] = None

    def to_legacy_dict(self) -> Dict[str, Any]:
        """Backwards-compatible dict representation for existing UI callers."""
        if self.status != "AVAILABLE" or not self.current_demand:
            return {
                "currentDemand": "UNAVAILABLE",
                "expectedDemand": "UNAVAILABLE",
                "deviation": "N/A",
                "status": "UNAVAILABLE",
            }
        return {
            "currentDemand": self.formatted_current or f"{self.current_demand.value_mw:,.0f} {self.current_demand.unit}",
            "expectedDemand": self.formatted_baseline or (f"{self.baseline_demand.value_mw:,.0f} {self.baseline_demand.unit}" if self.baseline_demand else "N/A"),
            "deviation": self.formatted_deviation or (f"{'+' if self.delta.change_percent >= 0 else ''}{self.delta.change_percent:.2f}%" if self.delta else "N/A"),
            "status": "AVAILABLE",
            "dataType": self.current_demand.data_type.value,
            "freshness": self.current_demand.freshness.value,
        }
