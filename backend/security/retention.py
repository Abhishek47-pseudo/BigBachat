"""Data retention and deletion policy enforcement for telemetry and alerts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

from sqlalchemy.orm import Session


@dataclass
class RetentionPolicy:
    telemetry_days: int = 90
    alerts_days: int = 180
    interval_days: int = 365


def apply_retention_policy(
    db: Session,
    policy: RetentionPolicy | None = None,
    dry_run: bool = True,
) -> Dict[str, Any]:
    """Identify or purge expired telemetry and alert records."""
    from database import Alert, CumulativeReading, InstantaneousReading, IntervalData

    pol = policy or RetentionPolicy()
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    telemetry_cutoff = now - timedelta(days=max(1, pol.telemetry_days))
    alerts_cutoff = now - timedelta(days=max(1, pol.alerts_days))
    interval_cutoff = now - timedelta(days=max(1, pol.interval_days))

    targets = {
        "instantaneous_readings": db.query(InstantaneousReading).filter(
            InstantaneousReading.timestamp < telemetry_cutoff
        ),
        "cumulative_readings": db.query(CumulativeReading).filter(
            CumulativeReading.timestamp < telemetry_cutoff
        ),
        "interval_data": db.query(IntervalData).filter(
            IntervalData.timestamp < interval_cutoff
        ),
        "alerts": db.query(Alert).filter(Alert.timestamp < alerts_cutoff),
    }

    counts: Dict[str, int] = {}
    for table_name, query in targets.items():
        if dry_run:
            counts[table_name] = query.count()
        else:
            counts[table_name] = query.delete(synchronize_session=False)

    if not dry_run:
        db.commit()

    return {
        "dry_run": dry_run,
        "executed_at": datetime.now(timezone.utc).isoformat(),
        "policy": {
            "telemetry_days": pol.telemetry_days,
            "alerts_days": pol.alerts_days,
            "interval_days": pol.interval_days,
        },
        "affected_rows": counts,
        "total_affected": sum(counts.values()),
    }
