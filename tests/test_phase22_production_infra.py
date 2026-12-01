"""Phase 22 — Production Infrastructure, Observability & Security Tests."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend"))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from config.settings import Environment, Settings, get_settings, validate_startup_config
from database import Base
from db.backup import (
    create_sqlite_backup,
    list_backups,
    restore_sqlite_backup,
    verify_backup_integrity,
)
from db.migrations import (
    get_migration_status,
    run_migrations,
    validate_schema_consistency,
)
from main import app
from observability.logger import SensitiveDataFilter
from observability.metrics_collector import TimedOperation, get_metrics_collector
from security.rate_limiter import RateLimiter, get_rate_limiter
from security.sanitizer import sanitize_text_input


@pytest.fixture(autouse=True)
def _reset_env_and_limiters(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "false")
    get_settings(force_reload=True)
    get_rate_limiter().reset()
    yield
    get_settings(force_reload=True)
    get_rate_limiter().reset()


def test_environment_separation_and_startup_validation(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("API_KEYS", "")
    prod_cfg = Settings.from_env()
    assert prod_cfg.environment == Environment.PRODUCTION
    with pytest.raises(RuntimeError):
        validate_startup_config(prod_cfg, strict=True)

    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "https://bigbachat.example.com")
    monkeypatch.setenv("API_KEYS", "prod-admin-key-123:admin")
    valid_prod = Settings.from_env()
    res = validate_startup_config(valid_prod, strict=True)
    assert res["valid"] is True
    assert res["environment"] == "production"


def test_log_redaction_and_input_sanitization():
    filt = SensitiveDataFilter()
    rec = logging.LogRecord(
        name="bigbachat.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Using key gsk_1234567890abcdefghij123456 and Bearer abcdefghijklmnopqrstuvwxyz1234",
        args=(),
        exc_info=None,
    )
    assert filt.filter(rec) is True
    assert "gsk_1234567890" not in rec.msg
    assert "abcdefghijklmnopqrstuvwxyz1234" not in rec.msg
    assert "[REDACTED_API_KEY]" in rec.msg

    dirty = "Hello\x00\x07 World   " + ("x" * 50)
    cleaned = sanitize_text_input(dirty, max_length=20)
    assert "\x00" not in cleaned
    assert "\x07" not in cleaned
    assert len(cleaned) == 20


def test_security_headers_and_request_tracing():
    client = TestClient(app)
    resp = client.get("/healthz", headers={"X-Request-ID": "trace-phase22-01"})
    assert resp.status_code == 200
    assert resp.headers.get("X-Request-ID") == "trace-phase22-01"
    assert "X-Response-Time-Ms" in resp.headers
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_rbac_auth_enforcement(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("AUTH_ENABLED", "true")
    monkeypatch.setenv("API_KEYS", "viewer-tok:viewer,admin-tok:admin")
    get_settings(force_reload=True)

    client = TestClient(app)

    # Missing token -> 401
    r_unauth = client.post("/api/infra/migrations/run")
    assert r_unauth.status_code == 401

    # Viewer token on admin route -> 403
    r_forbidden = client.post(
        "/api/infra/migrations/run",
        headers={"X-API-Key": "viewer-tok"},
    )
    assert r_forbidden.status_code == 403

    # Admin token on admin route -> 200
    r_ok = client.post(
        "/api/infra/migrations/run",
        headers={"Authorization": "Bearer admin-tok"},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["status"] == "OK"


def test_rate_limiting_middleware(monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("RATE_LIMIT_REQUESTS_PER_MINUTE", "2")
    get_settings(force_reload=True)
    get_rate_limiter().reset()

    client = TestClient(app)
    assert client.get("/api/infra/health").status_code == 200
    assert client.get("/api/infra/health").status_code == 200
    r3 = client.get("/api/infra/health")
    assert r3.status_code == 429
    assert "Retry-After" in r3.headers


def test_rate_limiter_unit():
    lim = RateLimiter(requests_per_minute=2, window_seconds=60)
    ok1, rem1, _ = lim.check("10.0.0.1")
    ok2, rem2, _ = lim.check("10.0.0.1")
    ok3, rem3, retry = lim.check("10.0.0.1")
    assert ok1 and rem1 == 1
    assert ok2 and rem2 == 0
    assert not ok3 and retry >= 1


def test_database_migrations_and_schema_consistency(tmp_path: Path):
    db_file = tmp_path / "mig_test.db"
    test_engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(bind=test_engine)

    res = run_migrations(test_engine)
    assert res["pending_count"] == 0
    assert res["total_applied"] >= 3

    status = get_migration_status(test_engine)
    assert status["up_to_date"] is True

    schema = validate_schema_consistency(test_engine)
    assert schema["consistent"] is True
    assert schema["missing_tables"] == []
    assert schema["missing_columns"] == {}
    test_engine.dispose()


def test_sqlite_backup_verify_and_restore_recovery(tmp_path: Path):
    src_db = tmp_path / "source.db"
    backup_dir = tmp_path / "backups"
    restored_db = tmp_path / "restored.db"

    test_engine = create_engine(f"sqlite:///{src_db}")
    Base.metadata.create_all(bind=test_engine)
    run_migrations(test_engine)
    test_engine.dispose()

    info = create_sqlite_backup(str(src_db), str(backup_dir), retention_count=3)
    assert os.path.exists(info["backup_path"])
    assert info["size_bytes"] > 0

    verify = verify_backup_integrity(info["backup_path"], expected_sha256=info["sha256"])
    assert verify["valid"] is True
    assert verify["integrity_check"] == "ok"

    backups = list_backups(str(backup_dir))
    assert len(backups) == 1

    restore = restore_sqlite_backup(info["backup_path"], str(restored_db))
    assert restore["restored"] is True
    assert os.path.exists(restored_db)

    restored_engine = create_engine(f"sqlite:///{restored_db}")
    schema = validate_schema_consistency(restored_engine)
    assert schema["consistent"] is True
    restored_engine.dispose()


def test_observability_metrics_and_infra_endpoints():
    collector = get_metrics_collector()
    collector.reset()
    with TimedOperation("unit_test_op"):
        _ = sum(range(100))

    client = TestClient(app)
    r_health = client.get("/api/infra/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["status"] == "HEALTHY"
    assert body["database"]["schema_consistent"] is True

    r_metrics = client.get("/api/infra/metrics")
    assert r_metrics.status_code == 200
    snap = r_metrics.json()
    assert snap["total_requests"] >= 1
    assert "unit_test_op" in snap["subsystems"]
