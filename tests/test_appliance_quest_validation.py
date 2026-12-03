"""Acceptance Criteria Test Suite: Intelligent Appliance Detection & Evidence-Based Quest Validation."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient

from main import app
from database import SessionLocal, ApplianceDeviceState, ApplianceTelemetrySample, QuestClaim, QuestValidationAuditLog
from services.appliance_state_service import toggle_appliance_state, generate_synthetic_telemetry
from services.quest_validation_service import submit_quest_claim, evaluate_quest_claim


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def hh_id():
    return f"HH-QA-{uuid.uuid4().hex[:8]}"


def test_dual_mode_shared_engine_and_nilm_transitions(client, hh_id):
    # 1. Normal Mode automatically estimates appliance states
    res_norm = client.get(f"/api/appliances/state?household_id={hh_id}&mode=normal")
    assert res_norm.status_code == 200
    data_norm = res_norm.json()
    assert data_norm["mode"] == "normal"
    assert len(data_norm["appliances"]) >= 4

    # 2. Developer Mode manually switches Split AC ON -> influences generated telemetry
    res_on = client.post(
        "/api/appliances/dev/toggle",
        json={"household_id": hh_id, "appliance_id": "air_conditioner", "target_state": "ON"},
    )
    assert res_on.status_code == 200
    assert res_on.json()["current_state"] == "ON"
    assert res_on.json()["aggregate_kw"] >= 1.45

    # 3. Developer Mode switches Split AC OFF -> NILM detects ON->OFF transition
    res_off = client.post(
        "/api/appliances/dev/toggle",
        json={"household_id": hh_id, "appliance_id": "air_conditioner", "target_state": "OFF"},
    )
    assert res_off.status_code == 200
    assert res_off.json()["aggregate_kw"] < 0.5

    nilm_res = client.get(f"/api/appliances/nilm/temporal?household_id={hh_id}")
    assert nilm_res.status_code == 200
    nilm_data = nilm_res.json()
    transitions = nilm_data["transitions"]
    assert any(t["appliance_id"] == "air_conditioner" and t["to_state"] == "OFF" for t in transitions)


def test_smart_plug_priority_observed_over_inferred(client, hh_id):
    # Configure smart plug on water_heater
    cfg_res = client.post(
        "/api/appliances/dev/configure",
        json={"household_id": hh_id, "appliance_id": "water_heater", "has_smart_plug": True},
    )
    assert cfg_res.status_code == 200
    assert cfg_res.json()["data_source"] == "observed"

    state_res = client.get(f"/api/appliances/state?household_id={hh_id}&mode=normal")
    assert state_res.status_code == 200
    wh = next(a for a in state_res.json()["appliances"] if a["appliance_id"] == "water_heater")
    assert wh["data_source"] == "observed"
    assert wh["confidence"] >= 0.95


def test_log_action_never_instant_awards_and_verifies_idempotently(client, hh_id):
    # Baseline gamification points before any verified quest
    dash_before = client.get(f"/api/gamification/dashboard?household_id={hh_id}").json()
    pts_before = dash_before["userProfile"]["totalEcoPoints"]
    streak_before = dash_before["userProfile"]["currentStreakDays"]

    # 5 & 6. /log-action creates PENDING claim and awards 0 points immediately
    log_res = client.post(
        "/api/gamification/log-action",
        json={
            "meterId": "MTR-001",
            "householdId": hh_id,
            "actionId": "ac_thermostat_24",
            "idempotencyKey": f"idem-{hh_id}-1",
        },
    )
    assert log_res.status_code == 200
    log_data = log_res.json()
    assert log_data["status"] == "PENDING"
    assert log_data["pointsAwarded"] == 0
    assert log_data["streakIncremented"] is False
    claim_id = log_data["claimId"]

    # Duplicate submission with same idempotencyKey is blocked
    dup_res = client.post(
        "/api/gamification/log-action",
        json={
            "meterId": "MTR-001",
            "householdId": hh_id,
            "actionId": "ac_thermostat_24",
            "idempotencyKey": f"idem-{hh_id}-1",
        },
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["duplicate"] is True

    # Points & streak unchanged while PENDING
    dash_pending = client.get(f"/api/gamification/dashboard?household_id={hh_id}").json()
    assert dash_pending["userProfile"]["totalEcoPoints"] == pts_before
    assert dash_pending["userProfile"]["currentStreakDays"] == streak_before

    # Simulate AC ON -> OFF evidence within the claim window
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        toggle_appliance_state(db, hh_id, "air_conditioner", "ON", "MTR-001", timestamp=now - timedelta(minutes=10))
        toggle_appliance_state(db, hh_id, "air_conditioner", "OFF", "MTR-001", timestamp=now - timedelta(minutes=2))
    finally:
        db.close()

    # Evaluate claim -> VERIFIED
    eval_res = client.post(f"/api/gamification/claims/{claim_id}/evaluate")
    assert eval_res.status_code == 200
    eval_data = eval_res.json()
    assert eval_data["status"] == "VERIFIED"
    assert eval_data["reward_awarded"] is True
    assert eval_data["reward_points"] > 0

    # Re-evaluating the same claim is idempotent (rewards awarded exactly once)
    eval_again = client.post(f"/api/gamification/claims/{claim_id}/evaluate")
    assert eval_again.status_code == 200
    dash_after = client.get(f"/api/gamification/dashboard?household_id={hh_id}").json()
    assert dash_after["userProfile"]["totalEcoPoints"] == pts_before + eval_data["reward_points"]
    assert dash_after["userProfile"]["currentStreakDays"] == streak_before + 1

    # 11. Audit logs recorded full lifecycle
    audit_res = client.get(f"/api/gamification/audit-logs?household_id={hh_id}&claim_id={claim_id}")
    assert audit_res.status_code == 200
    events = [l["event_type"] for l in audit_res.json()["logs"]]
    assert "CLAIM_SUBMITTED" in events
    assert "VALIDATION_DECISION" in events
    assert "REWARD_ALLOCATED" in events


def test_rejected_and_inconclusive_quest_scenarios(client, hh_id):
    # 8. Invalid claim (REJECTED) does not receive rewards
    rej = client.post(
        "/api/appliances/dev/simulate-quest",
        json={"household_id": hh_id, "quest_id": "geyser_shutdown", "scenario": "rejected"},
    )
    assert rej.status_code == 200
    rej_claim = rej.json()["claim"]
    assert rej_claim["status"] == "REJECTED"
    assert rej_claim["reward_points"] == 0
    assert rej_claim["reward_awarded"] is False

    # 9. Insufficient/low-confidence evidence produces INCONCLUSIVE without penalty
    inc = client.post(
        "/api/appliances/dev/simulate-quest",
        json={
            "household_id": hh_id,
            "quest_id": "ac_shutdown",
            "scenario": "inconclusive",
            "override_confidence": 0.30,
        },
    )
    assert inc.status_code == 200
    inc_claim = inc.json()["claim"]
    assert inc_claim["status"] == "INCONCLUSIVE"
    assert inc_claim["non_penalizing"] is True
    assert inc_claim["reward_points"] == 0
    assert inc_claim["reward_awarded"] is False


def test_auto_quest_progress_and_auto_completion(client, hh_id):
    # Initial dashboard has no completed quests and baseline points
    dash0 = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false")
    assert dash0.status_code == 200
    d0 = dash0.json()
    pts_before = d0["userProfile"]["totalEcoPoints"]
    assert d0["newlyCompletedQuests"] == []

    # Simulate AC ON 45m ago, OFF 15m ago -> IN_PROGRESS (~50%), NOT yet auto-completed
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        toggle_appliance_state(db, hh_id, "air_conditioner", "ON", "MTR-001", timestamp=now - timedelta(minutes=45))
        toggle_appliance_state(db, hh_id, "air_conditioner", "OFF", "MTR-001", timestamp=now - timedelta(minutes=15))
    finally:
        db.close()

    prog1 = client.get(f"/api/gamification/quests/progress?household_id={hh_id}&include_llm_hints=false").json()
    ac_q1 = next(q for q in prog1["quests"] if q["quest_id"] == "ac_shutdown")
    assert ac_q1["validation_status"] == "IN_PROGRESS"
    assert 40.0 <= ac_q1["progress_pct"] <= 60.0
    assert ac_q1["motivational_hint"]

    # Now simulate >= 15% consumption reduction over recent samples -> consumption_reduction auto-completes!
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        generate_synthetic_telemetry(db, hh_id, "MTR-001", aggregate_kw=0.30, baseline_kw=1.20, timestamp=now - timedelta(minutes=10))
        generate_synthetic_telemetry(db, hh_id, "MTR-001", aggregate_kw=0.28, baseline_kw=1.20, timestamp=now - timedelta(minutes=2))
    finally:
        db.close()

    dash1 = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false").json()
    newly = dash1["newlyCompletedQuests"]
    cr_q = next(q for q in dash1["quests"] if q["quest_id"] == "consumption_reduction")
    assert any(n["quest_id"] == "consumption_reduction" for n in newly), (
        f"prog1_newly={prog1['newly_completed']} dash1_newly={newly} cr_q={cr_q}"
    )
    assert cr_q["validation_status"] == "VERIFIED"
    assert cr_q["progress_pct"] == 100.0
    assert dash1["userProfile"]["totalEcoPoints"] >= pts_before + cr_q["reward_points"]

    # Subsequent dashboard poll must be idempotent (no duplicate newlyCompletedQuests or double XP)
    pts_after_first = dash1["userProfile"]["totalEcoPoints"]
    dash2 = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false").json()
    assert dash2["newlyCompletedQuests"] == []
    assert dash2["userProfile"]["totalEcoPoints"] == pts_after_first


def test_llm_motivational_hints_and_fallback(client, hh_id, monkeypatch):
    from services import llm_client as llm_mod
    from services import quest_validation_service as qvs

    qvs._HINT_CACHE.clear()

    class FakeResult:
        is_fallback = False
        content = '{"ac_shutdown": "You are 0% in—turn off your Split AC for 30 min to earn +60 XP!"}'

    monkeypatch.setattr(llm_mod.ResilientLLMClient, "complete", lambda *a, **kw: FakeResult())

    res = client.get(f"/api/gamification/quests/progress?household_id={hh_id}&include_llm_hints=true")
    assert res.status_code == 200
    data = res.json()
    assert data["hint_source"] == "llm"
    ac_q = next(q for q in data["quests"] if q["quest_id"] == "ac_shutdown")
    assert "Split AC" in ac_q["motivational_hint"]


def test_daily_action_periodic_logging_locking_and_next_cycle_unlock(client, hh_id):
    # 1. Initially all daily actionOptions are unlocked
    dash0 = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false").json()
    laundry0 = next(a for a in dash0["actionOptions"] if a["id"] == "shifted_laundry")
    assert laundry0["cyclePeriod"] == "daily"
    assert laundry0["locked"] is False
    assert laundry0["status"] == "AVAILABLE"

    # 2. Log shifted_laundry once (without idempotencyKey) -> PENDING & locked for today
    log1 = client.post(
        "/api/gamification/log-action",
        json={"meterId": "MTR-001", "householdId": hh_id, "actionId": "shifted_laundry"},
    )
    assert log1.status_code == 200
    d1 = log1.json()
    assert d1["status"] == "PENDING"
    assert d1["duplicate"] is False
    assert d1["locked"] is True
    assert d1["cyclePeriod"] == "daily"
    assert d1["nextUnlockAt"]
    first_claim_id = d1["claimId"]

    # Dashboard reflects locked state for shifted_laundry while other actions remain unlocked
    dash1 = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false").json()
    laundry1 = next(a for a in dash1["actionOptions"] if a["id"] == "shifted_laundry")
    ac1 = next(a for a in dash1["actionOptions"] if a["id"] == "ac_thermostat_24")
    assert laundry1["locked"] is True
    assert laundry1["status"] == "PENDING"
    assert ac1["locked"] is False

    # 3. Attempting to log shifted_laundry again in the same daily cycle is blocked & locked
    log2 = client.post(
        "/api/gamification/log-action",
        json={"meterId": "MTR-001", "householdId": hh_id, "actionId": "shifted_laundry"},
    )
    assert log2.status_code == 200
    d2 = log2.json()
    assert d2["duplicate"] is True
    assert d2["locked"] is True
    assert d2["claimId"] == first_claim_id

    audit_res = client.get(f"/api/gamification/audit-logs?household_id={hh_id}&claim_id={first_claim_id}")
    assert audit_res.status_code == 200
    assert any(l["event_type"] == "DAILY_CYCLE_LOCKED" for l in audit_res.json()["logs"])

    # 4. Simulate next cycle by moving the existing claim to yesterday -> unlocks for today
    db = SessionLocal()
    try:
        claim_row = db.query(QuestClaim).filter(QuestClaim.id == first_claim_id).first()
        assert claim_row is not None
        claim_row.submitted_at = claim_row.submitted_at - timedelta(days=1)
        db.commit()
    finally:
        db.close()

    dash_next = client.get(f"/api/gamification/dashboard?household_id={hh_id}&include_llm_hints=false").json()
    laundry_next = next(a for a in dash_next["actionOptions"] if a["id"] == "shifted_laundry")
    assert laundry_next["locked"] is False
    assert laundry_next["status"] == "AVAILABLE"

    log3 = client.post(
        "/api/gamification/log-action",
        json={"meterId": "MTR-001", "householdId": hh_id, "actionId": "shifted_laundry"},
    )
    assert log3.status_code == 200
    d3 = log3.json()
    assert d3["duplicate"] is False
    assert d3["locked"] is True
    assert d3["claimId"] != first_claim_id
