"""
Canonical Data Schemas for BigBachat Energy Intelligence Platform.
Defines formal schemas for electricity meter readings, hourly demand,
data provenance, and data quality scoring.
"""

from datetime import datetime
from enum import Enum
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field, model_validator


class MeasurementUnit(str, Enum):
    # Energy units
    KWH = "kWh"
    MWH = "MWh"
    WH = "Wh"
    # Power units
    KW = "kW"
    MW = "MW"
    W = "W"
    # Physical units
    VOLT = "V"
    AMPERE = "A"
    HERTZ = "Hz"
    CELSIUS = "degC"


class RecordOrigin(str, Enum):
    OBSERVED = "observed"
    SIMULATED = "simulated"
    INTERPOLATED = "interpolated"
    DERIVED = "derived"


class IngestionStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


class CanonicalMeterReading(BaseModel):
    """
    Meter-level energy consumption record.
    Represents energy (kWh) consumed over a specific time window.
    """
    meter_id: str = Field(..., description="Unique smart meter identifier (e.g. MH01, DL_M01)")
    timestamp: datetime = Field(..., description="Timestamp of the reading (ISO-8601)")
    energy_kwh: float = Field(..., ge=0.0, description="Energy consumed in kWh during the interval")
    interval_minutes: int = Field(default=60, gt=0, description="Measurement interval duration in minutes")
    avg_power_kw: Optional[float] = Field(default=None, ge=0.0, description="Average active power in kW (kWh / hours)")
    voltage_v: Optional[float] = Field(default=None, ge=0.0, le=500.0, description="Instantaneous or RMS voltage in Volts")
    origin: RecordOrigin = Field(default=RecordOrigin.OBSERVED, description="Origin of the reading")
    region: str = Field(default="Mathura", description="Geographic jurisdiction or DISCOM area")

    @model_validator(mode="after")
    def calculate_power_if_missing(self) -> "CanonicalMeterReading":
        if self.avg_power_kw is None and self.interval_minutes > 0:
            hours = self.interval_minutes / 60.0
            self.avg_power_kw = round(self.energy_kwh / hours, 4)
        return self


class CanonicalHourlyDemand(BaseModel):
    """
    Feeder / Substation / System-level aggregated hourly demand.
    Maintains clean separation between sample meter averages, feeder energy, and grid power.
    """
    timestamp: datetime = Field(..., description="Hourly start timestamp")
    region: str = Field(default="Mathura", description="Region or grid node")
    
    # Meter sample statistics
    sample_active_meters: int = Field(..., ge=1, description="Number of active reporting meters in sample")
    sample_mean_kwh: float = Field(..., ge=0.0, description="Sample mean energy consumed per meter in kWh")
    sample_total_kwh: float = Field(..., ge=0.0, description="Sample total energy consumed across meters in kWh")
    
    # System / Feeder-scale demand
    feeder_scaling_factor: float = Field(default=1.0, gt=0.0, description="Multiplier representing feeder customer base")
    demand_mw: float = Field(..., ge=0.0, description="Feeder / grid active power demand in MW")
    demand_kwh: float = Field(..., ge=0.0, description="Standardised consumption per consumer unit in kWh")
    
    # Quality & Provenance flags
    is_interpolated: bool = Field(default=False, description="True if value was filled/interpolated")
    origin: RecordOrigin = Field(default=RecordOrigin.OBSERVED, description="Record origin classification")
    
    # Optional weather & environmental covariates
    temperature_c: Optional[float] = Field(default=None, description="Ambient temperature in degrees Celsius")
    is_holiday: Optional[bool] = Field(default=False, description="Whether the day is an official holiday")
    is_peak_window: Optional[bool] = Field(default=False, description="Whether timestamp falls in ToD peak window")


class DataQualityMetrics(BaseModel):
    """Quantitative scoring across completeness, validity, freshness, and provenance."""
    completeness_score: float = Field(..., ge=0.0, le=100.0, description="Percentage of expected interval records present")
    validity_score: float = Field(..., ge=0.0, le=100.0, description="Percentage of records within physical bounds")
    freshness_score: float = Field(..., ge=0.0, le=100.0, description="Freshness compliance score based on SLA")
    provenance_score: float = Field(..., ge=0.0, le=100.0, description="Traceability score of data lineage")
    overall_quality_score: float = Field(..., ge=0.0, le=100.0, description="Weighted composite quality index")
    total_records: int
    missing_records: int
    interpolated_records: int
    anomalous_or_out_of_bounds: int
    is_inference_ready: bool = Field(..., description="Pass/fail gate for feeding data into ML models")


class DatasetProvenanceRecord(BaseModel):
    """Metadata tracking data lineage, transformations, versioning, and hashes."""
    dataset_version: str = Field(..., description="Unique dataset version identifier (e.g. v1.0.0)")
    source_name: str = Field(..., description="Originating source (e.g. CEEW Mathura Smart Meter, POSOCO)")
    source_file_or_uri: str = Field(..., description="Source path, URL, or ingestion topic")
    sha256_hash: str = Field(..., description="Cryptographic SHA-256 hash of raw data snapshot")
    ingested_at: datetime = Field(..., description="UTC timestamp of ingestion")
    created_by: str = Field(default="BigBachat Ingestion Engine", description="Creator service or pipeline")
    transformations_applied: List[str] = Field(default_factory=list, description="Ordered list of transformation steps")
    total_rows: int
    date_range_start: str
    date_range_end: str
    scaling_formula: str = Field(
        default="demand_mw = (mean_kwh * scaling_factor) / 1000.0",
        description="Formal mathematical formula converting sample energy to feeder power"
    )
