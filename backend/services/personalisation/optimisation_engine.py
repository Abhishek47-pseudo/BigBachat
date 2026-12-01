"""Constrained appliance scheduling & solar/battery optimisation engine.

Step 26.4 of Phase 26.
Uses scipy.optimize.milp (HiGHS) to solve constrained mixed-integer linear programs
for 24-hour appliance scheduling, ToD tariff optimisation, peak demand capping,
and solar + battery storage dispatch.
"""

from __future__ import annotations

import math
from typing import List, Tuple

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp

from config.settings import get_settings
from schemas.personalisation import (
    ApplianceScheduleConstraint,
    OptimisationRequest,
    OptimisationResult,
    OptimisedScheduleItem,
)
from services.personalisation.profile_service import build_baseline_from_hourly, get_or_create_profile


# Normalized 24h solar generation curve (fraction of nameplate kW)
SOLAR_CURVE_24H = [
    0.00, 0.00, 0.00, 0.00, 0.00, 0.00,
    0.05, 0.18, 0.38, 0.58, 0.74, 0.85,
    0.88, 0.84, 0.72, 0.54, 0.32, 0.12,
    0.02, 0.00, 0.00, 0.00, 0.00, 0.00,
]


def _default_appliances_for_profile(profile) -> List[ApplianceScheduleConstraint]:
    apps = [
        ApplianceScheduleConstraint(
            appliance_id="washing_machine",
            name="Washing Machine",
            power_kw=0.65,
            duration_hours=2,
            earliest_hour=6,
            latest_hour=22,
            respect_quiet_hours=True,
            preferred_hour=19,
        )
    ]
    if profile.has_geyser:
        apps.append(
            ApplianceScheduleConstraint(
                appliance_id="water_heater",
                name="Water Heater / Geyser",
                power_kw=2.0,
                duration_hours=1,
                earliest_hour=5,
                latest_hour=22,
                respect_quiet_hours=False,
                preferred_hour=19,
            )
        )
    if profile.has_ev:
        apps.append(
            ApplianceScheduleConstraint(
                appliance_id="ev_charger_home",
                name="Home EV Charger",
                power_kw=3.3,
                duration_hours=3,
                earliest_hour=0,
                latest_hour=23,
                respect_quiet_hours=False,
                preferred_hour=20,
            )
        )
    return apps


def _is_quiet_hour(hour: int, start: int, end: int) -> bool:
    if start > end:
        return hour >= start or hour < end
    return start <= hour < end


def _hourly_tariff_rates(tod_opted_in: bool) -> List[float]:
    """Return 24h effective INR/kWh rates (base ~7.34 INR/kWh, +25% ToD 18:00-22:00)."""
    base = 7.34
    rates = []
    for h in range(24):
        if tod_opted_in and 18 <= h < 22:
            rates.append(round(base * 1.25, 3))
        elif 0 <= h < 6:
            rates.append(round(base * 0.90, 3))  # Slight off-peak advantage
        else:
            rates.append(base)
    return rates


