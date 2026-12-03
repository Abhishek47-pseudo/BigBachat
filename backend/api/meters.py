import random
import math
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Union
from sqlalchemy.orm import Session
from config.settings import get_settings
from database import (
    get_db,
    Meter,
    InstantaneousReading,
    CumulativeReading,
    IntervalData,
    Alert,
    User,
)
from security.user_auth import (
    get_optional_user,
    get_user_household_ids,
    verify_meter_access,
)
from services.meter_service import diagnose_meter

_EXPLICIT_DEMO_METER_IDS = {"MTR-001", "MTR-982314-X"}

router = APIRouter(prefix="/api", tags=["Smart Meters"])


class ReadingIngestItem(BaseModel):
    timestamp: str
    meter_id: str
    kwh: Optional[float] = None
    status: Optional[str] = "ok"
    forecast: Optional[float] = None
    anomaly: Optional[bool] = False
    reason: Optional[str] = None
    voltage_v: Optional[float] = None
    frequency_hz: Optional[float] = None
    power_factor: Optional[float] = None
    current_a: Optional[float] = None


class MeterDiagnosticBody(BaseModel):
    activePowerKw: Optional[float] = None
    reactivePowerKvar: Optional[float] = None
    voltageV: Optional[float] = None
    currentA: Optional[float] = None
    frequencyHz: Optional[float] = None


