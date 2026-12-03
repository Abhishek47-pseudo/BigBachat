"""Lightweight managed database migration runner and schema validator."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine


@dataclass(frozen=True)
class Migration:
    version: str
    description: str
    statements: List[str]


MIGRATIONS: List[Migration] = [
    Migration(
        version="0001_initial_schema_baseline",
        description="Record baseline schema initialization for meters, readings, intervals, and alerts.",
        statements=[],
    ),
    Migration(
        version="0002_composite_meter_timestamp_indexes",
        description="Add composite (meter_id, timestamp) indexes for time-series query performance.",
        statements=[
            "CREATE INDEX IF NOT EXISTS ix_inst_meter_ts ON instantaneous_readings (meter_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS ix_cum_meter_ts ON cumulative_readings (meter_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS ix_interval_meter_ts ON interval_data (meter_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS ix_alert_meter_ts ON alerts (meter_id, timestamp)",
        ],
    ),
    Migration(
        version="0003_alert_type_index",
        description="Add composite (type, timestamp) index on alerts for anomaly dashboard queries.",
        statements=[
            "CREATE INDEX IF NOT EXISTS ix_alert_type_ts ON alerts (type, timestamp)",
        ],
    ),
    Migration(
        version="0004_privacy_aware_feedback",
        description="Create consent-aware, PII-minimised feedback_records table separated from operational ground truth.",
        statements=[
            """
            CREATE TABLE IF NOT EXISTS feedback_records (
                id TEXT PRIMARY KEY,
                target_type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                label TEXT NOT NULL,
                reason_category TEXT,
                comment_redacted TEXT,
                anon_subject_hash TEXT NOT NULL,
                consent_granted INTEGER NOT NULL DEFAULT 1,
                review_status TEXT NOT NULL DEFAULT 'unverified',
                is_ground_truth INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                reviewed_at TEXT
            )
            """,
            "CREATE INDEX IF NOT EXISTS ix_feedback_target ON feedback_records (target_type, target_id)",
            "CREATE INDEX IF NOT EXISTS ix_feedback_review ON feedback_records (review_status, created_at)",
        ],
    ),
    Migration(
        version="0005_multi_tenant_auth_and_households",
        description="Add household_id and is_demo columns to meters and indexes for multi-tenant consumer auth.",
        statements=[
            "ALTER TABLE meters ADD COLUMN household_id TEXT REFERENCES households(id) ON DELETE SET NULL",
            "ALTER TABLE meters ADD COLUMN is_demo INTEGER NOT NULL DEFAULT 0",
            "CREATE INDEX IF NOT EXISTS ix_meters_household_id ON meters (household_id)",
        ],
    ),
    Migration(
        version="0006_appliance_nilm_and_quest_validation",
        description="Add persistent appliance states, telemetry samples, quest claims, and validation audit logs.",
        statements=[
            "CREATE INDEX IF NOT EXISTS ix_appliance_state_hh ON appliance_device_states (household_id, appliance_id)",
            "CREATE INDEX IF NOT EXISTS ix_telemetry_hh_ts ON appliance_telemetry_samples (household_id, timestamp)",
            "CREATE INDEX IF NOT EXISTS ix_quest_claims_hh_status ON quest_claims (household_id, status, submitted_at)",
            "CREATE INDEX IF NOT EXISTS ix_quest_audit_claim_ts ON quest_validation_audit_logs (claim_id, created_at)",
        ],
    ),
    Migration(
        version="0007_appliance_multi_unit_and_categories",
        description="Add category, quantity, active_count, and is_blocked columns to appliance_device_states.",
        statements=[
            "ALTER TABLE appliance_device_states ADD COLUMN category TEXT NOT NULL DEFAULT 'general'",
            "ALTER TABLE appliance_device_states ADD COLUMN quantity INTEGER NOT NULL DEFAULT 1",
            "ALTER TABLE appliance_device_states ADD COLUMN active_count INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE appliance_device_states ADD COLUMN is_blocked INTEGER NOT NULL DEFAULT 0",
        ],
    ),
]


def _ensure_migrations_table(engine: Engine) -> None:
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version TEXT PRIMARY KEY,
                    description TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
        )


def get_applied_versions(engine: Engine) -> List[str]:
    _ensure_migrations_table(engine)
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT version FROM schema_migrations ORDER BY version ASC")
        ).fetchall()
    return [row[0] for row in rows]


def run_migrations(engine: Engine) -> Dict[str, Any]:
    """Apply all pending migrations in order."""
    _ensure_migrations_table(engine)
    applied = set(get_applied_versions(engine))
    newly_applied: List[str] = []

    for mig in MIGRATIONS:
        if mig.version in applied:
            continue
        with engine.begin() as conn:
            for stmt in mig.statements:
                try:
                    conn.execute(text(stmt))
                except Exception as stmt_err:
                    # Idempotent guard for ALTER TABLE ADD COLUMN when column already exists
                    if "ALTER TABLE" in stmt.upper() and "ADD COLUMN" in stmt.upper() and (
                        "duplicate column" in str(stmt_err).lower() or "already exists" in str(stmt_err).lower()
                    ):
                        continue
                    raise
            conn.execute(
                text(
                    "INSERT INTO schema_migrations (version, description, applied_at) "
                    "VALUES (:version, :description, :applied_at)"
                ),
                {
                    "version": mig.version,
                    "description": mig.description,
                    "applied_at": datetime.now(timezone.utc).isoformat(),
                },
            )
        newly_applied.append(mig.version)

    all_applied = get_applied_versions(engine)
    return {
        "current_version": all_applied[-1] if all_applied else None,
        "newly_applied": newly_applied,
        "total_applied": len(all_applied),
        "pending_count": max(0, len(MIGRATIONS) - len(all_applied)),
    }


def get_migration_status(engine: Engine) -> Dict[str, Any]:
    applied = get_applied_versions(engine)
    applied_set = set(applied)
    pending = [m.version for m in MIGRATIONS if m.version not in applied_set]
    return {
        "current_version": applied[-1] if applied else None,
        "applied_versions": applied,
        "pending_versions": pending,
        "up_to_date": len(pending) == 0,
    }


def validate_schema_consistency(engine: Engine) -> Dict[str, Any]:
    """Compare live database tables and columns against SQLAlchemy Base.metadata."""
    from database import Base

    inspector = inspect(engine)
    existing_tables = set(inspector.get_table_names())

    missing_tables: List[str] = []
    missing_columns: Dict[str, List[str]] = {}
    checked_tables = 0

    for table_name, table in Base.metadata.tables.items():
        checked_tables += 1
        if table_name not in existing_tables:
            missing_tables.append(table_name)
            continue
        live_cols = {col["name"] for col in inspector.get_columns(table_name)}
        expected_cols = {col.name for col in table.columns}
        diff = sorted(expected_cols - live_cols)
        if diff:
            missing_columns[table_name] = diff

    consistent = len(missing_tables) == 0 and len(missing_columns) == 0
    return {
        "consistent": consistent,
        "checked_tables": checked_tables,
        "missing_tables": missing_tables,
        "missing_columns": missing_columns,
    }
