"""Automated SQLite online backup, checksum verification, and recovery utilities."""

from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def create_sqlite_backup(
    db_path: str,
    backup_dir: str = "data/backups",
    retention_count: int = 7,
) -> Dict[str, Any]:
    """Create a consistent online SQLite backup using sqlite3.Connection.backup()."""
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Source database not found: {db_path}")

    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_filename = f"electricity_demand_{stamp}.db"
    backup_path = os.path.join(backup_dir, backup_filename)

    src_conn = sqlite3.connect(db_path)
    dst_conn = sqlite3.connect(backup_path)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    checksum = _sha256_file(backup_path)
    size_bytes = os.path.getsize(backup_path)

    # Prune older backups beyond retention_count
    pruned: List[str] = []
    if retention_count > 0:
        existing = sorted(
            [
                f
                for f in os.listdir(backup_dir)
                if f.startswith("electricity_demand_") and f.endswith(".db")
            ]
        )
        while len(existing) > retention_count:
            oldest = existing.pop(0)
            os.remove(os.path.join(backup_dir, oldest))
            pruned.append(oldest)

    return {
        "backup_path": backup_path,
        "backup_filename": backup_filename,
        "size_bytes": size_bytes,
        "sha256": checksum,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "pruned_backups": pruned,
    }


def verify_backup_integrity(
    backup_path: str, expected_sha256: Optional[str] = None
) -> Dict[str, Any]:
    """Run SQLite PRAGMA integrity_check and optional SHA-256 verification."""
    if not os.path.exists(backup_path):
        return {"valid": False, "error": f"Backup not found: {backup_path}"}

    actual_sha256 = _sha256_file(backup_path)
    if expected_sha256 and actual_sha256 != expected_sha256:
        return {
            "valid": False,
            "error": "SHA-256 checksum mismatch.",
            "sha256": actual_sha256,
        }

    conn = sqlite3.connect(backup_path)
    try:
        row = conn.execute("PRAGMA integrity_check").fetchone()
        integrity_ok = bool(row and row[0] == "ok")
    finally:
        conn.close()

    return {
        "valid": integrity_ok,
        "integrity_check": "ok" if integrity_ok else "failed",
        "sha256": actual_sha256,
        "size_bytes": os.path.getsize(backup_path),
    }


def restore_sqlite_backup(backup_path: str, target_db_path: str) -> Dict[str, Any]:
    """Verify backup integrity and restore it safely to target_db_path."""
    verification = verify_backup_integrity(backup_path)
    if not verification.get("valid"):
        raise RuntimeError(f"Backup failed integrity verification: {verification}")

    os.makedirs(os.path.dirname(os.path.abspath(target_db_path)), exist_ok=True)
    src_conn = sqlite3.connect(backup_path)
    dst_conn = sqlite3.connect(target_db_path)
    try:
        src_conn.backup(dst_conn)
        dst_conn.commit()
    finally:
        dst_conn.close()
        src_conn.close()

    return {
        "restored": True,
        "source_backup": backup_path,
        "target_db": target_db_path,
        "sha256": verification["sha256"],
        "restored_at": datetime.now(timezone.utc).isoformat(),
    }


def list_backups(backup_dir: str = "data/backups") -> List[Dict[str, Any]]:
    """List available database backups sorted newest-first."""
    if not os.path.isdir(backup_dir):
        return []
    files = sorted(
        [
            f
            for f in os.listdir(backup_dir)
            if f.startswith("electricity_demand_") and f.endswith(".db")
        ],
        reverse=True,
    )
    results = []
    for fname in files:
        fpath = os.path.join(backup_dir, fname)
        stat = os.stat(fpath)
        results.append(
            {
                "filename": fname,
                "path": fpath,
                "size_bytes": stat.st_size,
                "modified_at": datetime.fromtimestamp(
                    stat.st_mtime, tz=timezone.utc
                ).isoformat(),
            }
        )
    return results
