"""Pydantic schemas for Step 24.5 — Intelligent Notification Engine."""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class NotificationCategory(str, Enum):
    CONSUMPTION_CHANGE = "consumption_change"
    BUDGET_LIMIT = "budget_limit"
    FORECAST_DEVIATION = "forecast_deviation"
    UNUSUAL_PATTERN = "unusual_pattern"


class NotificationSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class NotificationPreferences(BaseModel):
    enabled: bool = True
    consumption_change_threshold_pct: float = Field(default=20.0, ge=1.0, le=200.0)
    budget_limit_inr: float = Field(default=2500.0, gt=0.0)
    budget_warning_pct: float = Field(default=80.0, ge=10.0, le=100.0)
    forecast_deviation_threshold_pct: float = Field(default=15.0, ge=1.0, le=200.0)
    anomaly_z_threshold: float = Field(default=2.5, ge=1.0, le=10.0)
    cooldown_minutes: int = Field(default=60, ge=1, le=1440)
    quiet_hours_enabled: bool = True
    quiet_hours_start: int = Field(default=22, ge=0, le=23)
    quiet_hours_end: int = Field(default=7, ge=0, le=23)
    enabled_categories: List[NotificationCategory] = Field(
        default_factory=lambda: [
            NotificationCategory.CONSUMPTION_CHANGE,
            NotificationCategory.BUDGET_LIMIT,
            NotificationCategory.FORECAST_DEVIATION,
            NotificationCategory.UNUSUAL_PATTERN,
        ]
    )


class NotificationEvaluateRequest(BaseModel):
    region: str = "Mathura"
    consumption_change_pct: Optional[float] = None
    projected_bill_inr: Optional[float] = None
    forecast_deviation_pct: Optional[float] = None
    anomaly_z_score: Optional[float] = None
    hour_of_day: Optional[int] = Field(default=None, ge=0, le=23)
    source_ref: Optional[str] = None


class NotificationRecord(BaseModel):
    notification_id: str
    category: NotificationCategory
    severity: NotificationSeverity
    title: str
    message: str
    dedup_key: str
    created_at: str
    acknowledged: bool = False
    metadata: Dict[str, Any] = Field(default_factory=dict)
