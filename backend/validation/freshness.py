from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional
from schemas.energy import FreshnessStatus


MAX_TELEMETRY_AGE_HOURS = 3.0
MAX_FORECAST_AGE_HOURS = 24.0


def check_measurement_freshness(timestamp_str: str, max_age_hours: float = MAX_TELEMETRY_AGE_HOURS) -> Tuple[FreshnessStatus, Optional[float]]:
    """
    Evaluate freshness of a timestamp against UTC now.
    Returns (FreshnessStatus, age_in_hours).
    """
    try:
        # Handle ISO strings or simple date formats
        clean_ts = timestamp_str.replace("Z", "+00:00")
        if "+" in clean_ts:
            dt = datetime.fromisoformat(clean_ts)
        else:
            dt = datetime.fromisoformat(clean_ts).replace(tzinfo=timezone.utc)

        now = datetime.now(timezone.utc)
        age_hours = (now - dt).total_seconds() / 3600.0

        if age_hours < 0:
            # Future timestamp (e.g. forecast target) is valid
            return FreshnessStatus.FRESH, age_hours

        if age_hours <= max_age_hours:
            return FreshnessStatus.FRESH, age_hours
        else:
            return FreshnessStatus.STALE, age_hours
    except Exception:
        # If timestamp cannot be parsed, treat as unknown/stale
        return FreshnessStatus.STALE, None


def evaluate_forecast_freshness(generated_at_str: str) -> Tuple[bool, str]:
    """
    Returns (is_acceptable, reason).
    Stale forecasts older than MAX_FORECAST_AGE_HOURS are labeled and flagged.
    """
    status, age = check_measurement_freshness(generated_at_str, max_age_hours=MAX_FORECAST_AGE_HOURS)
    if status == FreshnessStatus.STALE:
        age_desc = f"{age:.1f} hours old" if age else "unknown age"
        return False, f"Forecast generation timestamp is stale ({age_desc}, exceeds policy limit of {MAX_FORECAST_AGE_HOURS}h)."
    return True, "Forecast is fresh and within validity window."
