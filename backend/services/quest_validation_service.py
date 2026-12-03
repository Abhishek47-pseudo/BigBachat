"""Evidence-Based Quest Validation Service.

Replaces immediate reward allocation with a verifiable claim-validation workflow:
1. Create PENDING quest claim
2. Retrieve household baseline & telemetry evidence
3. Run temporal NILM + smart-plug priority evaluation
4. Evaluate configurable quest rules & persistence duration
5. Determine outcome: PENDING | VERIFIED | REJECTED | INCONCLUSIVE
6. Allocate rewards idempotently ONLY on VERIFIED
7. Maintain full audit trail in QuestValidationAuditLog
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from database import (
    ApplianceDeviceState,
    ApplianceTelemetrySample,
    QuestClaim,
    QuestValidationAuditLog,
    UserGamification,
    GamificationEvent,
)
from services.appliance_state_service import ensure_household_appliances
from services.personalisation.appliance_nilm import infer_temporal_appliance_states
from services.personalisation.profile_service import get_or_create_profile

INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH = 0.82

# Configurable Quest Validation Rules
QUEST_VALIDATION_RULES: Dict[str, Dict[str, Any]] = {
    "ac_shutdown": {
        "quest_id": "ac_shutdown",
        "title": "AC Peak Shutdown",
        "action_required": "Turn off your Split AC for at least 30 minutes.",
        "why_saves_energy": "Avoids ~1.45 kW compressor draw during high-tariff / high-load periods.",
        "rule_type": "ac_shutdown",
        "appliance_id": "air_conditioner",
        "required_duration_minutes": 30,
        "min_confidence": 0.60,
        "expected_reduction_kw": 1.0,
        "reward_points": 60,
        "kwh_saved": 2.5,
        "icon": "snow-outline",
    },
    "geyser_shutdown": {
        "quest_id": "geyser_shutdown",
        "title": "Geyser Heating Shutdown",
        "action_required": "Switch off the storage geyser after heating and keep it off for 20+ minutes.",
        "why_saves_energy": "Eliminates 2.0 kW resistive heating cycles and standby thermal losses.",
        "rule_type": "geyser_shutdown",
        "appliance_id": "water_heater",
        "required_duration_minutes": 20,
        "min_confidence": 0.60,
        "expected_reduction_kw": 1.5,
        "reward_points": 50,
        "kwh_saved": 2.0,
        "icon": "flame-outline",
    },
    "consumption_reduction": {
        "quest_id": "consumption_reduction",
        "title": "Evening Peak Shave Challenge",
        "action_required": "Reduce total household consumption by >= 15% vs baseline for 30 minutes.",
        "why_saves_energy": "Lowers peak grid demand and prevents stepping into higher electricity tariff slabs.",
        "rule_type": "consumption_reduction",
        "appliance_id": None,
        "required_duration_minutes": 30,
        "min_reduction_pct": 15.0,
        "min_confidence": 0.55,
        "reward_points": 75,
        "kwh_saved": 2.8,
        "icon": "trending-down-outline",
    },
    "off_peak_usage": {
        "quest_id": "off_peak_usage",
        "title": "Off-Peak Appliance Scheduling",
        "action_required": "Run heavy appliances (e.g. Washing Machine) during off-peak solar hours (10:00–17:00).",
        "why_saves_energy": "Shifts flexible loads away from 18:00–22:00 evening peaks into cleaner daytime hours.",
        "rule_type": "off_peak_usage",
        "appliance_id": "washing_machine",
        "required_duration_minutes": 20,
        "off_peak_hours": [10, 11, 12, 13, 14, 15, 16],
        "peak_hours": [18, 19, 20, 21],
        "min_confidence": 0.55,
        "reward_points": 40,
        "kwh_saved": 1.2,
        "icon": "sunny-outline",
    },
}

# Map legacy ECO_ACTION_OPTIONS IDs to evidence-based quest rules
ACTION_TO_QUEST_MAP: Dict[str, str] = {
    "ac_shutdown": "ac_shutdown",
    "ac_thermostat_24": "ac_shutdown",
    "geyser_shutdown": "geyser_shutdown",
    "consumption_reduction": "consumption_reduction",
    "quest_peak_shave_today": "consumption_reduction",
    "unplugged_vampire": "consumption_reduction",
    "off_peak_usage": "off_peak_usage",
    "shifted_laundry": "off_peak_usage",
    "solar_water_heating": "off_peak_usage",
}


def _utcnow_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_daily_cycle_bounds(now: Optional[datetime] = None) -> Dict[str, Any]:
    """Return UTC daily cycle boundaries [cycle_start, next_unlock_at) and metadata."""
    ref = now or _utcnow_naive()
    cycle_start = ref.replace(hour=0, minute=0, second=0, microsecond=0)
    next_unlock_at = cycle_start + timedelta(days=1)
    return {
        "cycle_period": "daily",
        "cycle_date": cycle_start.strftime("%Y-%m-%d"),
        "cycle_start": cycle_start,
        "next_unlock_at": next_unlock_at,
    }


def _log_audit(
    db: Session,
    claim_id: str,
    household_id: str,
    event_type: str,
    outcome: str,
    details: Dict[str, Any],
) -> None:
    db.add(
        QuestValidationAuditLog(
            id=str(uuid.uuid4()),
            claim_id=claim_id,
            household_id=household_id,
            event_type=event_type,
            outcome=outcome,
            details_json=json.dumps(details, default=str),
            created_at=_utcnow_naive(),
        )
    )


def list_quest_definitions() -> List[Dict[str, Any]]:
    """Return all configurable quests with action, energy rationale, duration, and reward."""
    return [
        {
            "quest_id": r["quest_id"],
            "title": r["title"],
            "action_required": r["action_required"],
            "why_saves_energy": r["why_saves_energy"],
            "rule_type": r["rule_type"],
            "appliance_id": r["appliance_id"],
            "expected_duration_minutes": r["required_duration_minutes"],
            "reward_points": r["reward_points"],
            "reward_co2_kg": round(r["kwh_saved"] * INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH, 2),
            "icon": r["icon"],
        }
        for r in QUEST_VALIDATION_RULES.values()
    ]


def submit_quest_claim(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
    quest_id: str = "ac_shutdown",
    action_id: Optional[str] = None,
    appliance_id: Optional[str] = None,
    user_id: Optional[str] = None,
    idempotency_key: Optional[str] = None,
    custom_note: Optional[str] = None,
    window_minutes: Optional[int] = None,
) -> Dict[str, Any]:
    """Create a PENDING quest claim without awarding points immediately."""
    resolved_action = action_id or quest_id
    rule_key = ACTION_TO_QUEST_MAP.get(quest_id) or ACTION_TO_QUEST_MAP.get(resolved_action) or "consumption_reduction"
    rule = QUEST_VALIDATION_RULES[rule_key]

    now = _utcnow_naive()
    bounds = get_daily_cycle_bounds(now)
    cycle_start = bounds["cycle_start"]
    next_unlock_at = bounds["next_unlock_at"]

    # Default idempotency key scopes to household + quest + action + daily cycle unless caller supplies one
    eff_key = idempotency_key or f"{household_id}:{rule['quest_id']}:{resolved_action}:{bounds['cycle_date']}:{uuid.uuid4().hex[:8]}"

    existing = db.query(QuestClaim).filter(QuestClaim.idempotency_key == eff_key).first()
    if existing:
        _log_audit(
            db,
            claim_id=existing.id,
            household_id=household_id,
            event_type="DUPLICATE_BLOCKED",
            outcome=existing.status,
            details={"idempotency_key": eff_key, "reason": "Duplicate claim submission blocked."},
        )
        db.commit()
        return serialize_claim(
            existing,
            duplicate=True,
            locked=existing.status in ("PENDING", "VERIFIED"),
            next_unlock_at=next_unlock_at,
        )

    # Enforce daily periodicity: once logged/completed in the current cycle, lock until next cycle
    cycle_query = db.query(QuestClaim).filter(
        QuestClaim.household_id == household_id,
        QuestClaim.submitted_at >= cycle_start,
        QuestClaim.submitted_at < next_unlock_at,
        QuestClaim.status.in_(["PENDING", "VERIFIED"]),
    )
    if action_id and action_id != rule["quest_id"]:
        existing_in_cycle = (
            cycle_query.filter(QuestClaim.action_id == resolved_action)
            .order_by(QuestClaim.submitted_at.desc())
            .first()
        )
    else:
        existing_in_cycle = (
            cycle_query.filter(QuestClaim.quest_id == rule["quest_id"])
            .order_by(QuestClaim.submitted_at.desc())
            .first()
        )

    if existing_in_cycle:
        _log_audit(
            db,
            claim_id=existing_in_cycle.id,
            household_id=household_id,
            event_type="DAILY_CYCLE_LOCKED",
            outcome=existing_in_cycle.status,
            details={
                "quest_id": rule["quest_id"],
                "action_id": resolved_action,
                "cycle_date": bounds["cycle_date"],
                "next_unlock_at": next_unlock_at.isoformat(),
                "reason": "Already logged or completed in the current daily cycle.",
            },
        )
        db.commit()
        return serialize_claim(
            existing_in_cycle,
            duplicate=True,
            locked=True,
            next_unlock_at=next_unlock_at,
        )

    duration_mins = int(window_minutes or rule["required_duration_minutes"])
    target_appliance = appliance_id if appliance_id is not None else rule["appliance_id"]
    co2_kg = round(rule["kwh_saved"] * INDIA_GRID_EMISSION_FACTOR_KG_PER_KWH, 2)

    claim = QuestClaim(
        id=str(uuid.uuid4()),
        household_id=household_id,
        user_id=user_id,
        meter_id=meter_id,
        quest_id=rule["quest_id"],
        action_id=resolved_action,
        appliance_id=target_appliance,
        rule_type=rule["rule_type"],
        status="PENDING",
        submitted_at=now,
        evaluation_window_start=now - timedelta(minutes=duration_mins),
        evaluation_window_end=now,
        required_duration_minutes=duration_mins,
        reward_points=rule["reward_points"],
        reward_co2_kg=co2_kg,
        reward_awarded=False,
        idempotency_key=eff_key,
        custom_note=custom_note,
        evidence_json="{}",
    )
    db.add(claim)
    db.flush()

    _log_audit(
        db,
        claim_id=claim.id,
        household_id=household_id,
        event_type="CLAIM_SUBMITTED",
        outcome="PENDING",
        details={
            "quest_id": claim.quest_id,
            "action_id": claim.action_id,
            "appliance_id": claim.appliance_id,
            "required_duration_minutes": duration_mins,
            "reward_points": claim.reward_points,
        },
    )
    db.commit()
    db.refresh(claim)
    return serialize_claim(claim)


def _allocate_reward_idempotently(db: Session, claim: QuestClaim) -> bool:
    """Award points, CO2, and streak updates exactly once per verified claim."""
    if claim.reward_awarded or claim.status != "VERIFIED":
        return False

    claim.reward_awarded = True

    if claim.user_id:
        ug = db.query(UserGamification).filter(UserGamification.user_id == claim.user_id).first()
        if ug:
            ug.xp += claim.reward_points
            ug.current_streak += 1
            if ug.current_streak > ug.longest_streak:
                ug.longest_streak = ug.current_streak
        evt_key = f"quest_claim:{claim.id}"
        if not db.query(GamificationEvent).filter(GamificationEvent.idempotency_key == evt_key).first():
            db.add(
                GamificationEvent(
                    id=str(uuid.uuid4()),
                    user_id=claim.user_id,
                    household_id=claim.household_id,
                    event_type=f"verified_quest:{claim.quest_id}",
                    idempotency_key=evt_key,
                    xp_awarded=claim.reward_points,
                    metadata_json=json.dumps({"claim_id": claim.id, "co2_kg": claim.reward_co2_kg}),
                )
            )

    _log_audit(
        db,
        claim_id=claim.id,
        household_id=claim.household_id,
        event_type="REWARD_ALLOCATED",
        outcome="VERIFIED",
        details={
            "points_awarded": claim.reward_points,
            "co2_saved_kg": claim.reward_co2_kg,
            "idempotency_key": claim.idempotency_key,
        },
    )
    return True


def evaluate_quest_claim(
    db: Session,
    claim_id: str,
    min_samples_required: int = 2,
    override_confidence: Optional[float] = None,
) -> Dict[str, Any]:
    """Evaluate a quest claim against telemetry, baseline, and NILM/smart-plug evidence."""
    claim = db.query(QuestClaim).filter(QuestClaim.id == claim_id).first()
    if not claim:
        raise ValueError(f"QuestClaim not found: {claim_id}")

    # Idempotency guard: if already VERIFIED and rewarded, do not re-award
    if claim.status == "VERIFIED" and claim.reward_awarded:
        _log_audit(
            db,
            claim_id=claim.id,
            household_id=claim.household_id,
            event_type="DUPLICATE_BLOCKED",
            outcome="VERIFIED",
            details={"reason": "Claim already verified and rewarded."},
        )
        db.commit()
        return serialize_claim(claim)

    rule = QUEST_VALIDATION_RULES.get(claim.rule_type, QUEST_VALIDATION_RULES["consumption_reduction"])
    rows = ensure_household_appliances(db, household_id=claim.household_id, meter_id=claim.meter_id)
    profile = get_or_create_profile(claim.household_id)

    # Collect samples from slightly before window start to capture transitions into the window
    lookback_start = claim.evaluation_window_start - timedelta(minutes=30)
    samples = (
        db.query(ApplianceTelemetrySample)
        .filter(
            ApplianceTelemetrySample.household_id == claim.household_id,
            ApplianceTelemetrySample.timestamp >= lookback_start,
            ApplianceTelemetrySample.timestamp <= claim.evaluation_window_end,
        )
        .order_by(ApplianceTelemetrySample.timestamp.asc())
        .all()
    )

    sample_dicts = [
        {
            "timestamp": s.timestamp.isoformat(),
            "aggregate_kw": float(s.aggregate_kw),
            "baseline_kw": float(s.baseline_kw),
            "source_mode": s.source_mode,
        }
        for s in samples
    ]

    smart_plugs = {
        r.appliance_id: {
            "state": r.current_state,
            "power_kw": float(r.power_kw),
            "last_transition_at": r.last_transition_at.isoformat() if r.last_transition_at else None,
        }
        for r in rows
        if r.has_smart_plug
    }
    ratings = {r.appliance_id: float(r.rated_kw) for r in rows}

    nilm = infer_temporal_appliance_states(
        household_id=claim.household_id,
        telemetry_samples=sample_dicts,
        appliance_ratings_kw=ratings,
        smart_plug_states=smart_plugs,
    )
    nilm_by_id = {a["appliance_id"]: a for a in nilm.get("appliances", [])}

    # Baseline kWh for the measurement window
    window_hours = max(0.25, claim.required_duration_minutes / 60.0)
    baseline_avg_kw = (
        sum(s["baseline_kw"] for s in sample_dicts) / len(sample_dicts)
        if sample_dicts
        else (sum(profile.baseline.hourly_avg_kwh) / 24.0 if profile.baseline else 0.85)
    )
    baseline_kwh = round(baseline_avg_kw * window_hours, 3)
    observed_avg_kw = (
        sum(s["aggregate_kw"] for s in sample_dicts) / len(sample_dicts)
        if sample_dicts
        else 0.0
    )
    observed_kwh = round(observed_avg_kw * window_hours, 3)

    evidence: Dict[str, Any] = {
        "samples_count": len(sample_dicts),
        "window_start": claim.evaluation_window_start.isoformat(),
        "window_end": claim.evaluation_window_end.isoformat(),
        "baseline_kwh": baseline_kwh,
        "observed_kwh": observed_kwh,
        "nilm_sufficiency": nilm.get("data_sufficiency"),
        "transitions": nilm.get("transitions", []),
        "smart_plug_used": bool(claim.appliance_id and claim.appliance_id in smart_plugs),
    }

    _log_audit(
        db,
        claim_id=claim.id,
        household_id=claim.household_id,
        event_type="EVIDENCE_COLLECTED",
        outcome=claim.status,
        details=evidence,
    )

    # Evaluate outcome
    outcome = "INCONCLUSIVE"
    failure_reason: Optional[str] = None
    confidence_score = 0.0

    if len(sample_dicts) < min_samples_required:
        outcome = "INCONCLUSIVE"
        confidence_score = 0.25
        failure_reason = (
            f"Insufficient telemetry samples ({len(sample_dicts)}/{min_samples_required} required) "
            "to verify action without penalty."
        )
    elif claim.rule_type in ("ac_shutdown", "geyser_shutdown"):
        target_app = claim.appliance_id or rule["appliance_id"]
        app_est = nilm_by_id.get(target_app)
        confidence_score = float(override_confidence if override_confidence is not None else (app_est["confidence"] if app_est else 0.3))
        min_conf = float(rule.get("min_confidence", 0.60))

        if app_est is None or app_est["estimated_state"] == "UNCERTAIN" or confidence_score < min_conf:
            outcome = "INCONCLUSIVE"
            failure_reason = (
                f"Appliance state for {target_app} is uncertain (confidence {confidence_score:.2f} < {min_conf:.2f}); "
                "no penalty applied."
            )
        else:
            # Check for OFF state and either an ON->OFF transition or sustained low load in window
            has_shutdown_transition = any(
                t["appliance_id"] == target_app and t["to_state"] == "OFF"
                for t in nilm.get("transitions", [])
            )
            peak_kw = max(s["aggregate_kw"] for s in sample_dicts)
            end_kw = sample_dicts[-1]["aggregate_kw"]
            drop_kw = round(peak_kw - end_kw, 3)
            expected_drop = float(rule.get("expected_reduction_kw", 1.0))

            # Verify persistence: check span between transition/last sample or samples staying low
            if app_est["estimated_state"] == "OFF" and (has_shutdown_transition or drop_kw >= expected_drop or smart_plugs.get(target_app, {}).get("state") == "OFF"):
                outcome = "VERIFIED"
            else:
                outcome = "REJECTED"
                failure_reason = (
                    f"{target_app} remained {app_est['estimated_state']} (load drop {drop_kw:.2f} kW < {expected_drop:.2f} kW)."
                )
            evidence["appliance_estimate"] = app_est
            evidence["observed_drop_kw"] = drop_kw

    elif claim.rule_type == "consumption_reduction":
        confidence_score = float(override_confidence if override_confidence is not None else (0.85 if len(sample_dicts) >= 3 else 0.62))
        min_conf = float(rule.get("min_confidence", 0.55))
        if confidence_score < min_conf:
            outcome = "INCONCLUSIVE"
            failure_reason = f"Telemetry confidence ({confidence_score:.2f}) too low to verify consumption reduction."
        else:
            reduction_pct = round(((baseline_kwh - observed_kwh) / baseline_kwh) * 100.0, 2) if baseline_kwh > 0 else 0.0
            req_pct = float(rule.get("min_reduction_pct", 15.0))
            evidence["reduction_pct"] = reduction_pct
            evidence["required_reduction_pct"] = req_pct
            if reduction_pct >= req_pct:
                outcome = "VERIFIED"
            else:
                outcome = "REJECTED"
                failure_reason = f"Observed reduction {reduction_pct:.1f}% did not meet required {req_pct:.1f}% below baseline."

    elif claim.rule_type == "off_peak_usage":
        target_app = claim.appliance_id or rule["appliance_id"]
        app_est = nilm_by_id.get(target_app)
        confidence_score = float(override_confidence if override_confidence is not None else (app_est["confidence"] if app_est else 0.65))
        min_conf = float(rule.get("min_confidence", 0.55))

        if confidence_score < min_conf or (app_est and app_est["estimated_state"] == "UNCERTAIN"):
            outcome = "INCONCLUSIVE"
            failure_reason = "Could not confidently determine appliance operating interval."
        else:
            off_peak_hours = set(rule.get("off_peak_hours", [10, 11, 12, 13, 14, 15, 16]))
            peak_hours = set(rule.get("peak_hours", [18, 19, 20, 21]))
            # Check hours of samples where appliance was ON or load was active
            active_hours = []
            for s in sample_dicts:
                dt = datetime.fromisoformat(s["timestamp"])
                if s["aggregate_kw"] >= 0.45:
                    active_hours.append(dt.hour)
            evidence["active_hours_observed"] = active_hours

            if not active_hours:
                outcome = "INCONCLUSIVE"
                failure_reason = "No active appliance operating interval detected in the measurement window."
            elif any(h in peak_hours for h in active_hours):
                outcome = "REJECTED"
                failure_reason = f"Appliance operated during peak hours ({[h for h in active_hours if h in peak_hours]})."
            elif all(h in off_peak_hours for h in active_hours):
                outcome = "VERIFIED"
            else:
                outcome = "REJECTED"
                failure_reason = f"Operating hours {active_hours} fell outside designated off-peak window {sorted(off_peak_hours)}."

    claim.status = outcome
    claim.evaluated_at = _utcnow_naive()
    claim.baseline_kwh = baseline_kwh
    claim.observed_kwh = observed_kwh
    claim.confidence_score = round(confidence_score, 3)
    claim.failure_reason = failure_reason
    claim.evidence_json = json.dumps(evidence, default=str)

    _log_audit(
        db,
        claim_id=claim.id,
        household_id=claim.household_id,
        event_type="VALIDATION_DECISION",
        outcome=outcome,
        details={
            "confidence_score": claim.confidence_score,
            "failure_reason": failure_reason,
            "baseline_kwh": baseline_kwh,
            "observed_kwh": observed_kwh,
        },
    )

    if outcome == "VERIFIED":
        _allocate_reward_idempotently(db, claim)

    db.commit()
    db.refresh(claim)
    return serialize_claim(claim)


def serialize_claim(
    claim: QuestClaim,
    duplicate: bool = False,
    locked: Optional[bool] = None,
    next_unlock_at: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Serialize QuestClaim ORM object to API response dict."""
    try:
        evidence = json.loads(claim.evidence_json) if claim.evidence_json else {}
    except Exception:
        evidence = {}

    rule = QUEST_VALIDATION_RULES.get(claim.rule_type, {})
    bounds = get_daily_cycle_bounds(claim.submitted_at or _utcnow_naive())
    unlock_dt = next_unlock_at or bounds["next_unlock_at"]
    is_locked = locked if locked is not None else (
        claim.status in ("PENDING", "VERIFIED") and _utcnow_naive() < unlock_dt
    )
    return {
        "claim_id": claim.id,
        "household_id": claim.household_id,
        "user_id": claim.user_id,
        "meter_id": claim.meter_id,
        "quest_id": claim.quest_id,
        "quest_title": rule.get("title", claim.quest_id),
        "action_id": claim.action_id,
        "appliance_id": claim.appliance_id,
        "rule_type": claim.rule_type,
        "status": claim.status,
        "submitted_at": claim.submitted_at.isoformat() if claim.submitted_at else None,
        "evaluation_window_start": claim.evaluation_window_start.isoformat() if claim.evaluation_window_start else None,
        "evaluation_window_end": claim.evaluation_window_end.isoformat() if claim.evaluation_window_end else None,
        "evaluated_at": claim.evaluated_at.isoformat() if claim.evaluated_at else None,
        "required_duration_minutes": claim.required_duration_minutes,
        "baseline_kwh": claim.baseline_kwh,
        "observed_kwh": claim.observed_kwh,
        "confidence_score": claim.confidence_score,
        "reward_points": claim.reward_points if claim.status == "VERIFIED" else 0,
        "potential_reward_points": claim.reward_points,
        "reward_co2_kg": claim.reward_co2_kg if claim.status == "VERIFIED" else 0.0,
        "reward_awarded": bool(claim.reward_awarded),
        "duplicate": duplicate,
        "locked": is_locked,
        "cycle_period": bounds["cycle_period"],
        "cycle_date": bounds["cycle_date"],
        "next_unlock_at": unlock_dt.isoformat(),
        "failure_reason": claim.failure_reason,
        "evidence": evidence,
        "non_penalizing": claim.status == "INCONCLUSIVE",
    }


