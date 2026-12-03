"""Centralized environment-aware configuration and startup validation.

Separates development, testing, staging, and production settings while
keeping zero-config local execution working out of the box.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class Environment(str, Enum):
    DEVELOPMENT = "development"
    TESTING = "testing"
    STAGING = "staging"
    PRODUCTION = "production"

    @classmethod
    def parse(cls, raw: Optional[str]) -> "Environment":
        val = (raw or "development").strip().lower()
        if val in ("test", "testing"):
            return cls.TESTING
        if val in ("prod", "production"):
            return cls.PRODUCTION
        if val in ("stage", "staging"):
            return cls.STAGING
        return cls.DEVELOPMENT


_PLACEHOLDER_SECRETS = {
    "",
    "your_groq_api_key_here",
    "changeme",
    "replace_me",
    "placeholder",
}

_DEFAULT_DEV_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8081",
    "http://localhost:19006",
    "http://localhost:80",
    "http://localhost",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:8081",
    "http://127.0.0.1:19006",
]


def _parse_bool(raw: Optional[str], default: bool) -> bool:
    if raw is None or raw.strip() == "":
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def _parse_int(raw: Optional[str], default: int) -> int:
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _parse_csv(raw: Optional[str]) -> List[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


@dataclass
class Settings:
    environment: Environment = Environment.DEVELOPMENT
    port: int = 3000
    database_url: str = "sqlite:///./electricity_demand.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_sqlite_wal: bool = True
    cors_allowed_origins: List[str] = field(default_factory=list)
    auth_enabled: bool = False
    api_keys_raw: str = ""
    rate_limit_enabled: bool = True
    rate_limit_rpm: int = 120
    max_request_body_bytes: int = 1_048_576  # 1 MiB
    log_level: str = "INFO"
    log_format: str = "json"
    backup_dir: str = "data/backups"
    backup_retention_count: int = 7
    data_retention_days: int = 90
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    ai_disable_live_llm: bool = False
    integrations_enabled: bool = True
    integrations_timeout_seconds: float = 8.0
    integrations_max_retries: int = 2
    weather_provider: str = "open_meteo"
    telemetry_gateway_env: str = "simulated"
    smart_meter_pilot_max_devices: int = 10
    notifications_enabled: bool = True
    personalisation_enabled: bool = True
    personalisation_storage_dir: str = "data/personalisation"
    personalisation_privacy_mode: str = "strict"
    nilm_min_data_days: int = 7
    optimisation_solver: str = "scipy_milp"
    appliance_automation_allowed: bool = False
    solar_default_capacity_kw: float = 3.0
    battery_default_capacity_kwh: float = 5.0
    # Consumer Authentication & Encryption (Sprint 1+)
    jwt_secret_key: str = ""
    jwt_algorithm: str = "HS256"
    jwt_access_token_minutes: int = 15
    refresh_token_days: int = 30
    data_encryption_key: str = ""
    bcrypt_rounds: int = 12
    demo_mode_enabled: bool = True

    @property
    def is_production(self) -> bool:
        return self.environment == Environment.PRODUCTION

    @property
    def is_testing(self) -> bool:
        return self.environment == Environment.TESTING

    @property
    def is_development(self) -> bool:
        return self.environment == Environment.DEVELOPMENT

    def parsed_api_keys(self) -> Dict[str, str]:
        """Return mapping of api_key -> role (defaulting to 'operator')."""
        mapping: Dict[str, str] = {}
        for entry in _parse_csv(self.api_keys_raw):
            if ":" in entry:
                key, role = entry.split(":", 1)
                if key.strip():
                    mapping[key.strip()] = role.strip().lower() or "operator"
            else:
                mapping[entry] = "operator"
        return mapping

    def safe_summary(self) -> Dict[str, Any]:
        """Return a non-sensitive configuration summary safe for logs/healthz."""
        return {
            "environment": self.environment.value,
            "port": self.port,
            "database_backend": "sqlite" if self.database_url.startswith("sqlite") else "postgresql",
            "db_sqlite_wal": self.db_sqlite_wal,
            "cors_origins_count": len(self.cors_allowed_origins),
            "auth_enabled": self.auth_enabled,
            "rate_limit_enabled": self.rate_limit_enabled,
            "rate_limit_rpm": self.rate_limit_rpm,
            "log_level": self.log_level,
            "log_format": self.log_format,
            "groq_configured": bool(self.groq_api_key and self.groq_api_key.lower() not in _PLACEHOLDER_SECRETS),
            "groq_model": self.groq_model,
            "backup_dir": self.backup_dir,
            "data_retention_days": self.data_retention_days,
            "integrations_enabled": self.integrations_enabled,
            "weather_provider": self.weather_provider,
            "telemetry_gateway_env": self.telemetry_gateway_env,
            "notifications_enabled": self.notifications_enabled,
        }

    @classmethod
    def from_env(cls) -> "Settings":
        env = Environment.parse(os.getenv("ENVIRONMENT"))
        default_auth = env == Environment.PRODUCTION
        default_rate_limit = env != Environment.TESTING
        default_rpm = 60 if env == Environment.PRODUCTION else 120
        default_log_level = "INFO" if env == Environment.PRODUCTION else os.getenv("LOG_LEVEL", "INFO")

        raw_origins = _parse_csv(os.getenv("CORS_ALLOWED_ORIGINS"))
        if not raw_origins:
            if env in (Environment.DEVELOPMENT, Environment.TESTING):
                origins = list(_DEFAULT_DEV_ORIGINS)
            else:
                origins = ["http://localhost:80", "http://localhost"]
        else:
            origins = raw_origins

        backend_dir = os.path.dirname(os.path.dirname(__file__))
        default_db = f"sqlite:///{os.path.join(backend_dir, 'electricity_demand.db')}"

        return cls(
            environment=env,
            port=_parse_int(os.getenv("PORT"), 3000),
            database_url=os.getenv("DATABASE_URL", default_db),
            db_pool_size=_parse_int(os.getenv("DB_POOL_SIZE"), 10),
            db_max_overflow=_parse_int(os.getenv("DB_MAX_OVERFLOW"), 20),
            db_sqlite_wal=_parse_bool(os.getenv("DB_SQLITE_WAL"), True),
            cors_allowed_origins=origins,
            auth_enabled=_parse_bool(os.getenv("AUTH_ENABLED"), default_auth),
            api_keys_raw=os.getenv("API_KEYS", ""),
            rate_limit_enabled=_parse_bool(os.getenv("RATE_LIMIT_ENABLED"), default_rate_limit),
            rate_limit_rpm=_parse_int(os.getenv("RATE_LIMIT_REQUESTS_PER_MINUTE"), default_rpm),
            max_request_body_bytes=_parse_int(os.getenv("MAX_REQUEST_BODY_BYTES"), 1_048_576),
            log_level=(os.getenv("LOG_LEVEL") or default_log_level).upper(),
            log_format=(os.getenv("LOG_FORMAT") or "json").lower(),
            backup_dir=os.getenv("DB_BACKUP_DIR", "data/backups"),
            backup_retention_count=_parse_int(os.getenv("DB_BACKUP_RETENTION_COUNT"), 7),
            data_retention_days=_parse_int(os.getenv("DATA_RETENTION_DAYS"), 90),
            groq_api_key=(
                os.getenv("GROQ_API_KEY")
                or os.getenv("groq")
                or os.getenv("GROQ_KEY")
                or ""
            ).strip(),
            groq_model=os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            ai_disable_live_llm=_parse_bool(os.getenv("AI_DISABLE_LIVE_LLM"), False),
            integrations_enabled=_parse_bool(os.getenv("INTEGRATIONS_ENABLED"), True),
            integrations_timeout_seconds=float(os.getenv("INTEGRATIONS_TIMEOUT_SECONDS", "8.0")),
            integrations_max_retries=_parse_int(os.getenv("INTEGRATIONS_MAX_RETRIES"), 2),
            weather_provider=os.getenv("WEATHER_PROVIDER", "open_meteo"),
            telemetry_gateway_env=os.getenv("TELEMETRY_GATEWAY_ENV", "simulated"),
            smart_meter_pilot_max_devices=_parse_int(os.getenv("SMART_METER_PILOT_MAX_DEVICES"), 10),
            notifications_enabled=_parse_bool(os.getenv("NOTIFICATIONS_ENABLED"), True),
            personalisation_enabled=_parse_bool(os.getenv("PERSONALISATION_ENABLED"), True),
            personalisation_storage_dir=os.getenv("PERSONALISATION_STORAGE_DIR", "data/personalisation"),
            personalisation_privacy_mode=os.getenv("PERSONALISATION_PRIVACY_MODE", "strict"),
            nilm_min_data_days=_parse_int(os.getenv("NILM_MIN_DATA_DAYS"), 7),
            optimisation_solver=os.getenv("OPTIMISATION_SOLVER", "scipy_milp"),
            appliance_automation_allowed=_parse_bool(os.getenv("APPLIANCE_AUTOMATION_ALLOWED"), False),
            solar_default_capacity_kw=float(os.getenv("SOLAR_DEFAULT_CAPACITY_KW", "3.0")),
            battery_default_capacity_kwh=float(os.getenv("BATTERY_DEFAULT_CAPACITY_KWH", "5.0")),
            jwt_secret_key=os.getenv("JWT_SECRET_KEY", "").strip(),
            jwt_algorithm=os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256",
            jwt_access_token_minutes=_parse_int(os.getenv("JWT_ACCESS_TOKEN_MINUTES"), 15),
            refresh_token_days=_parse_int(os.getenv("REFRESH_TOKEN_DAYS"), 30),
            data_encryption_key=os.getenv("DATA_ENCRYPTION_KEY", "").strip(),
            bcrypt_rounds=_parse_int(os.getenv("BCRYPT_ROUNDS"), 4 if env == Environment.TESTING else 12),
            demo_mode_enabled=_parse_bool(os.getenv("DEMO_MODE_ENABLED"), env != Environment.PRODUCTION),
        )


_cached_settings: Optional[Settings] = None


def get_settings(force_reload: bool = False) -> Settings:
    global _cached_settings
    if _cached_settings is None or force_reload:
        _cached_settings = Settings.from_env()
    return _cached_settings


def validate_startup_config(settings: Optional[Settings] = None, strict: Optional[bool] = None) -> Dict[str, Any]:
    """Validate environment configuration at application startup.

    In production (or when strict=True), critical misconfigurations raise
    RuntimeError. In development/testing, non-fatal issues are returned as
    warnings so local workflows remain smooth.
    """
    cfg = settings or get_settings()
    is_strict = cfg.is_production if strict is None else strict

    errors: List[str] = []
    warnings: List[str] = []

    if not (1 <= cfg.port <= 65535):
        errors.append(f"Invalid PORT '{cfg.port}': must be between 1 and 65535.")

    if not cfg.database_url or not (
        cfg.database_url.startswith("sqlite")
        or cfg.database_url.startswith("postgresql")
        or cfg.database_url.startswith("postgres://")
    ):
        errors.append("DATABASE_URL must be a valid sqlite or postgresql connection string.")

    if cfg.rate_limit_rpm < 1:
        errors.append("RATE_LIMIT_REQUESTS_PER_MINUTE must be >= 1.")

    if cfg.is_production and "*" in cfg.cors_allowed_origins:
        errors.append("Wildcard '*' in CORS_ALLOWED_ORIGINS is disallowed in production.")

    if cfg.groq_api_key.lower() in _PLACEHOLDER_SECRETS:
        msg = "GROQ_API_KEY is missing or set to a placeholder value; live LLM calls will fall back to deterministic mode."
        if is_strict and not cfg.ai_disable_live_llm:
            warnings.append(msg)
        else:
            warnings.append(msg)

    if cfg.auth_enabled and not cfg.parsed_api_keys():
        msg = "AUTH_ENABLED is true but API_KEYS is empty; protected endpoints will reject requests."
        if is_strict:
            errors.append(msg)
        else:
            warnings.append(msg)

    if not cfg.jwt_secret_key or cfg.jwt_secret_key.lower() in _PLACEHOLDER_SECRETS:
        msg = "JWT_SECRET_KEY is not set; using an ephemeral per-process secret in non-production."
        if is_strict:
            errors.append("JWT_SECRET_KEY must be set to a strong secret in production.")
        else:
            warnings.append(msg)

    if not cfg.data_encryption_key or cfg.data_encryption_key.lower() in _PLACEHOLDER_SECRETS:
        msg = "DATA_ENCRYPTION_KEY is not set; using an ephemeral per-process key in non-production."
        if is_strict:
            errors.append("DATA_ENCRYPTION_KEY must be set in production to encrypt sensitive identifiers.")
        else:
            warnings.append(msg)

    if errors:
        if is_strict:
            raise RuntimeError("Startup configuration validation failed: " + "; ".join(errors))

    return {
        "valid": len(errors) == 0,
        "environment": cfg.environment.value,
        "errors": errors,
        "warnings": warnings,
        "summary": cfg.safe_summary(),
    }
