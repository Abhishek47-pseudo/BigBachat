"""Step 24.2 — Weather & Environmental Integration Service."""

from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import httpx
import numpy as np

from schemas.integrations import (
    IntegrationDescriptor,
    IntegrationPermission,
    WeatherAlignedPoint,
    WeatherObservation,
)
from services.integrations.base import (
    ExternalIntegrationAdapter,
    execute_with_reliability,
    get_health_monitor,
)


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


class OpenMeteoWeatherAdapter(ExternalIntegrationAdapter):
    """Weather provider adapter backed by Open-Meteo Forecast API."""

    INTEGRATION_ID = "open_meteo_weather"

    def __init__(self, timeout_seconds: float = 8.0, max_retries: int = 2) -> None:
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        get_health_monitor().register(self.descriptor())

    def descriptor(self) -> IntegrationDescriptor:
        return IntegrationDescriptor(
            integration_id=self.INTEGRATION_ID,
            name="Open-Meteo Weather Provider",
            category="weather",
            source="https://api.open-meteo.com/v1/forecast",
            documentation="Retrieves hourly temperature, apparent temperature, humidity, cloud cover, and wind speed.",
            refresh_interval_minutes=60,
            freshness_policy_minutes=90,
            permissions=[IntegrationPermission.READ_ONLY],
            timeout_seconds=self._timeout,
            max_retries=self._max_retries,
        )

    def fetch_hourly_weather(
        self,
        latitude: float = 27.4924,
        longitude: float = 77.6737,
        hours: int = 24,
        simulate_failure: bool = False,
    ) -> Dict[str, Any]:
        """Fetch hourly weather observations. Never fabricates data on failure."""
        def _call() -> List[WeatherObservation]:
            if simulate_failure:
                raise ConnectionError("Simulated weather provider outage")
            params = {
                "latitude": latitude,
                "longitude": longitude,
                "hourly": "temperature_2m,apparent_temperature,relative_humidity_2m,cloud_cover,wind_speed_10m,weather_code",
                "forecast_days": max(1, min(7, math.ceil(hours / 24))),
                "timezone": "UTC",
            }
            resp = httpx.get(
                "https://api.open-meteo.com/v1/forecast",
                params=params,
                timeout=self._timeout,
            )
            resp.raise_for_status()
            data = resp.json()
            hourly = data.get("hourly") or {}
            times = hourly.get("time") or []
            temps = hourly.get("temperature_2m") or []
            app_temps = hourly.get("apparent_temperature") or []
            hums = hourly.get("relative_humidity_2m") or []
            clouds = hourly.get("cloud_cover") or []
            winds = hourly.get("wind_speed_10m") or []
            codes = hourly.get("weather_code") or []

            obs: List[WeatherObservation] = []
            for idx, t in enumerate(times[:hours]):
                iso_t = t if "T" in t and ("+" in t or "Z" in t) else f"{t}:00+00:00" if len(t) == 16 else t
                obs.append(
                    WeatherObservation(
                        timestamp=iso_t,
                        temperature_c=temps[idx] if idx < len(temps) else None,
                        apparent_temperature_c=app_temps[idx] if idx < len(app_temps) else None,
                        humidity_pct=hums[idx] if idx < len(hums) else None,
                        cloud_cover_pct=clouds[idx] if idx < len(clouds) else None,
                        wind_speed_kmh=winds[idx] if idx < len(winds) else None,
                        weather_code=codes[idx] if idx < len(codes) else None,
                        source="open_meteo",
                        data_type="forecast",
                    )
                )
            return obs

        ok, observations, err = execute_with_reliability(
            self.INTEGRATION_ID,
            _call,
            max_retries=self._max_retries,
        )
        if not ok or observations is None:
            return {
                "status": "UNAVAILABLE",
                "provider": "open_meteo",
                "latitude": latitude,
                "longitude": longitude,
                "observations": [],
                "error_message": f"Weather provider unavailable: {err}. No values fabricated.",
            }

        return {
            "status": "AVAILABLE",
            "provider": "open_meteo",
            "latitude": latitude,
            "longitude": longitude,
            "count": len(observations),
            "observations": [o.model_dump() for o in observations],
            "error_message": None,
        }


