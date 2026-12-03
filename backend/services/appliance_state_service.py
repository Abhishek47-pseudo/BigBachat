"""Shared Appliance-State & Telemetry Service for Normal and Developer Modes.

Maintains a single source of truth for household appliances, separating:
- observed readings (direct smart plugs / sub-meters)
- inferred readings (temporal NILM disaggregation)
- simulated readings (Developer Mode synthetic telemetry)
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from database import ApplianceDeviceState, ApplianceTelemetrySample, InstantaneousReading
from services.personalisation.appliance_nilm import (
    APPLIANCE_SIGNATURES,
    infer_temporal_appliance_states,
)

APPLIANCE_ICON_MAP: Dict[str, str] = {
    "baseload_fridge_router": "cube-outline",
    "ceiling_fan": "Aperture-outline".lower(),
    "led_lights": "bulb-outline",
    "air_conditioner": "snow-outline",
    "water_heater": "flame-outline",
    "washing_machine": "water-outline",
    "television": "tv-outline",
    "workstation_pc": "laptop-outline",
    "microwave_oven": "restaurant-outline",
    "induction_cooktop": "bonfire-outline",
    "water_purifier": "water-outline",
    "steam_iron": "shirt-outline",
    "mixer_grinder": "cafe-outline",
    "ev_charger_home": "flash-outline",
}


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def ensure_household_appliances(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
) -> List[ApplianceDeviceState]:
    """Ensure all realistic appliance records exist for a household."""
    existing = (
        db.query(ApplianceDeviceState)
        .filter(ApplianceDeviceState.household_id == household_id)
        .all()
    )
    existing_by_id = {row.appliance_id: row for row in existing}
    now = _utcnow_naive()
    created: List[ApplianceDeviceState] = []

    for sig in APPLIANCE_SIGNATURES:
        app_id = sig["id"]
        if app_id in existing_by_id:
            row = existing_by_id[app_id]
            # Backfill category/quantity if needed
            if not getattr(row, "category", None) or row.category == "general":
                row.category = sig.get("category", "general")
            if not getattr(row, "quantity", None) or row.quantity < 1:
                row.quantity = int(sig.get("default_quantity", 1))
            if row.current_state == "ON" and getattr(row, "active_count", 0) == 0:
                row.active_count = 1
            continue

        is_baseload = app_id == "baseload_fridge_router"
        default_state = "ON" if is_baseload else "OFF"
        rated_kw = float(sig["typical_kw"])
        qty = int(sig.get("default_quantity", 1))
        active_cnt = 1 if is_baseload else 0
        row = ApplianceDeviceState(
            household_id=household_id,
            meter_id=meter_id,
            appliance_id=app_id,
            name=sig["name"],
            category=sig.get("category", "general"),
            icon=APPLIANCE_ICON_MAP.get(app_id, "flash-outline"),
            rated_kw=rated_kw,
            quantity=qty,
            active_count=active_cnt,
            is_blocked=False,
            default_state=default_state,
            current_state=default_state,
            power_kw=rated_kw if is_baseload else 0.0,
            data_source="inferred",
            confidence=0.82 if is_baseload else 0.70,
            has_smart_plug=False,
            last_transition_at=now,
            updated_at=now,
        )
        db.add(row)
        created.append(row)

    all_rows = existing + created

    # Seed an initial baseline telemetry sample if none exist
    has_samples = (
        db.query(ApplianceTelemetrySample)
        .filter(ApplianceTelemetrySample.household_id == household_id)
        .first()
    )
    if not has_samples:
        baseload_kw = 0.16
        snapshot = {
            c.appliance_id: {"state": c.current_state, "active_count": c.active_count, "power_kw": c.power_kw}
            for c in all_rows
        }
        db.add(
            ApplianceTelemetrySample(
                household_id=household_id,
                meter_id=meter_id,
                timestamp=now - timedelta(minutes=60),
                aggregate_kw=baseload_kw,
                baseline_kw=0.85,
                source_mode="normal",
                appliance_snapshot_json=json.dumps(snapshot),
            )
        )
        db.add(
            ApplianceTelemetrySample(
                household_id=household_id,
                meter_id=meter_id,
                timestamp=now - timedelta(minutes=45),
                aggregate_kw=baseload_kw,
                baseline_kw=0.85,
                source_mode="normal",
                appliance_snapshot_json=json.dumps(snapshot),
            )
        )

    if created or not has_samples:
        db.commit()
        for c in created:
            db.refresh(c)
    return all_rows


def _serialize_appliance(row: ApplianceDeviceState, nilm_pred: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Serialize appliance state, prioritizing direct smart plug telemetry over NILM."""
    qty = max(1, int(getattr(row, "quantity", 1) or 1))
    if row.has_smart_plug:
        state = row.current_state
        power_kw = round(float(row.power_kw), 3)
        active_count = int(getattr(row, "active_count", 1 if state == "ON" else 0) or 0)
        confidence = 0.98
        data_source = "observed"
        uncertainty_reason = None
    elif nilm_pred is not None:
        state = nilm_pred["estimated_state"]
        power_kw = round(float(nilm_pred["estimated_kw"]), 3)
        active_count = int(nilm_pred.get("estimated_active_count", 1 if state == "ON" else 0) or 0)
        confidence = round(float(nilm_pred["confidence"]), 3)
        data_source = "inferred"
        uncertainty_reason = nilm_pred.get("uncertainty_reason")
    else:
        state = row.current_state
        power_kw = round(float(row.power_kw), 3)
        active_count = int(getattr(row, "active_count", 1 if state == "ON" else 0) or 0)
        confidence = round(float(row.confidence), 3)
        data_source = row.data_source
        uncertainty_reason = "Insufficient recent high-resolution telemetry for temporal confirmation." if confidence < 0.55 else None

    return {
        "appliance_id": row.appliance_id,
        "name": row.name,
        "category": getattr(row, "category", "general") or "general",
        "icon": row.icon,
        "rated_kw": round(float(row.rated_kw), 3),
        "quantity": qty,
        "active_count": active_count,
        "is_blocked": bool(getattr(row, "is_blocked", False)),
        "default_state": row.default_state,
        "state": state,
        "power_kw": power_kw,
        "confidence": confidence,
        "data_source": data_source,
        "has_smart_plug": bool(row.has_smart_plug),
        "last_transition_at": row.last_transition_at.isoformat() if row.last_transition_at else None,
        "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        "is_uncertain": state == "UNCERTAIN" or confidence < 0.55,
        "uncertainty_reason": uncertainty_reason,
    }


