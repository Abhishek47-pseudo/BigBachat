"""Sprint 4 & 5 backend tests: Energy Journey XP/idempotency, Recommendation evaluation, and Coach isolation."""

from __future__ import annotations


def _login(client, email: str, name: str = "Journey User"):
    client.post(
        "/api/auth/register",
        json={"full_name": name, "email": email, "password": "StrongPassword123!"},
    )
    res = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123!"})
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_energy_journey_xp_idempotency_and_achievements(client):
    h = _login(client, "journey@example.com")

    # Initial journey state
    j0 = client.get("/api/gamification/journey", headers=h)
    assert j0.status_code == 200
    assert j0.json()["xp"] == 0
    assert j0.json()["level"] == "Energy Explorer"
    assert len(j0.json()["weekly_calendar"]) == 7

    # Daily check-in awards 10 XP and locks for the daily cycle
    c1 = client.post("/api/gamification/journey/event", json={"event_type": "daily_checkin"}, headers=h)
    assert c1.status_code == 200
    assert c1.json()["duplicate"] is False
    assert c1.json()["xp_awarded"] == 10
    assert c1.json()["journey"]["current_streak"] == 1
    assert c1.json()["journey"]["checked_in_today"] is True
    assert c1.json()["journey"]["daily_checkin_locked"] is True
    assert c1.json()["journey"]["cycle_period"] == "daily"
    assert c1.json()["journey"]["next_unlock_at"]

    # Duplicate daily check-in is idempotent (0 XP)
    c2 = client.post("/api/gamification/journey/event", json={"event_type": "daily_checkin"}, headers=h)
    assert c2.status_code == 200
    assert c2.json()["duplicate"] is True
    assert c2.json()["xp_awarded"] == 0

    # Weekly report awards 20 XP + Bill Detective achievement
    w1 = client.post("/api/gamification/journey/event", json={"event_type": "weekly_report"}, headers=h)
    assert w1.status_code == 200
    assert w1.json()["xp_awarded"] == 20
    assert "bill_detective" in w1.json()["newly_unlocked_achievements"]

    # Verified optimisation awards 40 XP + Peak Controller achievement
    o1 = client.post("/api/gamification/journey/event", json={"event_type": "verified_optimisation"}, headers=h)
    assert o1.status_code == 200
    assert o1.json()["xp_awarded"] == 40
    assert "peak_controller" in o1.json()["newly_unlocked_achievements"]

    # Monthly goal awards 100 XP -> total 170 XP -> Smart Saver
    m1 = client.post("/api/gamification/journey/event", json={"event_type": "monthly_goal"}, headers=h)
    assert m1.status_code == 200
    assert m1.json()["journey"]["xp"] == 170
    assert m1.json()["journey"]["level"] == "Smart Saver"

    # Unsafe essential reduction is rejected
    unsafe = client.post(
        "/api/gamification/journey/event",
        json={"event_type": "challenge_complete", "metadata": {"unsafe_essential_reduction": True}},
        headers=h,
    )
    assert unsafe.status_code == 400


def test_recommendation_evaluation_and_coach_isolation(client):
    h_a = _login(client, "coach_a@example.com", "Coach A")
    h_b = _login(client, "coach_b@example.com", "Coach B")

    hh_a = client.post("/api/households", json={"name": "A Home"}, headers=h_a).json()["id"]

    # Record accepted & completed recommendation with separate estimated vs verified savings
    act = client.post(
        f"/api/personalisation/recommendations/{hh_a}/action",
        json={
            "recommendation_id": "rec-ac-24c",
            "title": "Set AC to 24°C",
            "status": "completed",
            "estimated_savings_inr": 420.0,
            "estimated_savings_kwh": 60.0,
            "observed_savings_inr": 385.0,
            "observed_savings_kwh": 55.0,
        },
        headers=h_a,
    )
    assert act.status_code == 200
    assert act.json()["estimated_savings_inr"] == 420.0
    assert act.json()["verified_observed_savings_inr"] == 385.0

    hist = client.get(f"/api/personalisation/recommendations/{hh_a}/history", headers=h_a)
    assert hist.status_code == 200
    assert hist.json()["total_estimated_savings_inr"] == 420.0
    assert hist.json()["total_verified_savings_inr"] == 385.0

    # User B cannot access User A's recommendation history or coach briefing
    assert client.get(f"/api/personalisation/recommendations/{hh_a}/history", headers=h_b).status_code == 403
    assert client.get(f"/api/coach/briefing?household_id={hh_a}", headers=h_b).status_code == 403

    # User A can get their own coach briefing
    briefing = client.get(f"/api/coach/briefing?household_id={hh_a}", headers=h_a)
    assert briefing.status_code == 200
    assert briefing.json()["household_name"] == "A Home"
    assert len(briefing.json()["cards"]) == 3
    assert len(briefing.json()["citations"]) >= 1
