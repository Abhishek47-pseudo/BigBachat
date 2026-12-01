"""Typed AI Tool Interface Service (Phase 21 Step 21.1).

Provides a single, strongly-typed execution gateway between AI/agent layers
and deterministic backend services (telemetry, forecasting, billing, anomaly
detection, and smart-meter readings).
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List

from schemas.ai_tools import (
    AnomalyToolInput,
    BillingToolInput,
    DemandToolInput,
    ForecastToolInput,
    MeterToolInput,
    NumericFact,
    ToolExecutionResult,
)


class AIToolInterface:
    """Typed tool facade separating LLM reasoning from backend calculations."""

    @staticmethod
    def get_tool_schemas() -> Dict[str, Any]:
        """Return JSON schemas for all registered typed AI tools."""
        return {
            "get_live_demand": DemandToolInput.model_json_schema(),
            "get_demand_forecast": ForecastToolInput.model_json_schema(),
            "calculate_deterministic_bill": BillingToolInput.model_json_schema(),
            "detect_demand_anomaly": AnomalyToolInput.model_json_schema(),
            "get_meter_telemetry": MeterToolInput.model_json_schema(),
        }

    @staticmethod
    def get_live_demand(params: DemandToolInput) -> ToolExecutionResult:
        """Retrieve live demand directly from TelemetryService."""
        try:
            from services.telemetry import TelemetryService

            resp = TelemetryService.get_live_demand(
                meter_id=params.meter_id, force_null=params.force_null
            )
            if resp.status != "AVAILABLE" or not resp.current_demand:
                return ToolExecutionResult(
                    tool_name="get_live_demand",
                    status="UNAVAILABLE",
                    source_id="telemetry-service",
                    data={"status": resp.status, "message": resp.message},
                    error=resp.message or "Live demand telemetry is unavailable.",
                )

            meas = resp.current_demand
            facts: List[NumericFact] = [
                NumericFact(
                    key="current_demand",
                    value=float(meas.value),
                    unit=meas.unit,
                    source_id=meas.source or "telemetry-service",
                )
            ]
            if resp.baseline_demand:
                facts.append(
                    NumericFact(
                        key="baseline_demand",
                        value=float(resp.baseline_demand.value),
                        unit=resp.baseline_demand.unit,
                        source_id=resp.baseline_demand.source or "telemetry-service",
                    )
                )
            if resp.delta:
                facts.append(
                    NumericFact(
                        key="demand_delta_pct",
                        value=float(resp.delta.percent_change),
                        unit="%",
                        source_id="deterministic-delta",
                    )
                )

            status = "SIMULATED" if getattr(meas, "is_simulated", False) else "VERIFIED"
            return ToolExecutionResult(
                tool_name="get_live_demand",
                status=status,
                source_id=meas.source or "telemetry-service",
                data_freshness_timestamp=meas.timestamp.isoformat()
                if hasattr(meas.timestamp, "isoformat")
                else str(meas.timestamp),
                data=resp.model_dump(mode="json"),
                numeric_facts=facts,
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name="get_live_demand",
                status="UNAVAILABLE",
                source_id="telemetry-service",
                error=str(exc),
            )

    @staticmethod
    def get_demand_forecast(params: ForecastToolInput) -> ToolExecutionResult:
        """Retrieve demand forecast directly from the forecasting service."""
        try:
            from services.forecasting import get_forecast_dataset

            fc = get_forecast_dataset(params.horizon)
            summary = fc.get("summary", {})
            peak_mw = summary.get("peakMW")
            avg_mw = summary.get("averageMW")
            change_pct = summary.get("changePercent")

            if peak_mw is None and avg_mw is None:
                return ToolExecutionResult(
                    tool_name="get_demand_forecast",
                    status="UNAVAILABLE",
                    source_id="forecasting-service",
                    error="Forecast summary unavailable.",
                )

            facts: List[NumericFact] = []
            if peak_mw is not None:
                facts.append(
                    NumericFact(
                        key="forecast_peak_mw",
                        value=float(peak_mw),
                        unit="MW",
                        source_id="xgboost-forecaster",
                    )
                )
            if avg_mw is not None:
                facts.append(
                    NumericFact(
                        key="forecast_average_mw",
                        value=float(avg_mw),
                        unit="MW",
                        source_id="xgboost-forecaster",
                    )
                )
            if change_pct is not None:
                facts.append(
                    NumericFact(
                        key="forecast_change_pct",
                        value=float(change_pct),
                        unit="%",
                        source_id="xgboost-forecaster",
                    )
                )

            return ToolExecutionResult(
                tool_name="get_demand_forecast",
                status="ESTIMATED",
                source_id="xgboost-forecaster",
                data_freshness_timestamp=fc.get(
                    "generatedAt", datetime.now(timezone.utc).isoformat()
                ),
                data={"horizon": params.horizon, "summary": summary},
                numeric_facts=facts,
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name="get_demand_forecast",
                status="UNAVAILABLE",
                source_id="forecasting-service",
                error=str(exc),
            )

    @staticmethod
    def calculate_deterministic_bill(params: BillingToolInput) -> ToolExecutionResult:
        """Execute deterministic bill calculation via bill_calculator."""
        try:
            from services.bill_calculator import calculate_residential_bill_deterministic

            breakdown = calculate_residential_bill_deterministic(
                units_kwh=params.units_kwh,
                sanctioned_load_kw=params.sanctioned_load_kw,
                state=params.state,
                discom=params.discom,
            )
            facts = [
                NumericFact(
                    key="total_bill_inr",
                    value=float(breakdown.total_bill_inr),
                    unit="INR",
                    source_id="deterministic-bill-calculator",
                ),
                NumericFact(
                    key="energy_charges_inr",
                    value=float(breakdown.energy_charges),
                    unit="INR",
                    source_id="deterministic-bill-calculator",
                ),
                NumericFact(
                    key="fixed_charges_inr",
                    value=float(breakdown.fixed_charges),
                    unit="INR",
                    source_id="deterministic-bill-calculator",
                ),
                NumericFact(
                    key="taxes_and_duty_inr",
                    value=float(breakdown.taxes_and_duty),
                    unit="INR",
                    source_id="deterministic-bill-calculator",
                ),
            ]
            return ToolExecutionResult(
                tool_name="calculate_deterministic_bill",
                status="VERIFIED",
                source_id="deterministic-bill-calculator",
                data=breakdown.model_dump(mode="json"),
                numeric_facts=facts,
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name="calculate_deterministic_bill",
                status="UNAVAILABLE",
                source_id="deterministic-bill-calculator",
                error=str(exc),
            )

    @staticmethod
    def detect_demand_anomaly(params: AnomalyToolInput) -> ToolExecutionResult:
        """Run actual Isolation Forest / statistical anomaly detector."""
        try:
            from services.anomaly_detection import detect_anomalies

            payload = {
                "demand_mw": params.demand_mw,
                "rolling_mean_24h": params.expected_mw,
                "rolling_std_24h": params.rolling_std_24h,
                "hour": params.hour,
                "day_of_week": params.day_of_week,
            }
            result = detect_anomalies(payload)
            if not isinstance(result, dict):
                return ToolExecutionResult(
                    tool_name="detect_demand_anomaly",
                    status="UNAVAILABLE",
                    source_id="isolation-forest-detector",
                    error="Unexpected anomaly detector output format.",
                )

            facts: List[NumericFact] = []
            if "anomaly_score" in result:
                facts.append(
                    NumericFact(
                        key="anomaly_score",
                        value=float(result["anomaly_score"]),
                        unit="score",
                        source_id="isolation-forest-detector",
                    )
                )
            if "z_score" in result:
                facts.append(
                    NumericFact(
                        key="z_score",
                        value=float(result["z_score"]),
                        unit="sigma",
                        source_id="isolation-forest-detector",
                    )
                )
            return ToolExecutionResult(
                tool_name="detect_demand_anomaly",
                status="VERIFIED",
                source_id="isolation-forest-detector",
                data=result,
                numeric_facts=facts,
            )
        except Exception as exc:
            return ToolExecutionResult(
                tool_name="detect_demand_anomaly",
                status="UNAVAILABLE",
                source_id="isolation-forest-detector",
                error=str(exc),
            )

    @staticmethod
    def get_meter_telemetry(params: MeterToolInput) -> ToolExecutionResult:
        """Retrieve latest smart meter instantaneous reading from database."""
        try:
            from database import InstantaneousReading, SessionLocal

            db = SessionLocal()
            try:
                query = db.query(InstantaneousReading)
                if params.meter_id:
                    query = query.filter(
                        InstantaneousReading.meter_id == params.meter_id
                    )
                reading = query.order_by(InstantaneousReading.timestamp.desc()).first()
                if not reading:
                    return ToolExecutionResult(
                        tool_name="get_meter_telemetry",
                        status="UNAVAILABLE",
                        source_id="smart-meter-db",
                        error="No meter readings found.",
                    )

                facts = [
                    NumericFact(
                        key="voltage",
                        value=float(reading.voltage),
                        unit="V",
                        source_id=f"meter:{reading.meter_id}",
                    ),
                    NumericFact(
                        key="power_factor",
                        value=float(reading.power_factor),
                        unit="pf",
                        source_id=f"meter:{reading.meter_id}",
                    ),
                    NumericFact(
                        key="active_power_kw",
                        value=float(reading.active_power_kw),
                        unit="kW",
                        source_id=f"meter:{reading.meter_id}",
                    ),
                ]
                return ToolExecutionResult(
                    tool_name="get_meter_telemetry",
                    status="VERIFIED",
                    source_id=f"meter:{reading.meter_id}",
                    data_freshness_timestamp=reading.timestamp.isoformat()
                    if hasattr(reading.timestamp, "isoformat")
                    else str(reading.timestamp),
                    data={
                        "meter_id": reading.meter_id,
                        "voltage": reading.voltage,
                        "power_factor": reading.power_factor,
                        "active_power_kw": reading.active_power_kw,
                        "tamper_detected": bool(reading.tamper_detected),
                    },
                    numeric_facts=facts,
                )
            finally:
                db.close()
        except Exception as exc:
            return ToolExecutionResult(
                tool_name="get_meter_telemetry",
                status="UNAVAILABLE",
                source_id="smart-meter-db",
                error=str(exc),
            )