def get_appliance_states(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
    mode: str = "normal",
) -> Dict[str, Any]:
    """Return unified appliance states for Normal Mode or Developer Mode."""
    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    samples = (
        db.query(ApplianceTelemetrySample)
        .filter(ApplianceTelemetrySample.household_id == household_id)
        .order_by(ApplianceTelemetrySample.timestamp.asc())
        .limit(120)
        .all()
    )

    sample_dicts = [
        {
            "timestamp": s.timestamp.isoformat(),
            "aggregate_kw": s.aggregate_kw,
            "baseline_kw": s.baseline_kw,
            "source_mode": s.source_mode,
        }
        for s in samples
    ]

    # Include latest instantaneous meter reading if available and newer than last sample
    latest_inst = (
        db.query(InstantaneousReading)
        .filter(InstantaneousReading.meter_id == meter_id)
        .order_by(InstantaneousReading.timestamp.desc())
        .first()
    )
    if latest_inst and (not samples or latest_inst.timestamp > samples[-1].timestamp):
        sample_dicts.append(
            {
                "timestamp": latest_inst.timestamp.isoformat(),
                "aggregate_kw": float(latest_inst.active_power_kw),
                "baseline_kw": 0.85,
                "source_mode": "meter",
            }
        )

    custom_ratings = {r.appliance_id: float(r.rated_kw) for r in rows}
    custom_quantities = {r.appliance_id: max(1, int(getattr(r, "quantity", 1) or 1)) for r in rows}
    smart_plugs = {
        r.appliance_id: {
            "state": r.current_state,
            "active_count": int(getattr(r, "active_count", 1 if r.current_state == "ON" else 0) or 0),
            "power_kw": float(r.power_kw),
            "last_transition_at": r.last_transition_at.isoformat() if r.last_transition_at else None,
        }
        for r in rows
        if r.has_smart_plug
    }
    nilm_result = infer_temporal_appliance_states(
        household_id=household_id,
        telemetry_samples=sample_dicts,
        appliance_ratings_kw=custom_ratings,
        smart_plug_states=smart_plugs,
        appliance_quantities=custom_quantities,
    )
    nilm_by_id = {a["appliance_id"]: a for a in nilm_result.get("appliances", [])}

    appliances_out: List[Dict[str, Any]] = []
    for row in rows:
        if mode == "developer":
            item = _serialize_appliance(row, nilm_pred=None)
            item["nilm_prediction"] = nilm_by_id.get(row.appliance_id)
        else:
            item = _serialize_appliance(row, nilm_pred=nilm_by_id.get(row.appliance_id))
        appliances_out.append(item)

    latest_agg = sample_dicts[-1]["aggregate_kw"] if sample_dicts else sum(a["power_kw"] for a in appliances_out)
    return {
        "household_id": household_id,
        "meter_id": meter_id,
        "mode": mode,
        "aggregate_kw": round(float(latest_agg), 3),
        "nilm_method": nilm_result.get("method", "ml_random_forest_nilm_v2"),
        "unexplained_kw": nilm_result.get("unexplained_kw", 0.0),
        "data_sufficiency": nilm_result.get("data_sufficiency", "insufficient"),
        "appliances": appliances_out,
        "transitions": nilm_result.get("transitions", []),
        "disclaimer": nilm_result.get("disclaimer"),
        "updated_at": _utcnow_naive().isoformat(),
    }


