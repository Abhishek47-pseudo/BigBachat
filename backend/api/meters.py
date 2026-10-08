import random
import math
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Union
from sqlalchemy.orm import Session
from database import (
    get_db,
    Meter,
    InstantaneousReading,
    CumulativeReading,
    IntervalData,
    Alert,
)
from services.meter_service import diagnose_meter

router = APIRouter(prefix="/api", tags=["Smart Meters"])


class ReadingIngestItem(BaseModel):
    timestamp: str
    meter_id: str
    kwh: Optional[float] = None
    status: Optional[str] = "ok"
    forecast: Optional[float] = None
    anomaly: Optional[bool] = False
    reason: Optional[str] = None


class MeterDiagnosticBody(BaseModel):
    activePowerKw: Optional[float] = None
    reactivePowerKvar: Optional[float] = None
    voltageV: Optional[float] = None
    currentA: Optional[float] = None
    frequencyHz: Optional[float] = None


@router.get("/meters")
def list_meters(db: Session = Depends(get_db)):
    """List all registered smart meters."""
    meters = db.query(Meter).order_by(Meter.id.asc()).all()
    return [
        {
            "id": m.id,
            "status": m.status,
            "last_updated": m.last_updated.isoformat() if m.last_updated else None,
            "zip_code": m.zip_code,
            "timezone": m.timezone,
        }
        for m in meters
    ]


@router.get("/meters/{id}")
def get_meter(id: str, db: Session = Depends(get_db)):
    """Get meter telemetry and latest readings."""
    meter = db.query(Meter).filter(Meter.id == id).first()
    if not meter:
        # If not present in DB, provide default telemetry so UI displays nicely
        return {
            "id": id,
            "status": "ONLINE",
            "last_updated": datetime.utcnow().isoformat(),
            "zip_code": "281001",
            "timezone": "Asia/Kolkata",
            "instantaneousReadings": [
                {
                    "active_power_kw": 2.45,
                    "reactive_power_kvar": 0.31,
                    "voltage_v": 230.2,
                    "current_a": 10.6,
                    "frequency_hz": 50.02,
                }
            ],
            "cumulativeReadings": [
                {
                    "total_active_energy_kwh": 14250.85,
                    "total_reactive_energy_kvarh": 1820.40,
                }
            ],
        }

    latest_instant = (
        db.query(InstantaneousReading)
        .filter(InstantaneousReading.meter_id == id)
        .order_by(InstantaneousReading.timestamp.desc())
        .first()
    )
    latest_cumulative = (
        db.query(CumulativeReading)
        .filter(CumulativeReading.meter_id == id)
        .order_by(CumulativeReading.timestamp.desc())
        .first()
    )

    return {
        "id": meter.id,
        "status": meter.status,
        "last_updated": meter.last_updated.isoformat() if meter.last_updated else None,
        "zip_code": meter.zip_code,
        "timezone": meter.timezone,
        "instantaneousReadings": [
            {
                "active_power_kw": latest_instant.active_power_kw,
                "reactive_power_kvar": latest_instant.reactive_power_kvar,
                "voltage_v": latest_instant.voltage_v,
                "current_a": latest_instant.current_a,
                "frequency_hz": latest_instant.frequency_hz,
            }
        ]
        if latest_instant
        else [],
        "cumulativeReadings": [
            {
                "total_active_energy_kwh": latest_cumulative.total_active_energy_kwh,
                "total_reactive_energy_kvarh": latest_cumulative.total_reactive_energy_kvarh,
            }
        ]
        if latest_cumulative
        else [],
    }


@router.get("/meters/{id}/intervals")
def get_meter_intervals(id: str, db: Session = Depends(get_db)):
    """Get recent 15-minute intervals for charts."""
    intervals = (
        db.query(IntervalData)
        .filter(IntervalData.meter_id == id)
        .order_by(IntervalData.timestamp.desc())
        .limit(24)
        .all()
    )
    intervals.reverse()
    return [
        {
            "id": i.id,
            "meter_id": i.meter_id,
            "timestamp": i.timestamp.isoformat(),
            "consumption_kwh": i.consumption_kwh,
            "peak_demand_kw": i.peak_demand_kw,
            "forecast_kwh": i.forecast_kwh,
        }
        for i in intervals
    ]


