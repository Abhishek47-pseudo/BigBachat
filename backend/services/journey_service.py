"""Persistent Duolingo-inspired Energy Journey: XP, streaks, levels, challenges, and achievements."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from database import GamificationEvent, User, UserAchievement, UserGamification

XP_RULES: Dict[str, int] = {
    "daily_checkin": 10,
    "weekly_report": 20,
    "challenge_complete": 30,
    "anomaly_investigate": 15,
    "verified_optimisation": 40,
    "monthly_goal": 100,
}

LEVEL_TIERS = [
    (0, "Energy Explorer"),
    (100, "Smart Saver"),
    (300, "Efficiency Champion"),
    (600, "Energy Guardian"),
    (1000, "Green Innovator"),
]

ACHIEVEMENTS_CATALOG = [
    {
        "id": "first_week",
        "title": "First Week",
        "description": "Completed a 7-day energy check-in streak.",
        "icon": "calendar",
    },
    {
        "id": "bill_detective",
        "title": "Bill Detective",
        "description": "Reviewed your weekly energy & billing report.",
        "icon": "receipt",
    },
    {
        "id": "peak_controller",
        "title": "Peak Controller",
        "description": "Completed a verified load-shifting or optimisation activity.",
        "icon": "flash",
    },
    {
        "id": "anomaly_hunter",
        "title": "Anomaly Hunter",
        "description": "Investigated a consumption spike or anomaly alert.",
        "icon": "search",
    },
    {
        "id": "solar_champion",
        "title": "Solar Champion",
        "description": "Engaged with solar/clean-energy goals or daytime shifting.",
        "icon": "sunny",
    },
    {
        "id": "consistency_king",
        "title": "Consistency King",
        "description": "Reached 300+ XP and maintained consistent energy habits.",
        "icon": "trophy",
    },
]

WEEKLY_CHALLENGES_CATALOG = [
    {
        "id": "reduce_standby",
        "title": "Reduce standby consumption",
        "description": "Switch off idle appliances & phantom loads overnight.",
        "xp": 30,
        "category": "Standby",
    },
    {
        "id": "understand_appliances",
        "title": "Understand appliance usage",
        "description": "Inspect your appliance energy breakdown in Insights.",
        "xp": 30,
        "category": "Awareness",
    },
    {
        "id": "review_consumption",
        "title": "Review consumption",
        "description": "Check your 24h & weekly consumption trend.",
        "xp": 30,
        "category": "Tracking",
    },
    {
        "id": "complete_optimisation",
        "title": "Complete optimisation activities",
        "description": "Accept and complete a recommended energy optimisation.",
        "xp": 30,
        "category": "Optimisation",
    },
    {
        "id": "achieve_energy_goal",
        "title": "Achieve personalised energy goals",
        "description": "Stay within your monthly household kWh budget.",
        "xp": 30,
        "category": "Goals",
    },
]


def compute_level(xp: int) -> Dict[str, Any]:
    current_title = LEVEL_TIERS[0][1]
    current_floor = 0
    next_floor: Optional[int] = LEVEL_TIERS[1][0]
    next_title: Optional[str] = LEVEL_TIERS[1][1]

    for idx, (floor, title) in enumerate(LEVEL_TIERS):
        if xp >= floor:
            current_title = title
            current_floor = floor
            if idx + 1 < len(LEVEL_TIERS):
                next_floor = LEVEL_TIERS[idx + 1][0]
                next_title = LEVEL_TIERS[idx + 1][1]
            else:
                next_floor = None
                next_title = None

    progress_pct = 100.0
    if next_floor is not None and next_floor > current_floor:
        progress_pct = round(min(100.0, ((xp - current_floor) / (next_floor - current_floor)) * 100.0), 1)

    return {
        "level": current_title,
        "xp": xp,
        "next_level": next_title,
        "next_level_xp": next_floor,
        "progress_pct": progress_pct,
    }


def _get_or_create_gamification(db: Session, user: User) -> UserGamification:
    gam = db.query(UserGamification).filter(UserGamification.user_id == user.id).first()
    if not gam:
        gam = UserGamification(user_id=user.id)
        db.add(gam)
        db.flush()
    return gam


def _unlock_achievement(db: Session, user_id: str, achievement_id: str) -> Optional[str]:
    exists = (
        db.query(UserAchievement)
        .filter(
            UserAchievement.user_id == user_id,
            UserAchievement.achievement_id == achievement_id,
        )
        .first()
    )
    if exists:
        return None
    db.add(UserAchievement(user_id=user_id, achievement_id=achievement_id))
    return achievement_id


def _build_weekly_calendar(history_dates: List[str]) -> List[Dict[str, Any]]:
    today = date.today()
    # Monday = 0 .. Sunday = 6
    monday = today - timedelta(days=today.weekday())
    history_set = set(history_dates)
    days = []
    for offset in range(7):
        d = monday + timedelta(days=offset)
        iso = d.isoformat()
        days.append({
            "date": iso,
            "day_label": d.strftime("%a"),
            "completed": iso in history_set,
            "is_today": d == today,
        })
    return days


def record_journey_event(
    db: Session,
    user: User,
    event_type: str,
    idempotency_key: Optional[str] = None,
    household_id: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Award XP idempotently, update streaks, and unlock qualifying achievements."""
    if event_type not in XP_RULES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unsupported gamification event '{event_type}'.",
        )

    # Safety guard: never reward unsafe reductions in essential electricity usage
    if metadata and metadata.get("unsafe_essential_reduction"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsafe reductions in essential electricity usage cannot be rewarded.",
        )

    today = date.today()
    iso_today = today.isoformat()
    iso_week = f"{today.isocalendar()[0]}-W{today.isocalendar()[1]:02d}"
    iso_month = today.strftime("%Y-%m")

    if not idempotency_key:
        if event_type == "daily_checkin":
            idempotency_key = f"daily_checkin:{user.id}:{iso_today}"
        elif event_type == "weekly_report":
            idempotency_key = f"weekly_report:{user.id}:{iso_week}"
        elif event_type == "monthly_goal":
            idempotency_key = f"monthly_goal:{user.id}:{iso_month}"
        elif event_type == "challenge_complete":
            cid = (metadata or {}).get("challenge_id", "default")
            idempotency_key = f"challenge:{user.id}:{cid}:{iso_week}"
        else:
            ref = (metadata or {}).get("target_id", iso_today)
            idempotency_key = f"{event_type}:{user.id}:{ref}"

    existing = (
        db.query(GamificationEvent)
        .filter(GamificationEvent.idempotency_key == idempotency_key)
        .first()
    )
    if existing:
        return {
            "duplicate": True,
            "xp_awarded": 0,
            "message": "Reward already claimed for this activity.",
            "journey": get_energy_journey(db, user),
        }

    xp_award = XP_RULES[event_type]
    gam = _get_or_create_gamification(db, user)
    gam.xp += xp_award
    gam.level = compute_level(gam.xp)["level"]

    # Update streak on qualifying daily check-in or any qualifying activity
    history: List[str] = json.loads(gam.streak_history_json or "[]")
    if iso_today not in history:
        if gam.last_check_in_date == (today - timedelta(days=1)).isoformat():
            gam.current_streak += 1
        elif gam.last_check_in_date != iso_today:
            gam.current_streak = 1
        gam.longest_streak = max(gam.longest_streak, gam.current_streak)
        gam.last_check_in_date = iso_today
        history.append(iso_today)
        gam.streak_history_json = json.dumps(history[-60:])

    ev = GamificationEvent(
        user_id=user.id,
        household_id=household_id,
        event_type=event_type,
        idempotency_key=idempotency_key,
        xp_awarded=xp_award,
        metadata_json=json.dumps(metadata) if metadata else None,
    )
    db.add(ev)

    newly_unlocked: List[str] = []
    if gam.current_streak >= 7 or len(history) >= 7:
        if _unlock_achievement(db, user.id, "first_week"):
            newly_unlocked.append("first_week")
    if event_type == "weekly_report":
        if _unlock_achievement(db, user.id, "bill_detective"):
            newly_unlocked.append("bill_detective")
    if event_type == "verified_optimisation":
        if _unlock_achievement(db, user.id, "peak_controller"):
            newly_unlocked.append("peak_controller")
    if event_type == "anomaly_investigate":
        if _unlock_achievement(db, user.id, "anomaly_hunter"):
            newly_unlocked.append("anomaly_hunter")
    if metadata and metadata.get("solar"):
        if _unlock_achievement(db, user.id, "solar_champion"):
            newly_unlocked.append("solar_champion")
    if gam.xp >= 300:
        if _unlock_achievement(db, user.id, "consistency_king"):
            newly_unlocked.append("consistency_king")

    db.commit()
    return {
        "duplicate": False,
        "xp_awarded": xp_award,
        "newly_unlocked_achievements": newly_unlocked,
        "journey": get_energy_journey(db, user),
    }