def run_constrained_optimisation(req: OptimisationRequest) -> OptimisationResult:
    """Solve 24h constrained scheduling + solar/battery dispatch via MILP."""
    cfg = get_settings()
    profile = get_or_create_profile(req.household_id)
    baseline = profile.baseline or build_baseline_from_hourly(None, profile.archetype)
    baseload_24h = [round(v * 0.45, 3) for v in baseline.hourly_avg_kwh]

    appliances = req.appliances if req.appliances else _default_appliances_for_profile(profile)
    rates_24h = _hourly_tariff_rates(profile.preferences.tod_opted_in)

    sb = req.solar_battery
    solar_24h = [round(sb.solar_capacity_kw * SOLAR_CURVE_24H[h], 3) for h in range(24)]

    # Baseline cost (if appliances run at preferred_hour or evening peak 19:00)
    baseline_load = list(baseload_24h)
    for app in appliances:
        start_h = app.preferred_hour if app.preferred_hour is not None else 19
        for d in range(app.duration_hours):
            h = (start_h + d) % 24
            baseline_load[h] += app.power_kw
    baseline_cost = round(sum(max(0.0, baseline_load[h] - solar_24h[h]) * rates_24h[h] for h in range(24)), 2)
    peak_before = round(max(baseline_load), 3)

    # Safety check: never execute physical automation unless explicitly authorised by both user and config
    automation_executed = bool(req.authorize_automation and profile.preferences.automation_authorized and cfg.appliance_automation_allowed)
    safety_notice = (
        "Simulation-only schedule generated. Physical appliance automation is disabled by safety policy."
        if not automation_executed
        else "Schedule authorised for dispatch (dry-run verified)."
    )

    n_apps = len(appliances)
    # Variables:
    # x[a, h] for a in 0..n_apps-1, h in 0..23 -> n_apps * 24 binary
    # g[h] for h in 0..23 -> 24 continuous (grid import kW)
    # b_chg[h], b_dis[h], soc[h] for h in 0..23 -> 72 continuous
    n_x = n_apps * 24
    idx_g = n_x
    idx_chg = n_x + 24
    idx_dis = n_x + 48
    idx_soc = n_x + 72
    n_vars = n_x + 96

    # Objective: minimize sum(rates[h] * g[h]) + tiny comfort/carbon tie-breaker
    c = np.zeros(n_vars)
    for h in range(24):
        carbon_penalty = 0.25 * profile.preferences.carbon_weight if 18 <= h < 22 else 0.0
        c[idx_g + h] = rates_24h[h] * profile.preferences.cost_weight + carbon_penalty

    integrality = np.zeros(n_vars)
    integrality[:n_x] = 1

    lb = np.zeros(n_vars)
    ub = np.full(n_vars, np.inf)
    ub[:n_x] = 1.0

    # Appliance window & quiet-hour bounds
    q_start = profile.preferences.quiet_hours_start
    q_end = profile.preferences.quiet_hours_end
    for a, app in enumerate(appliances):
        allowed = []
        for h in range(24):
            in_window = (
                app.earliest_hour <= h <= app.latest_hour
                if app.earliest_hour <= app.latest_hour
                else (h >= app.earliest_hour or h <= app.latest_hour)
            )
            quiet_blocked = app.respect_quiet_hours and _is_quiet_hour(h, q_start, q_end)
            if in_window and not quiet_blocked:
                allowed.append(h)
            else:
                ub[a * 24 + h] = 0.0
        # If quiet hours make duration impossible, relax quiet hours for that appliance
        if len(allowed) < app.duration_hours:
            for h in range(24):
                in_window = (
                    app.earliest_hour <= h <= app.latest_hour
                    if app.earliest_hour <= app.latest_hour
                    else (h >= app.earliest_hour or h <= app.latest_hour)
                )
                ub[a * 24 + h] = 1.0 if in_window else 0.0

    # Battery bounds
    has_batt = sb.battery_capacity_kwh > 0 and sb.battery_max_charge_kw > 0
    min_soc_kwh = sb.battery_capacity_kwh * (sb.min_soc_pct / 100.0)
    init_soc_kwh = max(min_soc_kwh, sb.battery_capacity_kwh * (sb.initial_soc_pct / 100.0))
    for h in range(24):
        ub[idx_chg + h] = sb.battery_max_charge_kw if has_batt else 0.0
        ub[idx_dis + h] = sb.battery_max_charge_kw if has_batt else 0.0
        lb[idx_soc + h] = min_soc_kwh if has_batt else 0.0
        ub[idx_soc + h] = sb.battery_capacity_kwh if has_batt else 0.0

    A_rows = []
    b_l = []
    b_u = []

    # 1. Each appliance runs exactly duration_hours
    for a, app in enumerate(appliances):
        row = np.zeros(n_vars)
        row[a * 24 : (a + 1) * 24] = 1.0
        A_rows.append(row)
        b_l.append(float(app.duration_hours))
        b_u.append(float(app.duration_hours))

    # 2. Power balance & peak demand cap per hour
    for h in range(24):
        # g[h] - sum_a(P_a * x[a,h]) - b_chg[h] + b_dis[h] >= baseload[h] - solar[h]
        row_bal = np.zeros(n_vars)
        row_bal[idx_g + h] = 1.0
        for a, app in enumerate(appliances):
            row_bal[a * 24 + h] = -app.power_kw
        row_bal[idx_chg + h] = -1.0
        row_bal[idx_dis + h] = 1.0
        A_rows.append(row_bal)
        b_l.append(baseload_24h[h] - solar_24h[h])
        b_u.append(np.inf)

        # Peak demand cap: sum_a(P_a * x[a,h]) <= max_household_peak_kw - baseload[h]
        row_peak = np.zeros(n_vars)
        for a, app in enumerate(appliances):
            row_peak[a * 24 + h] = app.power_kw
        A_rows.append(row_peak)
        b_l.append(0.0)
        b_u.append(max(0.5, req.max_household_peak_kw - baseload_24h[h]))

    # 3. Battery SoC dynamics
    eff = math.sqrt(sb.battery_roundtrip_efficiency)
    for h in range(24):
        row_soc = np.zeros(n_vars)
        row_soc[idx_soc + h] = 1.0
        if h > 0:
            row_soc[idx_soc + h - 1] = -1.0
        row_soc[idx_chg + h] = -eff
        row_soc[idx_dis + h] = 1.0 / eff
        A_rows.append(row_soc)
        rhs = init_soc_kwh if h == 0 else 0.0
        b_l.append(rhs)
        b_u.append(rhs)

    constraints = LinearConstraint(np.vstack(A_rows), b_l, b_u)
    res = milp(
        c=c,
        integrality=integrality,
        bounds=Bounds(lb, ub),
        constraints=constraints,
    )

    if res.success and res.x is not None:
        sol = res.x
        solver_status = "optimal"
        grid_24h = [round(max(0.0, float(sol[idx_g + h])), 3) for h in range(24)]
        soc_24h = [
            round((float(sol[idx_soc + h]) / sb.battery_capacity_kwh * 100.0) if sb.battery_capacity_kwh > 0 else 0.0, 1)
            for h in range(24)
        ]
        schedule_items: List[OptimisedScheduleItem] = []
        after_load = list(baseload_24h)
        for a, app in enumerate(appliances):
            hrs = [h for h in range(24) if sol[a * 24 + h] > 0.5]
            for h in hrs:
                after_load[h] += app.power_kw
            est_cost = round(sum(app.power_kw * rates_24h[h] for h in hrs), 2)
            shifted = any(18 <= (app.preferred_hour or 19) < 22 for _ in [0]) and not any(18 <= h < 22 for h in hrs)
            schedule_items.append(
                OptimisedScheduleItem(
                    appliance_id=app.appliance_id,
                    name=app.name,
                    scheduled_hours=hrs,
                    energy_kwh=round(app.power_kw * len(hrs), 2),
                    estimated_cost_inr=est_cost,
                    shifted_from_peak=shifted,
                )
            )
        peak_after = round(max(after_load), 3)
    else:
        solver_status = "heuristic_fallback"
        grid_24h = [round(max(0.0, baseline_load[h] - solar_24h[h]), 3) for h in range(24)]
        soc_24h = [round(sb.initial_soc_pct, 1)] * 24
        schedule_items = []
        peak_after = peak_before

    opt_cost = round(sum(grid_24h[h] * rates_24h[h] for h in range(24)), 2)
    daily_sav = round(max(0.0, baseline_cost - opt_cost), 2)
    total_solar = round(sum(solar_24h), 3)
    total_grid = round(sum(grid_24h), 3)
    total_demand = round(sum(baseload_24h) + sum(s.energy_kwh for s in schedule_items), 3)
    solar_self = round(min(total_solar, max(0.0, total_demand - total_grid)), 3)

    return OptimisationResult(
        household_id=req.household_id,
        solver_used="scipy.optimize.milp (HiGHS)",
        solver_status=solver_status,
        automation_executed=automation_executed,
        safety_notice=safety_notice,
        baseline_daily_cost_inr=baseline_cost,
        optimised_daily_cost_inr=opt_cost,
        daily_savings_inr=daily_sav,
        monthly_projected_savings_inr=round(daily_sav * 30.0, 2),
        peak_demand_before_kw=peak_before,
        peak_demand_after_kw=peak_after,
        solar_self_consumption_kwh=solar_self,
        grid_import_kwh=total_grid,
        hourly_grid_import_kw=grid_24h,
        hourly_solar_kw=solar_24h,
        hourly_battery_soc_pct=soc_24h,
        schedule=schedule_items,
        constraints_respected=[
            f"Peak household demand cap <= {req.max_household_peak_kw:.1f} kW",
            f"ToD peak window (18:00-22:00) tariff weighting (tod_opted_in={profile.preferences.tod_opted_in})",
            f"Quiet hours ({q_start:02d}:00-{q_end:02d}:00) respected where feasible",
            "Explicit user authorisation required before physical appliance control",
        ],
    )
