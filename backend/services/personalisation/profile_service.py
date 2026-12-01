"""Household consumption profiling, baselines, targets, and privacy-aware storage.

Step 26.1 of Phase 26.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.settings import get_settings
from schemas.personalisation import (
    HouseholdBaseline,
    HouseholdPreferences,
    HouseholdProfile,
    HouseholdTargets,
    PrivacySettings,
    ProfileComparisonResult,
    ProfileUpsertRequest,
)
from services.calculations.tariff_engine import OFFICIAL_TARIFF_REGISTRY, calculate_tariff_bill


def bill_for_tariff_key(units_kwh: float, tariff_key: str) -> float:
    """Compute deterministic bill in INR for a registry tariff_key."""
    sched = OFFICIAL_TARIFF_REGISTRY.get(tariff_key, OFFICIAL_TARIFF_REGISTRY["MAHARASHTRA_MSEDCL_DOMESTIC"])
    res = calculate_tariff_bill(
        units_kwh=units_kwh,
        state=sched["state"],
        discom=sched["discom"],
        category=sched["consumer_category"],
    )
    return float(res.total_bill_inr.value)


# Archetype default 24-hour load shapes (kWh per hour, sum ~10-18 kWh/day)
ARCHETYPE_HOURLY_TEMPLATES: Dict[str, List[float]] = {
    "standard_residential": [
        0.25, 0.22, 0.20, 0.20, 0.22, 0.30, 0.55, 0.75,
        0.65, 0.45, 0.40, 0.40, 0.45, 0.45, 0.40, 0.45,
        0.55, 0.75, 1.05, 1.25, 1.20, 1.00, 0.65, 0.35,
    ],
    "wfh_family": [
        0.30, 0.25, 0.25, 0.25, 0.28, 0.40, 0.65, 0.85,
        0.90, 0.85, 0.80, 0.85, 0.90, 0.95, 0.90, 0.85,
        0.90, 1.05, 1.30, 1.40, 1.30, 1.05, 0.70, 0.40,
    ],
    "working_couple": [
        0.20, 0.18, 0.18, 0.18, 0.20, 0.35, 0.65, 0.80,
        0.45, 0.22, 0.20, 0.20, 0.20, 0.20, 0.22, 0.25,
        0.35, 0.60, 1.10, 1.35, 1.30, 1.05, 0.65, 0.30,
    ],
    "solar_prosumer": [
        0.25, 0.22, 0.20, 0.20, 0.22, 0.30, 0.50, 0.65,
        0.70, 0.75, 0.85, 0.90, 0.95, 0.90, 0.80, 0.70,
        0.65, 0.75, 0.95, 1.10, 1.00, 0.80, 0.50, 0.30,
    ],
}


def _storage_file() -> Path:
    cfg = get_settings()
    base = Path(cfg.personalisation_storage_dir)
    base.mkdir(parents=True, exist_ok=True)
    return base / "profiles.json"


def _load_store() -> Dict[str, Dict[str, Any]]:
    path = _storage_file()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_store(data: Dict[str, Dict[str, Any]]) -> None:
    path = _storage_file()
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_baseline_from_hourly(
    hourly_readings: Optional[List[float]] = None,
    archetype: str = "standard_residential",
) -> HouseholdBaseline:
    """Compute 24h baseline, weekday/weekend averages, and peak hours."""
    if hourly_readings and len(hourly_readings) >= 24:
        usable_days = len(hourly_readings) // 24
        trimmed = hourly_readings[: usable_days * 24]
        hourly_avg = [0.0] * 24
        for day_idx in range(usable_days):
            for h in range(24):
                hourly_avg[h] += max(0.0, float(trimmed[day_idx * 24 + h]))
        hourly_avg = [round(v / usable_days, 4) for v in hourly_avg]
        daily_totals = [
            sum(max(0.0, float(trimmed[d * 24 + h])) for h in range(24))
            for d in range(usable_days)
        ]
        # Treat every 6th & 7th day as weekend if >=7 days provided
        weekday_vals = [v for i, v in enumerate(daily_totals) if (i % 7) < 5]
        weekend_vals = [v for i, v in enumerate(daily_totals) if (i % 7) >= 5]
        weekday_avg = round(sum(weekday_vals) / max(1, len(weekday_vals)), 3)
        weekend_avg = round(
            sum(weekend_vals) / len(weekend_vals) if weekend_vals else weekday_avg * 1.08,
            3,
        )
        sample_days = usable_days
        sufficiency = "sufficient" if usable_days >= 7 else "partial"
    else:
        template = ARCHETYPE_HOURLY_TEMPLATES.get(archetype, ARCHETYPE_HOURLY_TEMPLATES["standard_residential"])
        hourly_avg = list(template)
        weekday_avg = round(sum(hourly_avg), 3)
        weekend_avg = round(weekday_avg * 1.08, 3)
        sample_days = 0
        sufficiency = "insufficient"

    avg_daily = (5.0 * weekday_avg + 2.0 * weekend_avg) / 7.0
    monthly_baseline = round(avg_daily * 30.0, 2)

    mean_hr = sum(hourly_avg) / 24.0
    peak_hours = [h for h, v in enumerate(hourly_avg) if v >= mean_hr * 1.25]
    off_peak_hours = [h for h, v in enumerate(hourly_avg) if v <= mean_hr * 0.75]

    return HouseholdBaseline(
        hourly_avg_kwh=hourly_avg,
        weekday_avg_daily_kwh=weekday_avg,
        weekend_avg_daily_kwh=weekend_avg,
        monthly_baseline_kwh=monthly_baseline,
        peak_hours=peak_hours,
        off_peak_hours=off_peak_hours,
        sample_days=sample_days,
        data_sufficiency=sufficiency,
    )


def get_or_create_profile(household_id: str = "HH-001") -> HouseholdProfile:
    """Retrieve a stored household profile or create a default one."""
    store = _load_store()
    if household_id in store:
        return HouseholdProfile(**store[household_id])

    baseline = build_baseline_from_hourly(None, archetype="standard_residential")
    profile = HouseholdProfile(
        household_id=household_id,
        archetype="standard_residential",
        baseline=baseline,
    )
    store[household_id] = profile.model_dump()
    _save_store(store)
    return profile


def upsert_profile(req: ProfileUpsertRequest) -> HouseholdProfile:
    """Create or update a household consumption profile with privacy checks."""
    store = _load_store()
    existing = HouseholdProfile(**store[req.household_id]) if req.household_id in store else get_or_create_profile(req.household_id)

    archetype = req.archetype or existing.archetype
    occupants = req.occupants if req.occupants is not None else existing.occupants
    has_ac = req.has_ac if req.has_ac is not None else existing.has_ac
    has_geyser = req.has_geyser if req.has_geyser is not None else existing.has_geyser
    has_ev = req.has_ev if req.has_ev is not None else existing.has_ev
    has_solar = req.has_solar if req.has_solar is not None else existing.has_solar
    targets = req.targets or existing.targets
    preferences = req.preferences or existing.preferences
    privacy = req.privacy or existing.privacy

    if req.hourly_readings_kwh is not None or req.archetype is not None or existing.baseline is None:
        baseline = build_baseline_from_hourly(req.hourly_readings_kwh, archetype=archetype)
    else:
        baseline = existing.baseline

    updated = HouseholdProfile(
        household_id=req.household_id,
        archetype=archetype,
        occupants=occupants,
        has_ac=has_ac,
        has_geyser=has_geyser,
        has_ev=has_ev,
        has_solar=has_solar,
        targets=targets,
        preferences=preferences,
        privacy=privacy,
        baseline=baseline,
        updated_at=datetime.now(timezone.utc).isoformat(),
    )

    if privacy.consent_granted:
        store[req.household_id] = updated.model_dump()
        _save_store(store)
    return updated


def delete_profile(household_id: str) -> Dict[str, Any]:
    """Privacy-aware right-to-erasure for household profile data."""
    store = _load_store()
    existed = household_id in store
    if existed:
        del store[household_id]
        _save_store(store)
    return {"household_id": household_id, "deleted": existed}


def compare_current_vs_baseline(
    household_id: str,
    current_24h_kwh: Optional[List[float]] = None,
) -> ProfileComparisonResult:
    """Compare current 24h usage against the household's historical baseline and targets."""
    profile = get_or_create_profile(household_id)
    baseline = profile.baseline or build_baseline_from_hourly(None, profile.archetype)
    base_24h = baseline.hourly_avg_kwh

    if current_24h_kwh and len(current_24h_kwh) == 24:
        curr_24h = [max(0.0, float(v)) for v in current_24h_kwh]
    else:
        # Deterministic slight evening bump if no live 24h vector supplied
        curr_24h = [round(v * (1.06 if 18 <= h <= 21 else 1.0), 4) for h, v in enumerate(base_24h)]

    curr_daily = round(sum(curr_24h), 3)
    base_daily = round(sum(base_24h), 3)
    delta_kwh = round(curr_daily - base_daily, 3)
    delta_pct = round((delta_kwh / base_daily * 100.0) if base_daily > 0 else 0.0, 2)

    projected_monthly_kwh = round(curr_daily * 30.0, 2)
    projected_bill = bill_for_tariff_key(projected_monthly_kwh, profile.preferences.tariff_key)

    if delta_pct > 5.0:
        status = "above_baseline"
    elif delta_pct < -5.0:
        status = "below_baseline"
    else:
        status = "on_track"

    return ProfileComparisonResult(
        household_id=household_id,
        current_daily_kwh=curr_daily,
        baseline_daily_kwh=base_daily,
        delta_kwh=delta_kwh,
        delta_pct=delta_pct,
        projected_monthly_kwh=projected_monthly_kwh,
        target_monthly_kwh=profile.targets.monthly_kwh_target,
        within_energy_target=projected_monthly_kwh <= profile.targets.monthly_kwh_target,
        projected_monthly_bill_inr=projected_bill,
        target_budget_inr=profile.targets.monthly_budget_inr,
        within_budget_target=projected_bill <= profile.targets.monthly_budget_inr,
        hourly_deltas_kwh=[round(c - b, 4) for c, b in zip(curr_24h, base_24h)],
        status=status,
    )