def align_weather_with_demand(
    demand_points: List[Dict[str, Any]],
    weather_observations: List[WeatherObservation],
    max_delta_minutes: int = 60,
) -> List[WeatherAlignedPoint]:
    """Align weather observations to electricity demand timestamps."""
    parsed_weather = [(_parse_iso(w.timestamp), w) for w in weather_observations]
    aligned: List[WeatherAlignedPoint] = []

    for pt in demand_points:
        d_ts = str(pt["timestamp"])
        d_val = float(pt["demand_mw"])
        d_dt = _parse_iso(d_ts)

        best_obs: Optional[WeatherObservation] = None
        best_diff_min = float("inf")
        for w_dt, w_obs in parsed_weather:
            diff_min = abs((d_dt - w_dt).total_seconds()) / 60.0
            if diff_min < best_diff_min:
                best_diff_min = diff_min
                best_obs = w_obs

        if best_obs is not None and best_diff_min <= max_delta_minutes:
            status = "exact" if best_diff_min < 1.0 else "nearest_hour"
            aligned.append(
                WeatherAlignedPoint(
                    demand_timestamp=d_ts,
                    demand_mw=d_val,
                    weather_timestamp=best_obs.timestamp,
                    temperature_c=best_obs.temperature_c,
                    humidity_pct=best_obs.humidity_pct,
                    alignment_status=status,
                )
            )
        else:
            aligned.append(
                WeatherAlignedPoint(
                    demand_timestamp=d_ts,
                    demand_mw=d_val,
                    weather_timestamp=None,
                    temperature_c=None,
                    humidity_pct=None,
                    alignment_status="unavailable",
                )
            )
    return aligned


def evaluate_weather_forecast_impact(aligned_points: List[WeatherAlignedPoint]) -> Dict[str, Any]:
    """Compare simple chronological forecast accuracy with and without weather covariates."""
    valid = [p for p in aligned_points if p.alignment_status != "unavailable" and p.temperature_c is not None]
    if len(valid) < 8:
        return {
            "status": "INSUFFICIENT_DATA",
            "sample_count": len(valid),
            "message": "At least 8 aligned demand-weather observations are required for comparison.",
        }

    split = max(4, int(len(valid) * 0.7))
    if split >= len(valid):
        split = len(valid) - 2

    hours = np.array([_parse_iso(p.demand_timestamp).hour for p in valid], dtype=float)
    sin_h = np.sin(2 * np.pi * hours / 24.0)
    cos_h = np.cos(2 * np.pi * hours / 24.0)
    temps = np.array([float(p.temperature_c) for p in valid], dtype=float)
    hums = np.array([float(p.humidity_pct if p.humidity_pct is not None else 50.0) for p in valid], dtype=float)
    y = np.array([float(p.demand_mw) for p in valid], dtype=float)

    X_base = np.column_stack([np.ones(len(valid)), sin_h, cos_h])
    X_weather = np.column_stack([np.ones(len(valid)), sin_h, cos_h, temps, hums])

    def _fit_eval(X: np.ndarray) -> Dict[str, float]:
        X_tr, X_te = X[:split], X[split:]
        y_tr, y_te = y[:split], y[split:]
        coef, *_ = np.linalg.lstsq(X_tr, y_tr, rcond=None)
        preds = X_te @ coef
        mae = float(np.mean(np.abs(y_te - preds)))
        rmse = float(np.sqrt(np.mean((y_te - preds) ** 2)))
        return {"mae": round(mae, 3), "rmse": round(rmse, 3)}

    base_metrics = _fit_eval(X_base)
    weather_metrics = _fit_eval(X_weather)
    improvement_pct = 0.0
    if base_metrics["mae"] > 0:
        improvement_pct = round(((base_metrics["mae"] - weather_metrics["mae"]) / base_metrics["mae"]) * 100.0, 2)

    return {
        "status": "COMPLETED",
        "sample_count": len(valid),
        "train_count": split,
        "test_count": len(valid) - split,
        "without_weather": base_metrics,
        "with_weather": weather_metrics,
        "mae_improvement_pct": improvement_pct,
    }


_weather_adapter_singleton: Optional[OpenMeteoWeatherAdapter] = None


def get_weather_adapter() -> OpenMeteoWeatherAdapter:
    global _weather_adapter_singleton
    if _weather_adapter_singleton is None:
        _weather_adapter_singleton = OpenMeteoWeatherAdapter()
    return _weather_adapter_singleton
