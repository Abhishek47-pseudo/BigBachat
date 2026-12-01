"""Phase 24 API Router — Intelligent Notification Engine."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from schemas.notifications import NotificationEvaluateRequest, NotificationPreferences
from services.notification_engine import get_notification_engine

router = APIRouter(prefix="/api/notifications", tags=["Intelligent Notifications"])


@router.get("")
def list_notifications(unread_only: bool = Query(False)):
    items = get_notification_engine().list_notifications(unread_only=unread_only)
    return {"count": len(items), "notifications": items}


@router.post("/evaluate")
def evaluate_notifications(body: NotificationEvaluateRequest):
    return get_notification_engine().evaluate(body)


@router.post("/{notification_id}/acknowledge")
def acknowledge_notification(notification_id: str):
    try:
        return get_notification_engine().acknowledge(notification_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/preferences")
def get_notification_preferences():
    return get_notification_engine().get_preferences().model_dump()


@router.put("/preferences")
def update_notification_preferences(prefs: NotificationPreferences):
    return get_notification_engine().update_preferences(prefs).model_dump()