@router.get("/meters")
def list_meters(
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """List smart meters scoped to the authenticated user's households (or explicit demo mode)."""
    cfg = get_settings()
    if user is not None:
        hh_ids = get_user_household_ids(db, user)
        if not hh_ids:
            return []
        meters = db.query(Meter).filter(Meter.household_id.in_(hh_ids)).order_by(Meter.id.asc()).all()
    else:
        if cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
            raise HTTPException(status_code=401, detail="Authentication required.")
        meters = (
            db.query(Meter)
            .filter((Meter.is_demo == True) | (Meter.household_id.is_(None)))
            .order_by(Meter.id.asc())
            .all()
        )
    return [
        {
            "id": m.id,
            "status": m.status,
            "last_updated": m.last_updated.isoformat() if m.last_updated else None,
            "zip_code": m.zip_code,
            "timezone": m.timezone,
            "household_id": m.household_id,
            "is_demo": bool(m.is_demo),
        }
        for m in meters
    ]


@router.get("/meters/{id}")
def get_meter(
    id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Get meter telemetry and latest readings with strict household ownership validation."""
    cfg = get_settings()
    if user is not None:
        meter = verify_meter_access(db, user, id)
    else:
        if cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
            raise HTTPException(status_code=401, detail="Authentication required.")
        meter = db.query(Meter).filter(Meter.id == id).first()
        if meter and meter.household_id is not None and not meter.is_demo:
            raise HTTPException(status_code=403, detail="Authentication required for household meter.")
        if not meter:
            if id in _EXPLICIT_DEMO_METER_IDS:
                return {
                    "id": id,
                    "status": "ONLINE",
                    "is_demo": True,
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
            raise HTTPException(status_code=404, detail="Meter not found.")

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
def get_meter_intervals(
    id: str,
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Get recent 15-minute intervals for charts (household-scoped when authenticated)."""
    cfg = get_settings()
    if user is not None:
        verify_meter_access(db, user, id)
    elif cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
        raise HTTPException(status_code=401, detail="Authentication required.")
    else:
        meter = db.query(Meter).filter(Meter.id == id).first()
        if meter and meter.household_id is not None and not meter.is_demo:
            raise HTTPException(status_code=403, detail="Authentication required for household meter.")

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
    """
    Ingest smart meter interval readings into the database with real-time
    Z-score anomaly detection, telemetry calculation, and state updates.
    """
    batch = payload if isinstance(payload, list) else [payload]
    results = []

    for r in batch:
        try:
            ts = datetime.fromisoformat(r.timestamp.replace("Z", "+00:00"))
        except Exception:
            ts = datetime.utcnow()

        is_down = r.kwh is None
        detected_anomaly = False
        anomaly_reason = r.reason
        calculated_z_score = 0.0

        if not is_down and r.kwh is not None:
            kwh = float(r.kwh)

            # 1. Real-time Z-score calculation based on recent meter history
            recent_intervals = (
                db.query(IntervalData)
                .filter(IntervalData.meter_id == r.meter_id)
                .order_by(IntervalData.timestamp.desc())
                .limit(24)
                .all()
            )
            hist_vals = [i.consumption_kwh for i in recent_intervals if i.consumption_kwh is not None]

            if len(hist_vals) >= 3:
                rolling_mean = float(sum(hist_vals) / len(hist_vals))
                variance = sum((x - rolling_mean) ** 2 for x in hist_vals) / max(1, len(hist_vals) - 1)
                rolling_std = max(0.12, math.sqrt(variance))
                calculated_z_score = (kwh - rolling_mean) / rolling_std
            else:
                rolling_mean = float(r.forecast) if r.forecast is not None else 2.5
                rolling_std = 0.5
                calculated_z_score = (kwh - rolling_mean) / rolling_std

            # Statistical anomaly threshold: |Z| >= 2.8 or explicitly flagged
            is_stat_anomaly = abs(calculated_z_score) >= 2.8
            detected_anomaly = bool(r.anomaly or is_stat_anomaly)

            if detected_anomaly and not anomaly_reason:
                if calculated_z_score >= 3.5:
                    pct_spike = round(((kwh - rolling_mean) / max(0.1, rolling_mean)) * 100.0, 1)
                    anomaly_reason = f"High Surge Spike (+{pct_spike}%, Z={calculated_z_score:.2f})"
                elif calculated_z_score <= -3.0:
                    anomaly_reason = f"Sudden Consumption Drop (Z={calculated_z_score:.2f})"
                else:
                    anomaly_reason = f"Statistical Anomaly (Z={calculated_z_score:.2f})"

            # 2. Electrical physics & power flow telemetry
            pf = float(r.power_factor) if r.power_factor is not None else 0.95
            pf = max(0.5, min(1.0, pf))

            # Voltage drop equation: V = V_nominal - (I * R_feeder)
            if r.voltage_v is not None:
                voltage = float(r.voltage_v)
            else:
                nominal_v = 230.0
                est_current = (kwh * 1000.0) / (nominal_v * pf)
                feeder_r = 0.35  # Ohm
                voltage = round(max(198.0, min(242.0, nominal_v - est_current * feeder_r * 0.3)), 2)

            if r.current_a is not None:
                current = float(r.current_a)
            else:
                current = round((kwh * 1000.0) / (max(100.0, voltage) * pf), 2)

            if r.frequency_hz is not None:
                freq = float(r.frequency_hz)
            else:
                # Governor frequency droop: delta_f = - R_droop * delta_P
                delta_p = kwh - rolling_mean
                freq = round(max(49.88, min(50.12, 50.0 - (delta_p * 0.015))), 3)

            # Cumulative energy integration
            last_cumulative = (
                db.query(CumulativeReading)
                .filter(CumulativeReading.meter_id == r.meter_id)
                .order_by(CumulativeReading.timestamp.desc())
                .first()
            )
            prev_total = last_cumulative.total_active_energy_kwh if last_cumulative else 0.0
            prev_reactive = last_cumulative.total_reactive_energy_kvarh if last_cumulative else 0.0
            reactive_kvar = kwh * math.tan(math.acos(pf))

            db.add(
                IntervalData(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    consumption_kwh=kwh,
                    peak_demand_kw=round(kwh * 1.15, 2),
                    forecast_kwh=r.forecast if r.forecast is not None else round(rolling_mean, 2),
                )
            )
            db.add(
                InstantaneousReading(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    active_power_kw=round(kwh, 3),
                    reactive_power_kvar=round(reactive_kvar, 3),
                    voltage_v=voltage,
                    current_a=current,
                    frequency_hz=freq,
                )
            )
            db.add(
                CumulativeReading(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    total_active_energy_kwh=round(prev_total + kwh, 3),
                    total_reactive_energy_kvarh=round(prev_reactive + reactive_kvar * 0.25, 3),
                )
            )

        # 3. Meter status upsert
        meter = db.query(Meter).filter(Meter.id == r.meter_id).first()
        status = "OFFLINE" if is_down else ("WARNING" if detected_anomaly else "ONLINE")
        if not meter:
            meter = Meter(id=r.meter_id, status=status, last_updated=ts)
            db.add(meter)
        else:
            meter.status = status
            meter.last_updated = ts

        # 4. Persist alert if anomaly detected
        if detected_anomaly:
            db.add(
                Alert(
                    meter_id=r.meter_id,
                    timestamp=ts,
                    type=anomaly_reason or "Statistical Z-Score Anomaly",
                    kwh=r.kwh,
                    forecast=r.forecast,
                )
            )

        results.append({
            "meter_id": r.meter_id,
            "status": status,
            "anomaly": detected_anomaly,
            "z_score": round(calculated_z_score, 2),
            "reason": anomaly_reason,
        })

    db.commit()
    return {"ingested": len(batch), "results": results}


@router.get("/alerts")
def get_alerts(
    meter_id: Optional[str] = Query(None),
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Retrieve recent alerts scoped to the authenticated user's authorised meters."""
    cfg = get_settings()
    query = db.query(Alert)
    if user is not None:
        hh_ids = get_user_household_ids(db, user)
        if meter_id:
            verify_meter_access(db, user, meter_id)
            query = query.filter(Alert.meter_id == meter_id)
        else:
            if not hh_ids:
                return []
            allowed_meter_ids = [
                m[0] for m in db.query(Meter.id).filter(Meter.household_id.in_(hh_ids)).all()
            ]
            if not allowed_meter_ids:
                return []
            query = query.filter(Alert.meter_id.in_(allowed_meter_ids))
    else:
        if cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
            raise HTTPException(status_code=401, detail="Authentication required.")
        if meter_id:
            meter = db.query(Meter).filter(Meter.id == meter_id).first()
            if meter and meter.household_id is not None and not meter.is_demo:
                raise HTTPException(status_code=403, detail="Authentication required for household meter.")
            query = query.filter(Alert.meter_id == meter_id)
        else:
            demo_meter_ids = [
                m[0] for m in db.query(Meter.id).filter((Meter.is_demo == True) | (Meter.household_id.is_(None))).all()
            ]
            if demo_meter_ids:
                query = query.filter(Alert.meter_id.in_(demo_meter_ids))
    alerts = query.order_by(Alert.timestamp.desc()).limit(50).all()
    return [
        {
            "id": a.id,
            "meter_id": a.meter_id,
            "timestamp": (
                a.timestamp.replace(tzinfo=timezone.utc).isoformat()
                if a.timestamp.tzinfo is None
                else a.timestamp.isoformat()
            ),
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
    user: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Run an AI health and power quality audit on a meter."""
    cfg = get_settings()
    if user is not None:
        verify_meter_access(db, user, id)
    elif cfg.is_production or cfg.auth_enabled or not cfg.demo_mode_enabled:
        raise HTTPException(status_code=401, detail="Authentication required.")
    else:
        meter = db.query(Meter).filter(Meter.id == id).first()
        if meter and meter.household_id is not None and not meter.is_demo:
            raise HTTPException(status_code=403, detail="Authentication required for household meter.")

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
