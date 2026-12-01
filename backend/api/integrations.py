"""Phase 24 API Router — External Integrations, Tariff Registry, Weather & Telemetry Gateway."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, HTTPException, Query
from pydantic import BaseModel, Field

from schemas.integrations import (
    DeviceRegistrationRequest,
    TariffIngestionPayload,
    WeatherObservation,
)
from services.integrations.base import get_health_monitor
from services.integrations.tariff_integration import get_tariff_integration_service
from services.integrations.telemetry_gateway import get_telemetry_gateway
from services.integrations.weather_integration import (
    align_weather_with_demand,
    evaluate_weather_forecast_impact,
    get_weather_adapter,
)

router = APIRouter(prefix="/api/integrations", tags=["External Integrations"])


class TariffReviewRequest(BaseModel):
    decision: str = Field(..., description="approve | reject")
    note: Optional[str] = None


class WeatherEvaluationRequest(BaseModel):
    demand_points: List[Dict[str, Any]]
    weather_observations: List[WeatherObservation]


class TelemetryIngestRequest(BaseModel):
    device_id: str
    declared_environment: Optional[str] = None
    payload: Dict[str, Any]


@router.get("/health")
def get_integrations_health():
    """Return health, freshness, permissions, and latency for all external integrations."""
    # Ensure singletons are initialized and registered
    get_tariff_integration_service()
    get_weather_adapter()
    get_telemetry_gateway()
    return get_health_monitor().get_all_snapshots()


@router.get("/tariffs/sources")
def list_tariff_sources():
    return {"sources": get_tariff_integration_service().list_sources()}


@router.get("/tariffs")
def list_tariffs(
    status: Optional[str] = Query(None, description="active | pending_review | superseded | rejected"),
    discom: Optional[str] = Query(None),
):
    records = get_tariff_integration_service().list_revisions(status=status, discom=discom)
    return {"count": len(records), "tariffs": [r.model_dump() for r in records]}


@router.post("/tariffs/ingest")
def ingest_tariff(payload: TariffIngestionPayload):
    rec = get_tariff_integration_service().ingest_tariff(payload)
    return rec.model_dump()


@router.post("/tariffs/{revision_id}/review")
def review_tariff(revision_id: str, body: TariffReviewRequest):
    try:
        rec = get_tariff_integration_service().review_revision(revision_id, body.decision, body.note)
        return rec.model_dump()
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/weather")
def fetch_weather(
    latitude: float = Query(27.4924),
    longitude: float = Query(77.6737),
    hours: int = Query(24, ge=1, le=168),
    simulate_failure: bool = Query(False),
):
    return get_weather_adapter().fetch_hourly_weather(
        latitude=latitude,
        longitude=longitude,
        hours=hours,
        simulate_failure=simulate_failure,
    )


@router.post("/weather/evaluate")
def evaluate_weather_impact(body: WeatherEvaluationRequest):
    aligned = align_weather_with_demand(body.demand_points, body.weather_observations)
    comparison = evaluate_weather_forecast_impact(aligned)
    return {
        "aligned_count": len(aligned),
        "comparison": comparison,
        "sample_aligned": [a.model_dump() for a in aligned[:5]],
    }


@router.get("/telemetry/devices")
def list_telemetry_devices(environment: Optional[str] = Query(None, description="simulated | live")):
    devices = get_telemetry_gateway().list_devices(environment=environment)
    return {"count": len(devices), "devices": devices}


@router.post("/telemetry/devices")
def register_telemetry_device(body: DeviceRegistrationRequest):
    try:
        return get_telemetry_gateway().register_device(body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/telemetry/devices/{device_id}/revoke")
def revoke_telemetry_device(device_id: str):
    try:
        return get_telemetry_gateway().revoke_device(device_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/telemetry/ingest")
def ingest_telemetry_reading(
    body: TelemetryIngestRequest,
    x_device_token: str = Header(..., alias="X-Device-Token"),
):
    try:
        return get_telemetry_gateway().ingest_reading(
            device_id=body.device_id,
            raw_payload=body.payload,
            device_token=x_device_token,
            declared_environment=body.declared_environment,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
