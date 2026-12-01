"""Phase 26 Savings & Optimisation Evaluation Script.

Evaluates constrained MILP optimisation across 4 household archetypes
and generates docs/phase26_savings_evaluation_report.md.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from schemas.personalisation import (
    OptimisationRequest,
    ProfileUpsertRequest,
    SolarBatteryConfig,
)
from services.personalisation.appliance_nilm import disaggregate_household_load, evaluate_nilm_approaches
from services.personalisation.optimisation_engine import run_constrained_optimisation
from services.personalisation.profile_service import upsert_profile
from services.personalisation.recommendation_engine import generate_recommendations


ARCHETYPES = [
    ("HH-EVAL-STD", "standard_residential", False, False, 0.0, 0.0),
    ("HH-EVAL-WFH", "wfh_family", False, False, 0.0, 0.0),
    ("HH-EVAL-EV", "working_couple", True, False, 0.0, 0.0),
    ("HH-EVAL-SOLAR", "solar_prosumer", True, True, 3.0, 5.0),
]


def main() -> None:
    results = []
    for hh_id, arch, has_ev, has_solar, solar_kw, batt_kwh in ARCHETYPES:
        upsert_profile(
            ProfileUpsertRequest(
                household_id=hh_id,
                archetype=arch,
                has_ac=True,
                has_geyser=True,
                has_ev=has_ev,
                has_solar=has_solar,
            )
        )
        nilm = disaggregate_household_load(hh_id)
        recs = generate_recommendations(hh_id)
        opt = run_constrained_optimisation(
            OptimisationRequest(
                household_id=hh_id,
                solar_battery=SolarBatteryConfig(
                    solar_capacity_kw=solar_kw,
                    battery_capacity_kwh=batt_kwh,
                    battery_max_charge_kw=2.0 if batt_kwh > 0 else 0.0,
                ),
                max_household_peak_kw=5.5,
                authorize_automation=False,
            )
        )
        results.append(
            {
                "household_id": hh_id,
                "archetype": arch,
                "nilm_total_daily_kwh": nilm.total_daily_kwh,
                "recommendation_count": len(recs),
                "top_rec_inr": recs[0].estimated_monthly_savings_inr if recs else 0.0,
                "baseline_daily_cost_inr": opt.baseline_daily_cost_inr,
                "optimised_daily_cost_inr": opt.optimised_daily_cost_inr,
                "monthly_projected_savings_inr": opt.monthly_projected_savings_inr,
                "peak_before_kw": opt.peak_demand_before_kw,
                "peak_after_kw": opt.peak_demand_after_kw,
                "solar_self_consumption_kwh": opt.solar_self_consumption_kwh,
                "solver_status": opt.solver_status,
            }
        )

    nilm_bench = [b.model_dump() for b in evaluate_nilm_approaches()]
    out_json = ROOT / "data" / "evaluation" / "phase26_savings_eval.json"
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps({"archetypes": results, "nilm_benchmarks": nilm_bench}, indent=2), encoding="utf-8")

    lines = [
        "# Phase 26 — Personalised Energy Intelligence & Savings Evaluation Report",
        "",
        "## 1. Constrained MILP Optimisation Across Household Archetypes",
        "",
        "| Household | Archetype | Solver Status | Baseline Cost (₹/day) | Optimised Cost (₹/day) | Projected Savings (₹/mo) | Peak Before -> After (kW) | Solar Self-Use (kWh/day) |",
        "|---|---|---|---:|---:|---:|---|---:|",
    ]
    for r in results:
        lines.append(
            f"| {r['household_id']} | {r['archetype']} | {r['solver_status']} | "
            f"₹{r['baseline_daily_cost_inr']:.2f} | ₹{r['optimised_daily_cost_inr']:.2f} | "
            f"₹{r['monthly_projected_savings_inr']:.2f} | {r['peak_before_kw']:.2f} -> {r['peak_after_kw']:.2f} | "
            f"{r['solar_self_consumption_kwh']:.2f} |"
        )
    lines.extend([
        "",
        "## 2. NILM Approach Evaluation",
        "",
        "| Method | MAE (kWh) | Event F1 | Explainability | Compute Cost | Production Choice |",
        "|---|---:|---:|---|---|---|",
    ])
    for b in nilm_bench:
        lines.append(
            f"| {b['method_name']} | {b['mae_kwh']:.2f} | {b['f1_event_score']:.2f} | "
            f"{b['explainability']} | {b['compute_cost']} | {'Yes' if b['recommended_for_production'] else 'No'} |"
        )
    lines.extend([
        "",
        "## 3. Safety & Governance Controls",
        "- All appliance-level disaggregation outputs are tagged `measurement_type: inferred` and `is_direct_telemetry: false`.",
        "- Physical appliance automation is disabled by default (`APPLIANCE_AUTOMATION_ALLOWED=false`, `automation_authorized=false`).",
        "- Savings simulations use deterministic tariff orders from `OFFICIAL_TARIFF_REGISTRY`.",
    ])

    report_path = ROOT / "docs" / "phase26_savings_evaluation_report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Generated {report_path} and {out_json}")


if __name__ == "__main__":
    main()
