"""Steps 24.3 & 24.4 — Provider-Independent Telemetry Gateway & Smart-Meter Prototype."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from schemas.integrations import (
    CanonicalMeterReading,
    DeviceRegistration,
    DeviceRegistrationRequest,
    IntegrationDescriptor,
    IntegrationPermission,
)
from services.integrations.base import (
    ExternalIntegrationAdapter,
    execute_with_reliability,
    get_health_monitor,
)


class TelemetryProviderAdapter(ABC):
    """Provider-independent adapter converting raw meter payloads to CanonicalMeterReading."""

    @abstractmethod
    def protocol_name(self) -> str:
        """Protocol identifier."""

    @abstractmethod
    def parse_payload(self, raw_payload: Dict[str, Any], device: DeviceRegistration) -> CanonicalMeterReading:
        """Normalize raw vendor payload into CanonicalMeterReading."""


class SimulatedMeterAdapter(TelemetryProviderAdapter):
    def protocol_name(self) -> str:
        return "simulated"

    def parse_payload(self, raw_payload: Dict[str, Any], device: DeviceRegistration) -> CanonicalMeterReading:
        return CanonicalMeterReading(
            device_id=device.device_id,
            provider=device.provider,
            environment="simulated",
            timestamp=str(raw_payload.get("timestamp") or datetime.now(timezone.utc).isoformat()),
            energy_kwh=float(raw_payload["energy_kwh"]),
            power_kw=float(raw_payload["power_kw"]),
            voltage_v=raw_payload.get("voltage_v", 230.0),
            current_a=raw_payload.get("current_a"),
            power_factor=raw_payload.get("power_factor", 0.96),
            frequency_hz=raw_payload.get("frequency_hz", 50.0),
            interval_minutes=int(raw_payload.get("interval_minutes", 15)),
        )


class RestWebhookMeterAdapter(TelemetryProviderAdapter):
    def protocol_name(self) -> str:
        return "rest_webhook"

    def parse_payload(self, raw_payload: Dict[str, Any], device: DeviceRegistration) -> CanonicalMeterReading:
        return CanonicalMeterReading(
            device_id=device.device_id,
            provider=device.provider,
            environment=device.environment,
            timestamp=str(raw_payload["ts"]),
            energy_kwh=float(raw_payload["kwh"]),
            power_kw=float(raw_payload["kw"]),
            voltage_v=raw_payload.get("v_rms"),
            current_a=raw_payload.get("i_rms"),
            power_factor=raw_payload.get("pf"),
            frequency_hz=raw_payload.get("hz"),
            interval_minutes=int(raw_payload.get("interval_min", 15)),
        )


class SmartMeterProtocolAdapter(TelemetryProviderAdapter):
    """Step 24.4 prototype adapter for DLMS/COSEM, MQTT-JSON, and Modbus-TCP gateways."""

    def __init__(self, protocol: str = "dlms_cosem") -> None:
        self._protocol = protocol

    def protocol_name(self) -> str:
        return self._protocol

    def parse_payload(self, raw_payload: Dict[str, Any], device: DeviceRegistration) -> CanonicalMeterReading:
        # Support OBIS-style keys (1-0:1.8.0 for active energy kWh, 1-0:1.7.0 for power kW) or normalized keys
        energy_kwh = raw_payload.get("1-0:1.8.0", raw_payload.get("energy_kwh"))
        power_kw = raw_payload.get("1-0:1.7.0", raw_payload.get("power_kw"))
        if energy_kwh is None or power_kw is None:
            raise ValueError("Smart meter payload missing required energy_kwh / power_kw registers.")

        return CanonicalMeterReading(
            device_id=device.device_id,
            provider=device.provider,
            environment=device.environment,
            timestamp=str(raw_payload.get("timestamp") or datetime.now(timezone.utc).isoformat()),
            energy_kwh=float(energy_kwh),
            power_kw=float(power_kw),
            voltage_v=raw_payload.get("1-0:32.7.0", raw_payload.get("voltage_v")),
            current_a=raw_payload.get("1-0:31.7.0", raw_payload.get("current_a")),
            power_factor=raw_payload.get("1-0:13.7.0", raw_payload.get("power_factor")),
            frequency_hz=raw_payload.get("1-0:14.7.0", raw_payload.get("frequency_hz")),
            interval_minutes=int(raw_payload.get("interval_minutes", 15)),
        )


class TelemetryGatewayService(ExternalIntegrationAdapter):
    """Provider-independent telemetry gateway with device auth, validation, and environment isolation."""

    INTEGRATION_ID = "telemetry_gateway"

    def __init__(
        self,
        store_path: Optional[str] = None,
        pilot_max_live_devices: int = 10,
        freshness_minutes: int = 15,
    ) -> None:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        self._store_path = store_path or os.path.join(root, "data", "integrations", "telemetry_devices.json")
        self._pilot_max_live_devices = pilot_max_live_devices
        self._freshness_minutes = freshness_minutes
        self._devices: Dict[str, Dict[str, Any]] = {}
        self._recent_timestamps: Dict[str, set] = {}
        self._adapters: Dict[str, TelemetryProviderAdapter] = {
            "simulated": SimulatedMeterAdapter(),
            "rest_webhook": RestWebhookMeterAdapter(),
            "dlms_cosem": SmartMeterProtocolAdapter("dlms_cosem"),
            "mqtt_json": SmartMeterProtocolAdapter("mqtt_json"),
            "modbus_tcp": SmartMeterProtocolAdapter("modbus_tcp"),
        }
        get_health_monitor().register(self.descriptor())
        self._load()

    def descriptor(self) -> IntegrationDescriptor:
        return IntegrationDescriptor(
            integration_id=self.INTEGRATION_ID,
            name="Provider-Independent Telemetry Gateway",
            category="telemetry",
            source="Simulated & Smart-Meter Protocol Adapters (DLMS/COSEM, MQTT, REST)",
            documentation="Normalizes, authenticates, and validates incoming meter readings with strict simulated/live separation.",
            refresh_interval_minutes=15,
            freshness_policy_minutes=self._freshness_minutes,
            permissions=[IntegrationPermission.READ_ONLY, IntegrationPermission.INGEST],
            timeout_seconds=5.0,
            max_retries=1,
        )

    def _load(self) -> None:
        if os.path.exists(self._store_path):
            try:
                with open(self._store_path, "r", encoding="utf-8") as f:
                    self._devices = json.load(f)
            except Exception:
                self._devices = {}

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._store_path), exist_ok=True)
        with open(self._store_path, "w", encoding="utf-8") as f:
            json.dump(self._devices, f, indent=2)

    @staticmethod
    def _hash_token(raw_token: str) -> str:
        return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()

    def register_device(self, req: DeviceRegistrationRequest) -> Dict[str, Any]:
        if req.environment == "live":
            active_live = sum(
                1 for d in self._devices.values()
                if d.get("environment") == "live" and d.get("status") == "active" and d.get("device_id") != req.device_id
            )
            if active_live >= self._pilot_max_live_devices:
                raise ValueError(
                    f"Live smart-meter pilot cap reached ({self._pilot_max_live_devices} active devices)."
                )

        raw_token = f"bbm_{secrets.token_urlsafe(18)}"
        reg = DeviceRegistration(
            device_id=req.device_id,
            provider=req.provider,
            protocol=req.protocol,
            environment=req.environment,
            region=req.region,
            scopes=req.scopes,
            status="active",
            consent_granted=req.consent_granted,
            token_preview=f"{raw_token[:8]}...{raw_token[-4:]}",
            registered_at=datetime.now(timezone.utc).isoformat(),
        )
        record = reg.model_dump()
        record["token_hash"] = self._hash_token(raw_token)
        self._devices[req.device_id] = record
        self._save()
        return {"device": reg.model_dump(), "api_token": raw_token}

    def revoke_device(self, device_id: str) -> Dict[str, Any]:
        if device_id not in self._devices:
            raise KeyError(f"Device '{device_id}' not found.")
        self._devices[device_id]["status"] = "revoked"
        self._save()
        return self._public_device(self._devices[device_id])

    @staticmethod
    def _public_device(raw: Dict[str, Any]) -> Dict[str, Any]:
        return {k: v for k, v in raw.items() if k != "token_hash"}

    def list_devices(self, environment: Optional[str] = None) -> List[Dict[str, Any]]:
        out = []
        for raw in self._devices.values():
            if environment and raw.get("environment") != environment:
                continue
            pub = self._public_device(raw)
            pub["connectivity"] = self._compute_connectivity(raw.get("last_seen_at"))
            out.append(pub)
        return out

    def _compute_connectivity(self, last_seen_at: Optional[str]) -> str:
        if not last_seen_at:
            return "OFFLINE"
        try:
            dt = datetime.fromisoformat(last_seen_at.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age_min = (datetime.now(timezone.utc) - dt).total_seconds() / 60.0
            if age_min <= self._freshness_minutes:
                return "ONLINE"
            if age_min <= self._freshness_minutes * 4:
                return "STALE"
            return "OFFLINE"
        except Exception:
            return "OFFLINE"

    def ingest_reading(
        self,
        device_id: str,
        raw_payload: Dict[str, Any],
        device_token: str,
        declared_environment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Authenticate device, enforce environment isolation, normalize, and validate reading."""
        def _do_ingest() -> Dict[str, Any]:
            raw_dev = self._devices.get(device_id)
            if not raw_dev:
                raise PermissionError(f"Unknown device '{device_id}'.")
            if raw_dev.get("status") != "active":
                raise PermissionError(f"Device '{device_id}' is revoked.")
            if not raw_dev.get("consent_granted"):
                raise PermissionError(f"Device '{device_id}' lacks data ingestion consent.")
            if "telemetry:ingest" not in raw_dev.get("scopes", []):
                raise PermissionError(f"Device '{device_id}' lacks 'telemetry:ingest' scope.")
            if self._hash_token(device_token) != raw_dev.get("token_hash"):
                raise PermissionError("Invalid device authentication token.")

            dev_env = raw_dev.get("environment")
            if declared_environment and declared_environment != dev_env:
                raise ValueError(
                    f"Environment isolation violation: device '{device_id}' is '{dev_env}', not '{declared_environment}'."
                )

            device = DeviceRegistration(**self._public_device(raw_dev))
            adapter = self._adapters.get(device.protocol)
            if not adapter:
                raise ValueError(f"Unsupported protocol '{device.protocol}'.")

            reading = adapter.parse_payload(raw_payload, device)

            # Duplicate timestamp detection
            seen = self._recent_timestamps.setdefault(device_id, set())
            if reading.timestamp in seen:
                raise ValueError(f"Duplicate telemetry timestamp '{reading.timestamp}' for device '{device_id}'.")

            # Device-level quality checks
            warnings: List[str] = []
            if reading.voltage_v is not None and not (180.0 <= reading.voltage_v <= 265.0):
                warnings.append(f"Voltage {reading.voltage_v}V outside nominal Indian grid range (180-265V).")
            if reading.frequency_hz is not None and not (47.0 <= reading.frequency_hz <= 53.0):
                warnings.append(f"Frequency {reading.frequency_hz}Hz outside nominal 50Hz grid range.")
            if warnings:
                reading.quality_flag = "suspect"

            seen.add(reading.timestamp)
            raw_dev["last_seen_at"] = datetime.now(timezone.utc).isoformat()
            raw_dev["total_readings"] = int(raw_dev.get("total_readings", 0)) + 1
            self._save()

            return {
                "accepted": True,
                "environment": reading.environment,
                "reading": reading.model_dump(),
                "warnings": warnings,
                "connectivity": "ONLINE",
            }

        ok, res, err = execute_with_reliability(self.INTEGRATION_ID, _do_ingest, max_retries=0)
        if not ok or res is None:
            if "Invalid device authentication" in (err or "") or "revoked" in (err or "") or "Unknown device" in (err or "") or "consent" in (err or "") or "scope" in (err or ""):
                raise PermissionError(err)
            raise ValueError(err or "Telemetry ingestion failed")
        return res


_telemetry_gateway_singleton: Optional[TelemetryGatewayService] = None


def get_telemetry_gateway() -> TelemetryGatewayService:
    global _telemetry_gateway_singleton
    if _telemetry_gateway_singleton is None:
        _telemetry_gateway_singleton = TelemetryGatewayService()
    return _telemetry_gateway_singleton