def toggle_appliance_state(
    db: Session,
    household_id: str,
    appliance_id: str,
    target_state: str,
    meter_id: str = "MTR-001",
    power_kw: Optional[float] = None,
    active_count: Optional[int] = None,
    timestamp: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Developer Mode: manually switch an appliance ON/OFF or set active unit count and emit synthetic telemetry."""
    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    target_row = next((r for r in rows if r.appliance_id == appliance_id), None)
    if not target_row:
        raise ValueError(f"Unknown appliance_id: {appliance_id}")

    norm_state = target_state.strip().upper()
    if norm_state not in ("ON", "OFF"):
        raise ValueError("target_state must be 'ON' or 'OFF'")

    qty = max(1, int(getattr(target_row, "quantity", 1) or 1))
    ts = (timestamp.replace(tzinfo=None) if timestamp and timestamp.tzinfo else timestamp) or _utcnow_naive()
    prev_state = target_row.current_state

    if active_count is not None:
        clamped_cnt = max(0, min(qty, int(active_count)))
        target_row.active_count = clamped_cnt
        norm_state = "ON" if clamped_cnt > 0 else "OFF"
    else:
        target_row.active_count = 1 if norm_state == "ON" else 0

    target_row.current_state = norm_state
    if norm_state == "ON":
        target_row.power_kw = (
            float(power_kw)
            if power_kw is not None
            else round(float(target_row.rated_kw) * target_row.active_count, 3)
        )
    else:
        target_row.power_kw = 0.0
    target_row.data_source = "observed" if target_row.has_smart_plug else "simulated"
    target_row.confidence = 0.98 if target_row.has_smart_plug else 0.95
    if prev_state != norm_state:
        target_row.last_transition_at = ts
    target_row.updated_at = ts

    # Recompute aggregate household power from all appliances
    agg_kw = round(sum(float(r.power_kw) for r in rows), 3)
    snapshot = {
        r.appliance_id: {
            "state": r.current_state,
            "active_count": int(getattr(r, "active_count", 0) or 0),
            "power_kw": round(float(r.power_kw), 3),
        }
        for r in rows
    }
    sample = ApplianceTelemetrySample(
        household_id=household_id,
        meter_id=meter_id,
        timestamp=ts,
        aggregate_kw=agg_kw,
        baseline_kw=0.85,
        source_mode="smart_plug" if target_row.has_smart_plug else "developer",
        appliance_snapshot_json=json.dumps(snapshot),
    )
    db.add(sample)
    db.commit()
    db.refresh(target_row)

    return {
        "status": "UPDATED",
        "household_id": household_id,
        "appliance_id": appliance_id,
        "previous_state": prev_state,
        "current_state": target_row.current_state,
        "active_count": target_row.active_count,
        "quantity": qty,
        "power_kw": target_row.power_kw,
        "aggregate_kw": agg_kw,
        "timestamp": ts.isoformat(),
    }


def configure_appliance(
    db: Session,
    household_id: str,
    appliance_id: str,
    rated_kw: Optional[float] = None,
    default_state: Optional[str] = None,
    has_smart_plug: Optional[bool] = None,
    quantity: Optional[int] = None,
    is_blocked: Optional[bool] = None,
    meter_id: str = "MTR-001",
) -> Dict[str, Any]:
    """Developer Mode: configure wattage, quantity, block flag, default state, or smart-plug telemetry source."""
    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    row = next((r for r in rows if r.appliance_id == appliance_id), None)
    if not row:
        raise ValueError(f"Unknown appliance_id: {appliance_id}")

    if quantity is not None:
        row.quantity = max(1, min(50, int(quantity)))
        if row.active_count > row.quantity:
            row.active_count = row.quantity
    if rated_kw is not None:
        row.rated_kw = max(0.01, float(rated_kw))
        if row.current_state == "ON":
            cnt = max(1, int(getattr(row, "active_count", 1) or 1))
            row.power_kw = round(row.rated_kw * cnt, 3)
    if default_state is not None:
        ds = default_state.strip().upper()
        if ds not in ("ON", "OFF"):
            raise ValueError("default_state must be 'ON' or 'OFF'")
        row.default_state = ds
    if has_smart_plug is not None:
        row.has_smart_plug = bool(has_smart_plug)
        row.data_source = "observed" if row.has_smart_plug else "inferred"
        row.confidence = 0.98 if row.has_smart_plug else 0.75
    if is_blocked is not None:
        row.is_blocked = bool(is_blocked)

    row.updated_at = _utcnow_naive()
    db.commit()
    db.refresh(row)
    return _serialize_appliance(row)


def randomize_appliances(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
    scenario: str = "realistic",
) -> Dict[str, Any]:
    """Developer Mode: randomize active appliance states/counts (respecting is_blocked) and emit telemetry."""
    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    ts = _utcnow_naive()
    sc = (scenario or "realistic").strip().lower()

    # Scenario probabilities per category / appliance
    for row in rows:
        if getattr(row, "is_blocked", False):
            continue

        aid = row.appliance_id
        cat = getattr(row, "category", "general")
        qty = max(1, int(getattr(row, "quantity", 1) or 1))

        if sc == "all_off":
            cnt = 1 if aid == "baseload_fridge_router" else 0
        elif sc == "morning":
            if aid == "baseload_fridge_router":
                cnt = 1
            elif aid in ("water_heater", "mixer_grinder", "water_purifier"):
                cnt = 1 if random.random() < 0.8 else 0
            elif aid == "led_lights":
                cnt = random.randint(1, min(qty, 4))
            elif aid == "ceiling_fan":
                cnt = random.randint(1, min(qty, 2))
            elif aid == "steam_iron":
                cnt = 1 if random.random() < 0.45 else 0
            else:
                cnt = 0
        elif sc == "afternoon":
            if aid == "baseload_fridge_router":
                cnt = 1
            elif aid == "air_conditioner":
                cnt = random.randint(1, qty)
            elif aid == "ceiling_fan":
                cnt = random.randint(2, qty)
            elif aid == "workstation_pc":
                cnt = random.randint(1, qty)
            elif aid == "led_lights":
                cnt = random.randint(0, 2)
            else:
                cnt = 1 if random.random() < 0.2 else 0
        elif sc == "evening_peak":
            if aid == "baseload_fridge_router":
                cnt = 1
            elif aid == "led_lights":
                cnt = random.randint(max(1, qty // 2), qty)
            elif aid == "ceiling_fan":
                cnt = random.randint(max(1, qty // 2), qty)
            elif aid == "television":
                cnt = random.randint(1, qty)
            elif aid == "air_conditioner":
                cnt = random.randint(1, qty)
            elif cat == "kitchen":
                cnt = 1 if random.random() < 0.6 else 0
            else:
                cnt = 1 if random.random() < 0.3 else 0
        elif sc == "night":
            if aid == "baseload_fridge_router":
                cnt = 1
            elif aid == "ceiling_fan":
                cnt = random.randint(1, min(qty, 3))
            elif aid == "air_conditioner":
                cnt = 1 if random.random() < 0.7 else 0
            elif aid == "ev_charger_home":
                cnt = 1 if random.random() < 0.6 else 0
            elif aid == "led_lights":
                cnt = random.randint(0, 1)
            else:
                cnt = 0
        else:
            # realistic / chaos randomizer
            if aid == "baseload_fridge_router":
                cnt = 1
            elif qty > 1:
                cnt = random.randint(0, qty)
            else:
                prob = 0.45 if cat in ("electronics", "cooling", "lighting") else 0.30
                cnt = 1 if random.random() < prob else 0

        new_state = "ON" if cnt > 0 else "OFF"
        if row.current_state != new_state:
            row.last_transition_at = ts
        row.active_count = cnt
        row.current_state = new_state
        row.power_kw = round(float(row.rated_kw) * cnt, 3) if cnt > 0 else 0.0
        row.data_source = "observed" if row.has_smart_plug else "simulated"
        row.confidence = 0.98 if row.has_smart_plug else 0.95
        row.updated_at = ts

    agg_kw = round(sum(float(r.power_kw) for r in rows), 3)
    snapshot = {
        r.appliance_id: {
            "state": r.current_state,
            "active_count": int(getattr(r, "active_count", 0) or 0),
            "power_kw": round(float(r.power_kw), 3),
        }
        for r in rows
    }
    sample = ApplianceTelemetrySample(
        household_id=household_id,
        meter_id=meter_id,
        timestamp=ts,
        aggregate_kw=agg_kw,
        baseline_kw=0.85,
        source_mode="developer",
        appliance_snapshot_json=json.dumps(snapshot),
    )
    db.add(sample)
    db.commit()

    return {
        "status": "RANDOMIZED",
        "scenario": sc,
        "aggregate_kw": agg_kw,
        "developer_view": get_appliance_states(db, household_id=household_id, meter_id=meter_id, mode="developer"),
        "nilm_view": get_appliance_states(db, household_id=household_id, meter_id=meter_id, mode="normal"),
    }


def generate_synthetic_telemetry(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
    aggregate_kw: Optional[float] = None,
    baseline_kw: float = 0.85,
    noise_kw: float = 0.0,
    timestamp: Optional[datetime] = None,
    source_mode: str = "developer",
) -> Dict[str, Any]:
    """Generate a synthetic telemetry sample and run temporal NILM update."""
    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    ts = (timestamp.replace(tzinfo=None) if timestamp and timestamp.tzinfo else timestamp) or _utcnow_naive()

    if aggregate_kw is None:
        computed = sum(float(r.power_kw) for r in rows) + float(noise_kw)
        agg = round(max(0.0, computed), 3)
    else:
        agg = round(max(0.0, float(aggregate_kw) + float(noise_kw)), 3)

    snapshot = {
        r.appliance_id: {"state": r.current_state, "power_kw": round(float(r.power_kw), 3)}
        for r in rows
    }
    sample = ApplianceTelemetrySample(
        household_id=household_id,
        meter_id=meter_id,
        timestamp=ts,
        aggregate_kw=agg,
        baseline_kw=float(baseline_kw),
        source_mode=source_mode,
        appliance_snapshot_json=json.dumps(snapshot),
    )
    db.add(sample)
    db.commit()

    # Run temporal NILM on updated history
    state_view = get_appliance_states(db, household_id=household_id, meter_id=meter_id, mode="normal")
    return {
        "sample_timestamp": ts.isoformat(),
        "aggregate_kw": agg,
        "baseline_kw": baseline_kw,
        "source_mode": source_mode,
        "nilm_view": state_view,
    }


def get_telemetry_history(
    db: Session,
    household_id: str = "HH-001",
    start_time: Optional[datetime] = None,
    end_time: Optional[datetime] = None,
    limit: int = 100,
) -> List[ApplianceTelemetrySample]:
    """Fetch telemetry samples within an optional time window."""
    q = db.query(ApplianceTelemetrySample).filter(ApplianceTelemetrySample.household_id == household_id)
    if start_time is not None:
        st = start_time.replace(tzinfo=None) if start_time.tzinfo else start_time
        q = q.filter(ApplianceTelemetrySample.timestamp >= st)
    if end_time is not None:
        et = end_time.replace(tzinfo=None) if end_time.tzinfo else end_time
        q = q.filter(ApplianceTelemetrySample.timestamp <= et)
    return q.order_by(ApplianceTelemetrySample.timestamp.asc()).limit(limit).all()