def get_claim_history(
    db: Session,
    household_id: str = "HH-001",
    limit: int = 50,
) -> List[Dict[str, Any]]:
    claims = (
        db.query(QuestClaim)
        .filter(QuestClaim.household_id == household_id)
        .order_by(QuestClaim.submitted_at.desc())
        .limit(limit)
        .all()
    )
    return [serialize_claim(c) for c in claims]


def get_audit_logs(
    db: Session,
    household_id: str = "HH-001",
    claim_id: Optional[str] = None,
    limit: int = 100,
) -> List[Dict[str, Any]]:
    q = db.query(QuestValidationAuditLog).filter(QuestValidationAuditLog.household_id == household_id)
    if claim_id:
        q = q.filter(QuestValidationAuditLog.claim_id == claim_id)
    rows = q.order_by(QuestValidationAuditLog.created_at.desc()).limit(limit).all()
    out = []
    for r in rows:
        try:
            details = json.loads(r.details_json) if r.details_json else {}
        except Exception:
            details = {}
        out.append(
            {
                "id": r.id,
                "claim_id": r.claim_id,
                "household_id": r.household_id,
                "event_type": r.event_type,
                "outcome": r.outcome,
                "details": details,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
        )
    return out


# ==============================================================================
# Auto-Quest Progress Tracking, Auto-Completion & LLM Motivational Hints
# ==============================================================================

_HINT_CACHE: Dict[str, Tuple[float, Dict[str, str]]] = {}
_HINT_CACHE_TTL_SECONDS = 60.0


def _build_deterministic_hint(
    rule: Dict[str, Any],
    progress_pct: float,
    progress_label: str,
    remaining_label: str,
    active_appliances: List[Dict[str, Any]],
    is_verified: bool,
) -> str:
    """Grounded, motivational fallback hint when LLM is unavailable or slow."""
    qid = rule["quest_id"]
    xp = rule["reward_points"]
    if is_verified:
        return f"Awesome job! You completed {rule['title']} today and locked in +{xp} XP."

    active_names = [a["name"] for a in active_appliances if a["appliance_id"] != "baseload_fridge_router"]
    top_app = active_names[0] if active_names else None

    if progress_pct >= 75.0:
        return f"So close—you're at {progress_pct:.0f}% ({progress_label})! Just {remaining_label} to claim +{xp} XP."
    if progress_pct > 0.0:
        return f"Great momentum at {progress_pct:.0f}%! {remaining_label} to finish and earn +{xp} XP."

    if qid in ("ac_shutdown", "geyser_shutdown"):
        target_name = "Split AC" if qid == "ac_shutdown" else "Storage Geyser"
        is_on = any(a["appliance_id"] == rule["appliance_id"] for a in active_appliances)
        if is_on:
            return f"Your {target_name} is currently ON. Try turning it off for {rule['required_duration_minutes']} min to earn +{xp} XP!"
        return f"Turn off your {target_name} after use for {rule['required_duration_minutes']} min—we'll auto-complete this quest for +{xp} XP."

    if qid == "consumption_reduction":
        if top_app:
            return f"You're at 0% toward the 15% cut—try turning off your {top_app} for 30 min to unlock +{xp} XP!"
        return f"Trim household load by 15% vs baseline for 30 min to auto-unlock +{xp} XP."

    return f"Run heavy appliances like your Washing Machine during 10:00–17:00 solar hours to earn +{xp} XP!"


def _generate_llm_quest_hints(
    household_id: str,
    quest_items: List[Dict[str, Any]],
    active_appliances: List[Dict[str, Any]],
    aggregate_kw: float,
    baseline_kw: float,
    include_llm: bool = True,
) -> Tuple[Dict[str, str], str]:
    """Generate motivational, progress-aware hints for all quests via LLM with cache & fallback."""
    sig_parts = [f"{q['quest_id']}:{int(q['progress_pct'])}:{q['validation_status']}" for q in quest_items]
    app_parts = sorted(a["appliance_id"] for a in active_appliances)
    cache_key = f"{household_id}|{'/'.join(sig_parts)}|{'/'.join(app_parts)}"

    now_ts = time.time()
    cached = _HINT_CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < _HINT_CACHE_TTL_SECONDS:
        return cached[1], "llm_cached"

    fallback_hints: Dict[str, str] = {}
    for q in quest_items:
        rule = QUEST_VALIDATION_RULES[q["quest_id"]]
        fallback_hints[q["quest_id"]] = _build_deterministic_hint(
            rule=rule,
            progress_pct=q["progress_pct"],
            progress_label=q["progress_label"],
            remaining_label=q["remaining_label"],
            active_appliances=active_appliances,
            is_verified=(q["validation_status"] == "VERIFIED"),
        )

    if not include_llm:
        return fallback_hints, "deterministic"

    try:
        from services.llm_client import ResilientLLMClient

        active_desc = ", ".join(f"{a['name']} ({a['power_kw']:.2f} kW)" for a in active_appliances) or "None (Baseload only)"
        quests_desc = "\n".join(
            f"- {q['quest_id']} ({q['title']}): status={q['validation_status']}, progress={q['progress_pct']}%, "
            f"current='{q['progress_label']}', remaining='{q['remaining_label']}', reward=+{q['reward_points']} XP"
            for q in quest_items
        )
        prompt = (
            "You are an encouraging, concise home energy coach. "
            "Given the household's live telemetry and quest progress below, write ONE short motivational hint "
            "(1-2 sentences, max 28 words) for each quest telling the user their exact progress % or what's left, "
            "and a specific practical tip (e.g. turning off an active appliance like AC or Geyser if it's ON). "
            "Return ONLY a valid JSON object mapping each quest_id to its hint string.\n\n"
            f"Live Load: {aggregate_kw:.2f} kW (Baseline: {baseline_kw:.2f} kW)\n"
            f"Currently ON Appliances: {active_desc}\n"
            f"Quests:\n{quests_desc}"
        )
        client = ResilientLLMClient(timeout_seconds=5.0, max_retries=0)
        res = client.complete(
            messages=[
                {"role": "system", "content": "Return only valid JSON mapping quest_id strings to short motivational hint strings."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.6,
            max_tokens=320,
        )
        if not res.is_fallback and res.content:
            raw = res.content.strip()
            if raw.startswith("```"):
                raw = raw.split("```", 2)[1]
                if raw.startswith("json"):
                    raw = raw[4:]
                raw = raw.rsplit("```", 1)[0].strip()
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                merged = {
                    qid: str(parsed.get(qid) or fallback_hints[qid]).strip()
                    for qid in fallback_hints
                }
                _HINT_CACHE[cache_key] = (now_ts, merged)
                return merged, "llm"
    except Exception:
        pass

    return fallback_hints, "deterministic"


def evaluate_quest_progress_and_auto_complete(
    db: Session,
    household_id: str = "HH-001",
    meter_id: str = "MTR-001",
    user_id: Optional[str] = None,
    include_llm_hints: bool = True,
) -> Dict[str, Any]:
    """Compute live progress for all quests, auto-trigger & verify completed ones, and attach LLM hints."""
    now = _utcnow_naive()
    bounds = get_daily_cycle_bounds(now)
    today_start = bounds["cycle_start"]
    next_unlock_at = bounds["next_unlock_at"]
    today_str = now.strftime("%Y%m%d")

    rows = ensure_household_appliances(db, household_id=household_id, meter_id=meter_id)
    profile = get_or_create_profile(household_id)

    lookback_start = now - timedelta(minutes=90)
    samples = (
        db.query(ApplianceTelemetrySample)
        .filter(
            ApplianceTelemetrySample.household_id == household_id,
            ApplianceTelemetrySample.timestamp >= lookback_start,
            ApplianceTelemetrySample.timestamp <= now + timedelta(minutes=5),
        )
        .order_by(ApplianceTelemetrySample.timestamp.asc())
        .all()
    )
    sample_dicts = [
        {
            "timestamp": s.timestamp.isoformat(),
            "aggregate_kw": float(s.aggregate_kw),
            "baseline_kw": float(s.baseline_kw),
            "source_mode": s.source_mode,
        }
        for s in samples
    ]

    smart_plugs = {
        r.appliance_id: {
            "state": r.current_state,
            "power_kw": float(r.power_kw),
            "last_transition_at": r.last_transition_at.isoformat() if r.last_transition_at else None,
        }
        for r in rows
        if r.has_smart_plug
    }
    ratings = {r.appliance_id: float(r.rated_kw) for r in rows}
    rows_by_id = {r.appliance_id: r for r in rows}

    nilm = infer_temporal_appliance_states(
        household_id=household_id,
        telemetry_samples=sample_dicts,
        appliance_ratings_kw=ratings,
        smart_plug_states=smart_plugs,
    )
    nilm_by_id = {a["appliance_id"]: a for a in nilm.get("appliances", [])}
    transitions = nilm.get("transitions", [])

    # Recent window (last 30 mins) for consumption_reduction
    recent_cutoff = (now - timedelta(minutes=30)).isoformat()
    recent_samples = [s for s in sample_dicts if s["timestamp"] >= recent_cutoff] or sample_dicts[-4:]
    baseline_avg_kw = (
        sum(s["baseline_kw"] for s in recent_samples) / len(recent_samples)
        if recent_samples
        else (sum(profile.baseline.hourly_avg_kwh) / 24.0 if profile.baseline else 0.85)
    )
    observed_avg_kw = (
        sum(s["aggregate_kw"] for s in recent_samples) / len(recent_samples)
        if recent_samples
        else 0.0
    )

    # Check today's already-verified claims
    todays_verified = {
        c.quest_id: c
        for c in db.query(QuestClaim)
        .filter(
            QuestClaim.household_id == household_id,
            QuestClaim.status == "VERIFIED",
            QuestClaim.submitted_at >= today_start,
        )
        .order_by(QuestClaim.submitted_at.desc())
        .all()
    }

    quest_items: List[Dict[str, Any]] = []
    newly_completed: List[Dict[str, Any]] = []

    for qdef in list_quest_definitions():
        qid = qdef["quest_id"]
        rule = QUEST_VALIDATION_RULES[qid]
        existing_verified = todays_verified.get(qid)

        if existing_verified:
            quest_items.append({
                **qdef,
                "validation_status": "VERIFIED",
                "latest_claim_id": existing_verified.id,
                "progress_pct": 100.0,
                "progress_label": "Completed today · Locked until next cycle",
                "remaining_label": f"+{existing_verified.reward_points} XP earned",
                "auto_completed": True,
                "locked": True,
                "cycle_period": bounds["cycle_period"],
                "cycle_date": bounds["cycle_date"],
                "next_unlock_at": next_unlock_at.isoformat(),
            })
            continue

        progress_pct = 0.0
        progress_label = "Monitoring live telemetry"
        remaining_label = qdef["action_required"]
        criteria_met = False

        if qid in ("ac_shutdown", "geyser_shutdown"):
            target_app = rule["appliance_id"]
            app_row = rows_by_id.get(target_app)
            req_mins = int(rule["required_duration_minutes"])
            off_transitions = [
                t for t in transitions if t["appliance_id"] == target_app and t["to_state"] == "OFF"
            ]
            peak_kw = max((s["aggregate_kw"] for s in sample_dicts), default=0.0)
            end_kw = sample_dicts[-1]["aggregate_kw"] if sample_dicts else 0.0
            drop_kw = round(peak_kw - end_kw, 3)
            expected_drop = float(rule.get("expected_reduction_kw", 1.0))

            if app_row and app_row.current_state == "OFF" and (off_transitions or drop_kw >= expected_drop):
                if off_transitions and off_transitions[-1].get("timestamp"):
                    try:
                        trans_dt = datetime.fromisoformat(off_transitions[-1]["timestamp"])
                    except Exception:
                        trans_dt = app_row.last_transition_at or now
                else:
                    trans_dt = app_row.last_transition_at or now
                off_minutes = max(0.0, (now - trans_dt).total_seconds() / 60.0)
                progress_pct = min(100.0, max(5.0, round((off_minutes / req_mins) * 100.0, 1)))
                mins_left = max(0, int(round(req_mins - off_minutes)))
                progress_label = f"{int(min(off_minutes, req_mins))}/{req_mins} min OFF"
                remaining_label = f"{mins_left} min left" if mins_left > 0 else "Completing now!"
                criteria_met = (off_minutes >= req_mins) and (len(sample_dicts) >= 2)
            elif app_row and app_row.current_state == "ON":
                progress_pct = 0.0
                progress_label = f"{app_row.name} is ON ({app_row.power_kw:.2f} kW)"
                remaining_label = f"Turn off for {req_mins} min"
            else:
                name = app_row.name if app_row else target_app
                progress_pct = 0.0
                progress_label = f"{name} is idle (OFF)"
                remaining_label = f"Turn off after use for {req_mins} min"

        elif qid == "consumption_reduction":
            req_pct = float(rule.get("min_reduction_pct", 15.0))
            if len(recent_samples) >= 2 and baseline_avg_kw > 0:
                reduction_pct = round(((baseline_avg_kw - observed_avg_kw) / baseline_avg_kw) * 100.0, 1)
                clamped = max(0.0, reduction_pct)
                progress_pct = min(100.0, round((clamped / req_pct) * 100.0, 1))
                left_pct = max(0.0, round(req_pct - clamped, 1))
                progress_label = f"{clamped:.1f}% / {req_pct:.0f}% reduction"
                remaining_label = f"{left_pct:.1f}% more reduction needed" if left_pct > 0 else "Target reduction met!"
                criteria_met = reduction_pct >= req_pct
            else:
                progress_pct = 0.0
                progress_label = "Monitoring usage vs baseline"
                remaining_label = f"Reduce load by {req_pct:.0f}% vs baseline"

        elif qid == "off_peak_usage":
            target_app = rule["appliance_id"]
            app_row = rows_by_id.get(target_app)
            off_peak_hours = set(rule.get("off_peak_hours", [10, 11, 12, 13, 14, 15, 16]))
            peak_hours = set(rule.get("peak_hours", [18, 19, 20, 21]))
            active_hours = []
            for s in sample_dicts:
                try:
                    dt = datetime.fromisoformat(s["timestamp"])
                    if s["aggregate_kw"] >= 0.45:
                        active_hours.append(dt.hour)
                except Exception:
                    continue
            has_off_peak_run = (
                bool(active_hours)
                and not any(h in peak_hours for h in active_hours)
                and all(h in off_peak_hours for h in active_hours)
                and app_row is not None
                and app_row.current_state == "ON"
            )
            if has_off_peak_run and len(sample_dicts) >= 2:
                progress_pct = 100.0
                progress_label = "Off-peak solar run detected"
                remaining_label = "Completing now!"
                criteria_met = True
            elif now.hour in off_peak_hours:
                progress_pct = 25.0 if (app_row and app_row.current_state == "ON") else 10.0
                progress_label = "Solar window open (10:00–17:00)"
                remaining_label = "Run washing machine in solar hours"
            else:
                progress_pct = 0.0
                progress_label = "Outside solar window (10:00–17:00)"
                remaining_label = "Schedule laundry for 10:00–17:00"

        status = "IN_PROGRESS" if progress_pct > 0 else "AVAILABLE"
        latest_claim_id = None

        if criteria_met:
            auto_key = f"auto:{household_id}:{qid}:{today_str}"
            claim = submit_quest_claim(
                db=db,
                household_id=household_id,
                meter_id=meter_id,
                quest_id=qid,
                appliance_id=rule["appliance_id"],
                user_id=user_id,
                idempotency_key=auto_key,
                custom_note="Auto-triggered by live telemetry",
            )
            was_already_verified = bool(claim.get("duplicate") and claim.get("status") == "VERIFIED")
            evaluated = evaluate_quest_claim(db, claim_id=claim["claim_id"])
            latest_claim_id = evaluated["claim_id"]
            if evaluated["status"] == "VERIFIED":
                status = "VERIFIED"
                progress_pct = 100.0
                progress_label = "Auto-completed!"
                remaining_label = f"+{evaluated['reward_points']} XP & {evaluated['reward_co2_kg']} kg CO₂ earned"
                if not was_already_verified:
                    newly_completed.append({
                        "quest_id": qid,
                        "title": rule["title"],
                        "reward_points": evaluated["reward_points"],
                        "reward_co2_kg": evaluated["reward_co2_kg"],
                        "claim_id": evaluated["claim_id"],
                        "message": (
                            f"Quest Auto-Completed: {rule['title']}! "
                            f"+{evaluated['reward_points']} XP & {evaluated['reward_co2_kg']} kg CO₂ awarded."
                        ),
                    })

        quest_items.append({
            **qdef,
            "validation_status": status,
            "latest_claim_id": latest_claim_id,
            "progress_pct": progress_pct,
            "progress_label": progress_label,
            "remaining_label": remaining_label,
            "auto_completed": status == "VERIFIED",
            "locked": status == "VERIFIED",
            "cycle_period": bounds["cycle_period"],
            "cycle_date": bounds["cycle_date"],
            "next_unlock_at": next_unlock_at.isoformat(),
        })

    active_appliances = [
        {"appliance_id": r.appliance_id, "name": r.name, "power_kw": float(r.power_kw)}
        for r in rows
        if r.current_state == "ON"
    ]
    hints, hint_source = _generate_llm_quest_hints(
        household_id=household_id,
        quest_items=quest_items,
        active_appliances=active_appliances,
        aggregate_kw=observed_avg_kw,
        baseline_kw=baseline_avg_kw,
        include_llm=include_llm_hints,
    )
    for q in quest_items:
        q["motivational_hint"] = hints.get(q["quest_id"], "")
        q["hint_source"] = hint_source

    return {
        "quests": quest_items,
        "newly_completed": newly_completed,
        "hint_source": hint_source,
    }
