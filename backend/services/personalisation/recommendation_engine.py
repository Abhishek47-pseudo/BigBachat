"""Intelligent energy recommendation engine, simulation, and realised-savings evaluation.

Step 26.3 of Phase 26.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

from config.settings import get_settings
from schemas.personalisation import (
    EnergyRecommendation,
    RealisedSavingsInput,
    RealisedSavingsRecord,
    RecommendationSimulationRequest,
    RecommendationSimulationResult,
)
from services.calculations.tariff_engine import OFFICIAL_TARIFF_REGISTRY
from services.personalisation.appliance_nilm import disaggregate_household_load
from services.personalisation.profile_service import bill_for_tariff_key, get_or_create_profile


def _savings_tracker_path() -> Path:
    cfg = get_settings()
    base = Path(cfg.personalisation_storage_dir)
    base.mkdir(parents=True, exist_ok=True)
    return base / "savings_tracker.json"


def _load_savings_records() -> List[Dict[str, Any]]:
    path = _savings_tracker_path()
    if not path.exists():
        return []
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []


def _save_savings_records(records: List[Dict[str, Any]]) -> None:
    _savings_tracker_path().write_text(json.dumps(records, indent=2), encoding="utf-8")


def generate_recommendations(household_id: str) -> List[EnergyRecommendation]:
    """Generate prioritised, assumption-explicit recommendations using deterministic tariffs."""
    profile = get_or_create_profile(household_id)
    nilm = disaggregate_household_load(household_id)
    tariff_key = profile.preferences.tariff_key
    tariff = OFFICIAL_TARIFF_REGISTRY.get(tariff_key, OFFICIAL_TARIFF_REGISTRY["MAHARASHTRA_MSEDCL_DOMESTIC"])
    tariff_order = tariff["tariff_order_id"]

    monthly_kwh = profile.baseline.monthly_baseline_kwh if profile.baseline else 320.0
    baseline_bill = bill_for_tariff_key(monthly_kwh, tariff_key)
    marginal_rate = float(tariff["slabs"][-1]["rate"]) if monthly_kwh > 300 else float(tariff["slabs"][1]["rate"])
    tod_surcharge_frac = float(tariff.get("tod_peak_surcharge_percent", 25.0)) / 100.0 if profile.preferences.tod_opted_in else 0.0

    recs: List[EnergyRecommendation] = []
    app_map = {a.appliance_id: a for a in nilm.appliances}

    if profile.has_geyser and "water_heater" in app_map:
        kwh_shift = min(app_map["water_heater"].estimated_monthly_kwh * 0.5, 36.0)
        savings_inr = round(kwh_shift * marginal_rate * max(0.15, tod_surcharge_frac), 2)
        practicality = 0.88
        priority = round(min(100.0, (savings_inr / 300.0) * 60.0 + practicality * 40.0), 1)
        recs.append(
            EnergyRecommendation(
                recommendation_id="rec_shift_geyser",
                title="Shift Water Heater Outside Peak Window (18:00–22:00)",
                category="load_shifting",
                appliance_id="water_heater",
                recommended_action="Run storage geyser between 05:30–07:00 or after 22:00 instead of evening peak.",
                estimated_monthly_savings_inr=savings_inr,
                estimated_monthly_savings_kwh=round(kwh_shift * 0.1, 2),
                practicality_score=practicality,
                priority_score=priority,
                assumptions=[
                    f"Tariff order {tariff_order} marginal rate ₹{marginal_rate:.2f}/kWh.",
                    f"ToD peak surcharge factor {tod_surcharge_frac * 100:.0f}% applied to shifted evening cycles.",
                    "Assumes 50% of geyser cycles currently occur during evening peak.",
                ],
                tariff_order_ref=tariff_order,
            )
        )

    if profile.has_ac and "air_conditioner" in app_map:
        ac_kwh = app_map["air_conditioner"].estimated_monthly_kwh
        saved_kwh = round(max(12.0, ac_kwh * 0.14), 2)
        after_bill = bill_for_tariff_key(max(0.0, monthly_kwh - saved_kwh), tariff_key)
        savings_inr = round(max(0.0, baseline_bill - after_bill), 2)
        practicality = 0.82 if profile.preferences.comfort_priority != "comfort_first" else 0.55
        priority = round(min(100.0, (savings_inr / 400.0) * 60.0 + practicality * 40.0), 1)
        recs.append(
            EnergyRecommendation(
                recommendation_id="rec_ac_setpoint",
                title="Raise AC Setpoint by 1–2°C (24°C–25°C) During Afternoon/Evening",
                category="thermostat",
                appliance_id="air_conditioner",
                recommended_action="Set AC thermostat to 24°C–25°C and pair with ceiling fan circulation.",
                estimated_monthly_savings_inr=savings_inr,
                estimated_monthly_savings_kwh=saved_kwh,
                practicality_score=practicality,
                priority_score=priority,
                assumptions=[
                    "14% AC cooling energy reduction per 1.5°C setpoint increase (BEE standard guideline).",
                    f"Deterministic progressive slab difference under {tariff_order}.",
                ],
                tariff_order_ref=tariff_order,
            )
        )

    if "washing_machine" in app_map:
        wm_kwh = min(app_map["washing_machine"].estimated_monthly_kwh, 24.0)
        savings_inr = round(wm_kwh * marginal_rate * max(0.15, tod_surcharge_frac), 2)
        practicality = 0.92
        priority = round(min(100.0, (savings_inr / 250.0) * 60.0 + practicality * 40.0), 1)
        recs.append(
            EnergyRecommendation(
                recommendation_id="rec_shift_laundry",
                title="Schedule Washing Machine in Morning Off-Peak Window",
                category="load_shifting",
                appliance_id="washing_machine",
                recommended_action="Shift laundry cycles to 07:00–11:00 off-peak hours.",
                estimated_monthly_savings_inr=savings_inr,
                estimated_monthly_savings_kwh=0.0,
                practicality_score=practicality,
                priority_score=priority,
                assumptions=[
                    "Total kWh unchanged; savings arise from avoiding ToD peak surcharge.",
                    f"Tariff order {tariff_order}.",
                ],
                tariff_order_ref=tariff_order,
            )
        )

    if profile.has_ev and "ev_charger_home" in app_map:
        ev_kwh = app_map["ev_charger_home"].estimated_monthly_kwh * 0.6
        savings_inr = round(ev_kwh * marginal_rate * max(0.20, tod_surcharge_frac), 2)
        practicality = 0.95
        priority = round(min(100.0, (savings_inr / 500.0) * 60.0 + practicality * 40.0), 1)
        recs.append(
            EnergyRecommendation(
                recommendation_id="rec_ev_overnight",
                title="Defer Home EV Charging to Overnight Window (23:00–05:00)",
                category="load_shifting",
                appliance_id="ev_charger_home",
                recommended_action="Use delayed-start timer to charge EV after 23:00.",
                estimated_monthly_savings_inr=savings_inr,
                estimated_monthly_savings_kwh=0.0,
                practicality_score=practicality,
                priority_score=priority,
                assumptions=[
                    "60% of EV charging shifted out of 18:00–22:00 peak window.",
                    f"Tariff order {tariff_order}.",
                ],
                tariff_order_ref=tariff_order,
            )
        )

    recs.sort(key=lambda r: r.priority_score, reverse=True)
    return recs


def simulate_recommendations(req: RecommendationSimulationRequest) -> RecommendationSimulationResult:
    """Simulate applying selected recommendations before taking any action."""
    profile = get_or_create_profile(req.household_id)
    tariff_key = profile.preferences.tariff_key
    monthly_kwh = profile.baseline.monthly_baseline_kwh if profile.baseline else 320.0
    baseline_bill = bill_for_tariff_key(monthly_kwh, tariff_key)

    all_recs = {r.recommendation_id: r for r in generate_recommendations(req.household_id)}
    selected = [all_recs[rid] for rid in req.recommendation_ids if rid in all_recs]

    kwh_saved = sum(r.estimated_monthly_savings_kwh for r in selected) + req.custom_thermostat_reduction_kwh
    kwh_saved = min(monthly_kwh, round(kwh_saved, 2))
    sim_kwh = round(monthly_kwh - kwh_saved, 2)

    bill_after_kwh = bill_for_tariff_key(sim_kwh, tariff_key)
    shift_inr_saved = sum(
        r.estimated_monthly_savings_inr for r in selected if r.category == "load_shifting"
    )
    sim_bill = round(max(0.0, bill_after_kwh - shift_inr_saved), 2)
    total_inr_saved = round(max(0.0, baseline_bill - sim_bill), 2)

    assumptions = []
    for r in selected:
        assumptions.extend(r.assumptions)
    if req.custom_thermostat_reduction_kwh > 0:
        assumptions.append(f"Custom thermostat reduction of {req.custom_thermostat_reduction_kwh:.1f} kWh/month applied.")

    return RecommendationSimulationResult(
        household_id=req.household_id,
        baseline_monthly_kwh=monthly_kwh,
        simulated_monthly_kwh=sim_kwh,
        baseline_monthly_bill_inr=baseline_bill,
        simulated_monthly_bill_inr=sim_bill,
        estimated_savings_inr=total_inr_saved,
        estimated_savings_kwh=kwh_saved,
        within_budget_after=sim_bill <= profile.targets.monthly_budget_inr,
        selected_recommendations=[r.recommendation_id for r in selected],
        assumptions=assumptions,
    )


def record_realised_savings(payload: RealisedSavingsInput) -> RealisedSavingsRecord:
    """Record verified realised savings vs. estimated savings for evaluation."""
    ratio = round(
        (payload.realised_savings_inr / payload.estimated_savings_inr)
        if payload.estimated_savings_inr > 0
        else 1.0,
        3,
    )
    variance = round(payload.realised_savings_inr - payload.estimated_savings_inr, 2)
    rec = RealisedSavingsRecord(
        household_id=payload.household_id,
        period_label=payload.period_label,
        estimated_savings_inr=payload.estimated_savings_inr,
        realised_savings_inr=payload.realised_savings_inr,
        estimated_savings_kwh=payload.estimated_savings_kwh,
        realised_savings_kwh=payload.realised_savings_kwh,
        realisation_ratio=ratio,
        variance_inr=variance,
    )
    records = _load_savings_records()
    records.append(rec.model_dump())
    _save_savings_records(records)
    return rec


def get_savings_evaluation_summary(household_id: str | None = None) -> Dict[str, Any]:
    """Evaluate recommendation accuracy across recorded estimated vs realised outcomes."""
    records = _load_savings_records()
    if household_id:
        records = [r for r in records if r.get("household_id") == household_id]
    if not records:
        return {
            "total_records": 0,
            "mean_realisation_ratio": None,
            "mae_inr": None,
            "total_estimated_inr": 0.0,
            "total_realised_inr": 0.0,
            "records": [],
        }

    total_est = sum(r["estimated_savings_inr"] for r in records)
    total_real = sum(r["realised_savings_inr"] for r in records)
    mae = sum(abs(r["realised_savings_inr"] - r["estimated_savings_inr"]) for r in records) / len(records)
    mean_ratio = sum(r["realisation_ratio"] for r in records) / len(records)

    return {
        "total_records": len(records),
        "mean_realisation_ratio": round(mean_ratio, 3),
        "mae_inr": round(mae, 2),
        "total_estimated_inr": round(total_est, 2),
        "total_realised_inr": round(total_real, 2),
        "records": records[-20:],
    }