def get_energy_journey(db: Session, user: User) -> Dict[str, Any]:
    """Return full Energy Journey state for the authenticated user."""
    gam = _get_or_create_gamification(db, user)
    db.commit()
    history: List[str] = json.loads(gam.streak_history_json or "[]")
    today = date.today()
    iso_week = f"{today.isocalendar()[0]}-W{today.isocalendar()[1]:02d}"

    unlocked_rows = (
        db.query(UserAchievement)
        .filter(UserAchievement.user_id == user.id)
        .all()
    )
    unlocked_map = {a.achievement_id: a.unlocked_at.isoformat() for a in unlocked_rows}

    achievements = [
        {
            **a,
            "unlocked": a["id"] in unlocked_map,
            "unlocked_at": unlocked_map.get(a["id"]),
        }
        for a in ACHIEVEMENTS_CATALOG
    ]

    # Check which weekly challenges were completed this week
    week_events = (
        db.query(GamificationEvent)
        .filter(
            GamificationEvent.user_id == user.id,
            GamificationEvent.event_type == "challenge_complete",
            GamificationEvent.idempotency_key.like(f"challenge:{user.id}:%:{iso_week}"),
        )
        .all()
    )
    completed_challenges = set()
    for ev in week_events:
        if ev.metadata_json:
            try:
                completed_challenges.add(json.loads(ev.metadata_json).get("challenge_id"))
            except Exception:
                pass

    challenges = [
        {
            **c,
            "completed": c["id"] in completed_challenges,
        }
        for c in WEEKLY_CHALLENGES_CATALOG
    ]

    recent_events = (
        db.query(GamificationEvent)
        .filter(GamificationEvent.user_id == user.id)
        .order_by(GamificationEvent.created_at.desc())
        .limit(15)
        .all()
    )

    level_info = compute_level(gam.xp)
    checked_in_today = gam.last_check_in_date == today.isoformat()
    next_unlock_at = datetime.combine(today + timedelta(days=1), datetime.min.time()).isoformat()
    return {
        **level_info,
        "current_streak": gam.current_streak,
        "longest_streak": gam.longest_streak,
        "last_check_in_date": gam.last_check_in_date,
        "checked_in_today": checked_in_today,
        "daily_checkin_locked": checked_in_today,
        "cycle_period": "daily",
        "cycle_date": today.isoformat(),
        "next_unlock_at": next_unlock_at,
        "weekly_calendar": _build_weekly_calendar(history),
        "challenges": challenges,
        "achievements": achievements,
        "recent_events": [
            {
                "id": e.id,
                "event_type": e.event_type,
                "xp_awarded": e.xp_awarded,
                "created_at": e.created_at.isoformat(),
            }
            for e in recent_events
        ],
    }
