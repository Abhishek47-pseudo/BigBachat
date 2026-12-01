"""Phase 22 Production Infrastructure, Observability & Security API Router."""

from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from config.settings import get_settings, validate_startup_config
from database import engine, get_db
from db.backup import create_sqlite_backup, list_backups, verify_backup_integrity
from db.migrations import get_migration_status, run_migrations, validate_schema_consistency
from observability.metrics_collector import get_metrics_collector
from security.auth import AuthContext, Role, require_role
from security.retention import RetentionPolicy, apply_retention_policy

router = APIRouter(prefix="/api/infra", tags=["Infrastructure, Security & Observability"])


@router.get("/health")
def get_infra_health() -> Dict[str, Any]:
    """Comprehensive infrastructure health check covering config, DB, migrations, and LLM."""
    cfg = get_settings()
    config_check = validate_startup_config(cfg, strict=False)
    schema_check = validate_schema_consistency(engine)
    mig_status = get_migration_status(engine)

    return {
        "status": "HEALTHY" if (config_check["valid"] and schema_check["consistent"]) else "DEGRADED",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "environment": cfg.environment.value,
        "config": config_check,
        "database": {
            "backend": "sqlite" if cfg.database_url.startswith("sqlite") else "postgresql",
            "schema_consistent": schema_check["consistent"],
            "checked_tables": schema_check["checked_tables"],
            "migrations": mig_status,
        },
        "security": {
            "auth_enabled": cfg.auth_enabled,
            "rate_limit_enabled": cfg.rate_limit_enabled,
            "rate_limit_rpm": cfg.rate_limit_rpm,
            "cors_origins_count": len(cfg.cors_allowed_origins),
        },
    }


@router.get("/metrics")
def get_operational_metrics() -> Dict[str, Any]:
    """Return live API latency, error rates, and subsystem timing percentiles."""
    return get_metrics_collector().snapshot()


@router.get("/migrations")
def get_db_migrations() -> Dict[str, Any]:
    """Inspect applied and pending database migrations plus schema consistency."""
    return {
        "migrations": get_migration_status(engine),
        "schema": validate_schema_consistency(engine),
    }


@router.post("/migrations/run")
def trigger_db_migrations(
    _auth: AuthContext = require_role(Role.ADMIN),
) -> Dict[str, Any]:
    """Apply any pending database migrations (Admin role required when auth is enabled)."""
    result = run_migrations(engine)
    return {
        "status": "OK",
        "result": result,
        "schema": validate_schema_consistency(engine),
    }


@router.get("/backups")
def list_db_backups(
    _auth: AuthContext = require_role(Role.OPERATOR),
) -> Dict[str, Any]:
    """List available SQLite backups."""
    cfg = get_settings()
    backups = list_backups(cfg.backup_dir)
    return {"backup_dir": cfg.backup_dir, "count": len(backups), "backups": backups}


@router.post("/backups")
def create_db_backup(
    _auth: AuthContext = require_role(Role.ADMIN),
) -> Dict[str, Any]:
    """Create and verify a consistent SQLite online backup."""
    cfg = get_settings()
    if not cfg.database_url.startswith("sqlite"):
        raise HTTPException(
            status_code=400,
            detail="Online file backup endpoint is only applicable for SQLite databases.",
        )
    db_path = cfg.database_url.replace("sqlite:///", "", 1)
    if not os.path.exists(db_path):
        raise HTTPException(status_code=404, detail=f"SQLite file not found: {db_path}")

    info = create_sqlite_backup(
        db_path=db_path,
        backup_dir=cfg.backup_dir,
        retention_count=cfg.backup_retention_count,
    )
    verify = verify_backup_integrity(info["backup_path"], expected_sha256=info["sha256"])
    return {"backup": info, "verification": verify}


@router.post("/retention/run")
def run_retention_cleanup(
    dry_run: bool = True,
    db: Session = Depends(get_db),
    _auth: AuthContext = require_role(Role.ADMIN),
) -> Dict[str, Any]:
    """Preview or execute data retention policy cleanup."""
    cfg = get_settings()
    policy = RetentionPolicy(telemetry_days=cfg.data_retention_days)
    return apply_retention_policy(db, policy=policy, dry_run=dry_run)