@router.post("/readings")
def ingest_readings(
    payload: Union[ReadingIngestItem, List[ReadingIngestItem]],
    db: Session = Depends(get_db),
):
    """Ingest simulated or telemetry readings into the database."""
    batch = payload if isinstance(payload, list) else [payload]
    for r in batch:
        ts = datetime.fromisoformat(r.timestamp)
        is_down = r.kwh is None

        # Upsert meter
        meter = db.query(Meter).filter(Meter.id == r.meter_id).first()
        status = "OFFLINE" if is_down else ("WARNING" if r.anomaly else "ONLINE")
        if not meter:
            meter = Meter(id=r.meter_id, status=status, last_updated=ts)
            db.add(meter)
        else:
            meter.status = status
            meter.last_updated = ts

        if not is_down and r.kwh is not None:
            kwh = r.kwh
            last_cumulative = (
                db.query(CumulativeReading)
                .filter(CumulativeReading.meter_id == r.meter_id)
                .order_by(CumulativeReading.timestamp.desc())
                .first()
            )
            voltage = 230.0 + (random.random() - 0.5) * 6.0
            pf = 0.95

            db.add(
                IntervalData(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    consumption_kwh=kwh,
                    peak_demand_kw=kwh * 1.15,
                    forecast_kwh=r.forecast,
                )
            )
            db.add(
                InstantaneousReading(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    active_power_kw=kwh,
                    reactive_power_kvar=kwh * math.tan(math.acos(pf)),
                    voltage_v=voltage,
                    current_a=(kwh * 1000) / (voltage * pf),
                    frequency_hz=50.0 + (random.random() - 0.5) * 0.1,
                )
            )
            prev_total = (
                last_cumulative.total_active_energy_kwh if last_cumulative else 0.0
            )
            prev_reactive = (
                last_cumulative.total_reactive_energy_kvarh if last_cumulative else 0.0
            )
            db.add(
                CumulativeReading(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    total_active_energy_kwh=prev_total + kwh,
                    total_reactive_energy_kvarh=prev_reactive + kwh * 0.33,
                )
            )

        if r.anomaly:
            db.add(
                Alert(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    type=r.reason or "anomaly",
                    kwh=r.kwh,
                    forecast=r.forecast,
                )
            )

    db.commit()
    return {"ingested": len(batch)}


@router.get("/alerts")
def get_alerts(meter_id: Optional[str] = Query(None), db: Session = Depends(get_db)):
    """Retrieve recent alerts for a specific meter or all meters."""
    query = db.query(Alert)
    if meter_id:
        query = query.filter(Alert.meter_id == meter_id)
    alerts = query.order_by(Alert.timestamp.desc()).limit(50).all()
    return [
        {
            "id": a.id,
            "meter_id": a.meter_id,
            "timestamp": a.timestamp.isoformat(),
            "type": a.type,
            "kwh": a.kwh,
            "forecast": a.forecast,
        }
        for a in alerts
    ]


@router.post("/ai/meter-diagnostic/{id}")
def run_meter_diagnostic(
    id: str,
    payload: Optional[MeterDiagnosticBody] = None,
    db: Session = Depends(get_db),
):
    """Run an AI health and power quality audit on a meter."""
    p = payload or MeterDiagnosticBody()
    active_kw = p.activePowerKw
    reactive_kvar = p.reactivePowerKvar
    voltage_v = p.voltageV
    current_a = p.currentA
    freq_hz = p.frequencyHz

    if active_kw is None:
        latest = (
            db.query(InstantaneousReading)
            .filter(InstantaneousReading.meter_id == id)
            .order_by(InstantaneousReading.timestamp.desc())
            .first()
        )
        if latest:
            active_kw = latest.active_power_kw
            reactive_kvar = latest.reactive_power_kvar
            voltage_v = latest.voltage_v
            current_a = latest.current_a
            freq_hz = latest.frequency_hz
        else:
            active_kw, reactive_kvar, voltage_v, current_a, freq_hz = (
                2.45,
                0.31,
                230.2,
                10.6,
                50.02,
            )

    return diagnose_meter(
        active_power_kw=active_kw,
        reactive_power_kvar=reactive_kvar or 0.3,
        voltage_v=voltage_v or 230.0,
        current_a=current_a or 10.0,
        frequency_hz=freq_hz or 50.0,
    )
