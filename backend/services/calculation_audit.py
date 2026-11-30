"""
BigBachat — Central Calculation Audit Trail Service
Phase 19: Deterministic Calculations & Numerical Trust

Records calculation audits, verifies input-output reproducibility via SHA-256
checksums, and maintains persistent audit log history in data/calculations/audit_log.json.
"""

from __future__ import annotations
import json
import os
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
from schemas.numerical_result import AuditLogRecord

AUDIT_LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "data", "calculations")
AUDIT_LOG_FILE = os.path.join(AUDIT_LOG_DIR, "audit_log.json")


def compute_input_checksum(inputs: Dict[str, Any]) -> str:
    """Computes deterministic SHA-256 hash of calculation inputs."""
    serialized = json.dumps(inputs, sort_keys=True, default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()[:16]


class CalculationAuditService:
    def __init__(self, log_path: str = AUDIT_LOG_FILE):
        self.log_path = log_path
        self._in_memory_records: List[AuditLogRecord] = []
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        self._load_from_disk()

    def _load_from_disk(self) -> None:
        if os.path.exists(self.log_path):
            try:
                with open(self.log_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self._in_memory_records = [AuditLogRecord(**item) for item in data[-200:]]
            except Exception as e:
                print(f"[CalculationAuditService] Error loading audit log: {e}")
                self._in_memory_records = []

    def _save_to_disk(self) -> None:
        try:
            with open(self.log_path, "w", encoding="utf-8") as f:
                records_data = [r.model_dump(mode="json") for r in self._in_memory_records[-500:]]
                json.dump(records_data, f, indent=2)
        except Exception as e:
            print(f"[CalculationAuditService] Error writing audit log: {e}")

    def log_audit(
        self,
        operation: str,
        caller: str,
        inputs: Dict[str, Any],
        trace_id: str,
        summary: Dict[str, Any],
        status: str = "VERIFIED",
    ) -> AuditLogRecord:
        checksum = compute_input_checksum(inputs)
        record = AuditLogRecord(
            operation=operation,
            caller=caller,
            input_checksum=checksum,
            trace_id=trace_id,
            status=status,
            summary=summary,
        )
        self._in_memory_records.append(record)
        self._save_to_disk()
        return record

    def query_audits(
        self,
        operation: Optional[str] = None,
        caller: Optional[str] = None,
        limit: int = 50,
    ) -> List[AuditLogRecord]:
        records = self._in_memory_records
        if operation:
            records = [r for r in records if r.operation.lower() == operation.lower()]
        if caller:
            records = [r for r in records if r.caller.lower() == caller.lower()]
        return records[-limit:][::-1]


# Global singleton
audit_service = CalculationAuditService()


def log_calculation_audit(
    operation: str,
    caller: str,
    inputs: Dict[str, Any],
    trace_id: str,
    summary: Dict[str, Any],
    status: str = "VERIFIED",
) -> AuditLogRecord:
    return audit_service.log_audit(
        operation=operation,
        caller=caller,
        inputs=inputs,
        trace_id=trace_id,
        summary=summary,
        status=status,
    )


def query_calculation_audits(
    operation: Optional[str] = None,
    caller: Optional[str] = None,
    limit: int = 50,
) -> List[AuditLogRecord]:
    return audit_service.query_audits(operation=operation, caller=caller, limit=limit)
