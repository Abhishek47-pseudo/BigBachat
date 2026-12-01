"""Pydantic schemas for Phase 24 — External Integrations & Telemetry Gateway."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class IntegrationState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"


class IntegrationPermission(str, Enum):
    READ_ONLY = "read_only"
    INGEST = "ingest"
    ADMIN = "admin"


class IntegrationDescriptor(BaseModel):
    integration_id: str
    name: str
    category: Literal["tariff", "weather", "telemetry", "smart_meter"]
    source: str
    documentation: str
    refresh_interval_minutes: int = Field(..., ge=1)
    freshness_policy_minutes: int = Field(..., ge=1)
    permissions: List[IntegrationPermission] = Field(default_factory=lambda: [IntegrationPermission.READ_ONLY])
    timeout_seconds: float = Field(default=8.0, gt=0)
    max_retries: int = Field(default=2, ge=0)


class IntegrationHealthSnapshot(BaseModel):
    integration_id: str
    name: str
    category: str
    source: str
    state: IntegrationState
    freshness_status: str
    refresh_interval_minutes: int
    freshness_policy_minutes: int
    permissions: List[str]
    last_attempt_at: Optional[str] = None
    last_success_at: Optional[str] = None
    last_error: Optional[str] = None
    latency_ms: Optional[float] = None
    success_count: int = 0
    failure_count: int = 0


# ---------------------------------------------------------------------------
# Tariff Integration Schemas (Step 24.1)
# ---------------------------------------------------------------------------

class TariffSlabSchema(BaseModel):
    min_units: float = Field(..., ge=0)
    max_units: float = Field(..., gt=0)
    rate_per_kwh: float = Field(..., gt=0)


class TariffIngestionPayload(BaseModel):
    authority: str = Field(..., description="e.g., MERC, KERC, UPERC")
    state: str
    discom: str
    category: str
    order_id: str
    effective_from: str = Field(..., description="ISO date YYYY-MM-DD")
    effective_to: Optional[str] = Field(default=None, description="ISO date YYYY-MM-DD")
    slabs: List[TariffSlabSchema] = Field(default_factory=list)
    fixed_charge_single_phase: float = Field(default=0.0, ge=0)
    tod_peak_start_hour: Optional[int] = Field(default=None, ge=0, le=23)
    tod_peak_end_hour: Optional[int] = Field(default=None, ge=0, le=23)
    tod_peak_surcharge_percent: float = Field(default=0.0, ge=0)
    source_url: str
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    raw_excerpt: Optional[str] = None


class TariffScheduleRecord(BaseModel):
    revision_id: str
    authority: str
    state: str
    discom: str
    category: str
    order_id: str
    effective_from: str
    effective_to: Optional[str] = None
    status: Literal["active", "pending_review", "superseded", "rejected"]
    slabs: List[TariffSlabSchema]
    fixed_charge_single_phase: float = 0.0
    tod_peak_start_hour: Optional[int] = None
    tod_peak_end_hour: Optional[int] = None
    tod_peak_surcharge_percent: float = 0.0
    source_url: str
    checksum: str
    fetched_at: str
    confidence: float = 1.0
    validation_errors: List[str] = Field(default_factory=list)
    review_note: Optional[str] = None


# ---------------------------------------------------------------------------
# Weather Integration Schemas (Step 24.2)
# ---------------------------------------------------------------------------

class WeatherObservation(BaseModel):
    timestamp: str
    temperature_c: Optional[float] = None
    apparent_temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    cloud_cover_pct: Optional[float] = None
    wind_speed_kmh: Optional[float] = None
    weather_code: Optional[int] = None
    source: str
    data_type: Literal["observed", "forecast", "unavailable"] = "observed"


class WeatherAlignedPoint(BaseModel):
    demand_timestamp: str
    demand_mw: float
    weather_timestamp: Optional[str] = None
    temperature_c: Optional[float] = None
    humidity_pct: Optional[float] = None
    alignment_status: Literal["exact", "nearest_hour", "unavailable"]


# ---------------------------------------------------------------------------
# Telemetry Gateway & Smart-Meter Schemas (Steps 24.3 & 24.4)
# ---------------------------------------------------------------------------

class CanonicalMeterReading(BaseModel):
    device_id: str
    provider: str
    environment: Literal["simulated", "live"] = "simulated"
    timestamp: str
    energy_kwh: float = Field(..., ge=0.0)
    power_kw: float = Field(..., ge=0.0)
    voltage_v: Optional[float] = Field(default=None, ge=0.0, le=500.0)
    current_a: Optional[float] = Field(default=None, ge=0.0, le=1000.0)
    power_factor: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    frequency_hz: Optional[float] = Field(default=None, ge=40.0, le=65.0)
    interval_minutes: int = Field(default=15, ge=1, le=1440)
    quality_flag: Literal["valid", "suspect", "invalid"] = "valid"


class DeviceRegistrationRequest(BaseModel):
    device_id: str
    provider: str
    protocol: Literal["simulated", "rest_webhook", "dlms_cosem", "mqtt_json", "modbus_tcp"] = "simulated"
    environment: Literal["simulated", "live"] = "simulated"
    region: str = "Mathura"
    scopes: List[str] = Field(default_factory=lambda: ["telemetry:ingest", "telemetry:read"])
    consent_granted: bool = True


class DeviceRegistration(BaseModel):
    device_id: str
    provider: str
    protocol: str
    environment: Literal["simulated", "live"]
    region: str
    scopes: List[str]
    status: Literal["active", "revoked"] = "active"
    consent_granted: bool = True
    token_preview: str
    registered_at: str
    last_seen_at: Optional[str] = None
    total_readings: int = 0
