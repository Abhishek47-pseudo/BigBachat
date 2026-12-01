"""Step 24.5 — Event-Driven Intelligent Notification Engine."""

from __future__ import annotations

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from schemas.notifications import (
    NotificationCategory,
    NotificationEvaluateRequest,
    NotificationPreferences,
    NotificationRecord,
    NotificationSeverity,
)


def _is_in_quiet_hours(hour: int, start: int, end: int) -> bool:
    if start == end:
        return False
    if start < end:
        return start <= hour < end
    return hour >= start or hour < end


class IntelligentNotificationEngine:
    """Generates threshold-based, deduplicated, quiet-hour-aware energy notifications."""

    def __init__(self, store_dir: Optional[str] = None) -> None:
        root = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
        base_dir = store_dir or os.path.join(root, "data", "notifications")
        self._notif_path = os.path.join(base_dir, "notifications_store.json")
        self._prefs_path = os.path.join(base_dir, "preferences.json")
        self._notifications: List[NotificationRecord] = []
        self._preferences = NotificationPreferences()
        self._load()

    def _load(self) -> None:
        if os.path.exists(self._prefs_path):
            try:
                with open(self._prefs_path, "r", encoding="utf-8") as f:
                    self._preferences = NotificationPreferences(**json.load(f))
            except Exception:
                self._preferences = NotificationPreferences()
        if os.path.exists(self._notif_path):
            try:
                with open(self._notif_path, "r", encoding="utf-8") as f:
                    self._notifications = [NotificationRecord(**n) for n in json.load(f)]
            except Exception:
                self._notifications = []

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._notif_path), exist_ok=True)
        with open(self._notif_path, "w", encoding="utf-8") as f:
            json.dump([n.model_dump() for n in self._notifications], f, indent=2)
        with open(self._prefs_path, "w", encoding="utf-8") as f:
            json.dump(self._preferences.model_dump(), f, indent=2)

    def get_preferences(self) -> NotificationPreferences:
        return self._preferences

    def update_preferences(self, prefs: NotificationPreferences) -> NotificationPreferences:
        self._preferences = prefs
        self._save()
        return self._preferences

    def _is_duplicate_in_cooldown(self, dedup_key: str) -> bool:
        now = datetime.now(timezone.utc)
        for existing in reversed(self._notifications):
            if existing.dedup_key != dedup_key:
                continue
            try:
                dt = datetime.fromisoformat(existing.created_at.replace("Z", "+00:00"))
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                age_min = (now - dt).total_seconds() / 60.0
                if age_min < self._preferences.cooldown_minutes:
                    return True
            except Exception:
                continue
        return False

    def evaluate(self, req: NotificationEvaluateRequest) -> Dict[str, Any]:
        prefs = self._preferences
        if not prefs.enabled:
            return {"emitted": [], "suppressed": [{"reason": "notifications_disabled"}]}

        current_hour = req.hour_of_day if req.hour_of_day is not None else datetime.now().hour
        in_quiet = prefs.quiet_hours_enabled and _is_in_quiet_hours(
            current_hour, prefs.quiet_hours_start, prefs.quiet_hours_end
        )

        candidates: List[Dict[str, Any]] = []

        if (
            req.consumption_change_pct is not None
            and NotificationCategory.CONSUMPTION_CHANGE in prefs.enabled_categories
            and abs(req.consumption_change_pct) >= prefs.consumption_change_threshold_pct
        ):
            direction = "surge" if req.consumption_change_pct > 0 else "drop"
            sev = NotificationSeverity.WARNING if abs(req.consumption_change_pct) < 40 else NotificationSeverity.CRITICAL
            candidates.append(
                {
                    "category": NotificationCategory.CONSUMPTION_CHANGE,
                    "severity": sev,
                    "title": f"Consumption {direction.title()} Detected ({req.region})",
                    "message": f"Electricity consumption changed by {req.consumption_change_pct:+.1f}% (threshold ±{prefs.consumption_change_threshold_pct:.0f}%).",
                    "dedup_key": f"consumption_change:{req.region}:{direction}",
                    "metadata": {"consumption_change_pct": req.consumption_change_pct, "source_ref": req.source_ref},
                }
            )

        if (
            req.projected_bill_inr is not None
            and NotificationCategory.BUDGET_LIMIT in prefs.enabled_categories
        ):
            pct_used = (req.projected_bill_inr / prefs.budget_limit_inr) * 100.0
            if pct_used >= prefs.budget_warning_pct:
                exceeded = pct_used >= 100.0
                sev = NotificationSeverity.CRITICAL if exceeded else NotificationSeverity.WARNING
                candidates.append(
                    {
                        "category": NotificationCategory.BUDGET_LIMIT,
                        "severity": sev,
                        "title": "Monthly Budget Exceeded" if exceeded else "Approaching Monthly Budget Limit",
                        "message": f"Projected bill ₹{req.projected_bill_inr:.2f} is {pct_used:.1f}% of your ₹{prefs.budget_limit_inr:.2f} budget.",
                        "dedup_key": f"budget_limit:{req.region}:{'exceeded' if exceeded else 'warning'}",
                        "metadata": {"projected_bill_inr": req.projected_bill_inr, "budget_pct": round(pct_used, 1)},
                    }
                )

        if (
            req.forecast_deviation_pct is not None
            and NotificationCategory.FORECAST_DEVIATION in prefs.enabled_categories
            and abs(req.forecast_deviation_pct) >= prefs.forecast_deviation_threshold_pct
        ):
            sev = NotificationSeverity.WARNING
            candidates.append(
                {
                    "category": NotificationCategory.FORECAST_DEVIATION,
                    "severity": sev,
                    "title": f"Significant Forecast Deviation ({req.region})",
                    "message": f"Actual demand deviated by {req.forecast_deviation_pct:+.1f}% from forecast.",
                    "dedup_key": f"forecast_deviation:{req.region}",
                    "metadata": {"forecast_deviation_pct": req.forecast_deviation_pct},
                }
            )

        if (
            req.anomaly_z_score is not None
            and NotificationCategory.UNUSUAL_PATTERN in prefs.enabled_categories
            and abs(req.anomaly_z_score) >= prefs.anomaly_z_threshold
        ):
            sev = NotificationSeverity.CRITICAL if abs(req.anomaly_z_score) >= 3.5 else NotificationSeverity.WARNING
            candidates.append(
                {
                    "category": NotificationCategory.UNUSUAL_PATTERN,
                    "severity": sev,
                    "title": f"Unusual Consumption Pattern ({req.region})",
                    "message": f"Anomaly signal z={req.anomaly_z_score:.2f} exceeded threshold {prefs.anomaly_z_threshold:.1f}.",
                    "dedup_key": f"unusual_pattern:{req.region}",
                    "metadata": {"anomaly_z_score": req.anomaly_z_score},
                }
            )

        emitted: List[Dict[str, Any]] = []
        suppressed: List[Dict[str, Any]] = []

        for c in candidates:
            if in_quiet and c["severity"] != NotificationSeverity.CRITICAL:
                suppressed.append({"dedup_key": c["dedup_key"], "reason": "quiet_hours"})
                continue
            if self._is_duplicate_in_cooldown(c["dedup_key"]):
                suppressed.append({"dedup_key": c["dedup_key"], "reason": "cooldown_deduplication"})
                continue

            rec = NotificationRecord(
                notification_id=f"notif-{uuid.uuid4().hex[:10]}",
                category=c["category"],
                severity=c["severity"],
                title=c["title"],
                message=c["message"],
                dedup_key=c["dedup_key"],
                created_at=datetime.now(timezone.utc).isoformat(),
                acknowledged=False,
                metadata=c["metadata"],
            )
            self._notifications.append(rec)
            emitted.append(rec.model_dump())

        if emitted:
            self._save()

        return {"emitted": emitted, "suppressed": suppressed, "quiet_hours_active": in_quiet}

    def list_notifications(self, unread_only: bool = False) -> List[Dict[str, Any]]:
        items = self._notifications
        if unread_only:
            items = [n for n in items if not n.acknowledged]
        return [n.model_dump() for n in reversed(items)]

    def acknowledge(self, notification_id: str) -> Dict[str, Any]:
        for n in self._notifications:
            if n.notification_id == notification_id:
                n.acknowledged = True
                self._save()
                return n.model_dump()
        raise KeyError(f"Notification '{notification_id}' not found.")


_notification_engine_singleton: Optional[IntelligentNotificationEngine] = None


def get_notification_engine() -> IntelligentNotificationEngine:
    global _notification_engine_singleton
    if _notification_engine_singleton is None:
        _notification_engine_singleton = IntelligentNotificationEngine()
    return _notification_engine_singleton
