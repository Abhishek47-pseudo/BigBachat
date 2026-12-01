"""Privacy-aware, consent-gated feedback service for Phase 23.

Stores user feedback (e.g., anomaly expected/unexpected labels, forecast or AI
helpfulness) in a dedicated table strictly separated from verified operational
telemetry and ground-truth labels. Minimises PII by scrubbing emails, phones,
IP addresses, and raw meter serials before persistence.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import text
from sqlalchemy.engine import Engine

from database import engine as default_engine
from security.sanitizer import sanitize_text_input

ALLOWED_TARGET_TYPES = {"anomaly", "forecast", "ai_response", "billing"}
ALLOWED_LABELS = {"expected", "unexpected", "helpful", "unhelpful", "inaccurate"}
ALLOWED_REVIEW_STATUSES = {"unverified", "reviewed", "approved_for_eval", "rejected"}

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\(?\d{3,4}\)?[\s-]?)?\d{3,4}[\s-]?\d{3,4}")
_IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_METER_ID_RE = re.compile(r"\bMTR[-_A-Z0-9]{2,}\b", re.IGNORECASE)


def redact_pii(raw_text: Optional[str]) -> str:
    """Scrub common PII patterns from free-text feedback."""
    if not raw_text:
        return ""
    cleaned = sanitize_text_input(raw_text, max_length=500)
    cleaned = _EMAIL_RE.sub("[REDACTED_EMAIL]", cleaned)
    cleaned = _IP_RE.sub("[REDACTED_IP]", cleaned)
    cleaned = _METER_ID_RE.sub("[REDACTED_METER]", cleaned)
    cleaned = _PHONE_RE.sub("[REDACTED_PHONE]", cleaned)
    return cleaned


def anonymize_subject(subject_id: Optional[str], salt: str = "bigbachat-p23-salt") -> str:
    """One-way hash for meter/session reference so no raw identifier is stored."""
    raw = (subject_id or "anonymous").strip()
    return hashlib.sha256(f"{salt}:{raw}".encode("utf-8")).hexdigest()[:16]


def ensure_feedback_table(db_engine: Optional[Engine] = None) -> None:
    """Ensure the feedback_records table exists (idempotent)."""
    eng = db_engine or default_engine
    with eng.begin() as conn:
        conn.execute(
            text(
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
                """
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_feedback_target ON feedback_records (target_type, target_id)"
            )
        )
        conn.execute(
            text(
                "CREATE INDEX IF NOT EXISTS ix_feedback_review ON feedback_records (review_status, created_at)"
            )
        )


def submit_feedback(
    *,
    target_type: str,
    target_id: str,
    label: str,
    consent_granted: bool,
    reason_category: Optional[str] = None,
    comment: Optional[str] = None,
    subject_ref: Optional[str] = None,
    db_engine: Optional[Engine] = None,
) -> Dict[str, Any]:
    """Store consent-aware, PII-minimised user feedback.

    Unverified user feedback is ALWAYS stored with ``is_ground_truth=0`` and
    ``review_status='unverified'`` so it is never treated as operational truth.
    """
    if not consent_granted:
        return {
            "accepted": False,
            "stored": False,
            "reason": "Explicit user consent is required to store feedback.",
            "privacyGuarantee": "No data was persisted.",
        }

    t_type = target_type.strip().lower()
    lbl = label.strip().lower()
    if t_type not in ALLOWED_TARGET_TYPES:
        raise ValueError(f"Unsupported target_type '{target_type}'. Allowed: {sorted(ALLOWED_TARGET_TYPES)}")
    if lbl not in ALLOWED_LABELS:
        raise ValueError(f"Unsupported label '{label}'. Allowed: {sorted(ALLOWED_LABELS)}")

    eng = db_engine or default_engine
    ensure_feedback_table(eng)

    record_id = f"fb_{uuid.uuid4().hex[:12]}"
    created_at = datetime.now(timezone.utc).isoformat()
    redacted_comment = redact_pii(comment)
    clean_reason = sanitize_text_input(reason_category or "", max_length=64) or None
    anon_hash = anonymize_subject(subject_ref)
    safe_target_id = sanitize_text_input(target_id, max_length=128) or "unknown"

    with eng.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO feedback_records (
                    id, target_type, target_id, label, reason_category,
                    comment_redacted, anon_subject_hash, consent_granted,
                    review_status, is_ground_truth, created_at
                ) VALUES (
                    :id, :target_type, :target_id, :label, :reason_category,
                    :comment_redacted, :anon_subject_hash, 1,
                    'unverified', 0, :created_at
                )
                """
            ),
            {
                "id": record_id,
                "target_type": t_type,
                "target_id": safe_target_id,
                "label": lbl,
                "reason_category": clean_reason,
                "comment_redacted": redacted_comment,
                "anon_subject_hash": anon_hash,
                "created_at": created_at,
            },
        )

    return {
        "accepted": True,
        "stored": True,
        "feedbackId": record_id,
        "targetType": t_type,
        "targetId": safe_target_id,
        "label": lbl,
        "reviewStatus": "unverified",
        "isGroundTruth": False,
        "piiRedacted": redacted_comment != (comment or "").strip(),
        "createdAt": created_at,
    }


def get_feedback_summary(
    target_type: Optional[str] = None,
    target_id: Optional[str] = None,
    db_engine: Optional[Engine] = None,
) -> Dict[str, Any]:
    """Return aggregated, non-PII feedback counts separated by review status."""
    eng = db_engine or default_engine
    ensure_feedback_table(eng)

    clauses = []
    params: Dict[str, Any] = {}
    if target_type:
        clauses.append("target_type = :target_type")
        params["target_type"] = target_type.strip().lower()
    if target_id:
        clauses.append("target_id = :target_id")
        params["target_id"] = target_id.strip()

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with eng.connect() as conn:
        rows = conn.execute(
            text(
                f"""
                SELECT label, review_status, COUNT(*) as cnt
                FROM feedback_records
                {where_sql}
                GROUP BY label, review_status
                """
            ),
            params,
        ).fetchall()

    by_label: Dict[str, int] = {}
    by_review_status: Dict[str, int] = {}
    total = 0
    for lbl, r_status, cnt in rows:
        by_label[lbl] = by_label.get(lbl, 0) + int(cnt)
        by_review_status[r_status] = by_review_status.get(r_status, 0) + int(cnt)
        total += int(cnt)

    return {
        "totalFeedback": total,
        "byLabel": by_label,
        "byReviewStatus": by_review_status,
        "treatedAsGroundTruth": False,
        "note": "User feedback is advisory and separated from verified operational measurements until reviewed.",
    }


def review_feedback(
    feedback_id: str,
    review_status: str,
    db_engine: Optional[Engine] = None,
) -> Dict[str, Any]:
    """Transition a feedback record's review_status (unverified -> reviewed/approved_for_eval/rejected)."""
    status = review_status.strip().lower()
    if status not in ALLOWED_REVIEW_STATUSES:
        raise ValueError(f"Invalid review_status '{review_status}'. Allowed: {sorted(ALLOWED_REVIEW_STATUSES)}")

    eng = db_engine or default_engine
    ensure_feedback_table(eng)
    reviewed_at = datetime.now(timezone.utc).isoformat()

    with eng.begin() as conn:
        result = conn.execute(
            text(
                """
                UPDATE feedback_records
                SET review_status = :status, reviewed_at = :reviewed_at
                WHERE id = :id
                """
            ),
            {"status": status, "reviewed_at": reviewed_at, "id": feedback_id},
        )
        if result.rowcount == 0:
            return {"updated": False, "feedbackId": feedback_id, "error": "Feedback record not found"}

    return {
        "updated": True,
        "feedbackId": feedback_id,
        "reviewStatus": status,
        "reviewedAt": reviewed_at,
    }


def export_reviewed_feedback_for_eval(
    output_path: Optional[str] = None,
    db_engine: Optional[Engine] = None,
) -> Dict[str, Any]:
    """Export only reviewed / approved_for_eval feedback records for evaluation datasets."""
    eng = db_engine or default_engine
    ensure_feedback_table(eng)

    with eng.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, target_type, target_id, label, reason_category,
                       comment_redacted, anon_subject_hash, review_status, created_at, reviewed_at
                FROM feedback_records
                WHERE review_status IN ('reviewed', 'approved_for_eval')
                  AND consent_granted = 1
                ORDER BY created_at DESC
                """
            )
        ).fetchall()

    records: List[Dict[str, Any]] = [
        {
            "feedbackId": r[0],
            "targetType": r[1],
            "targetId": r[2],
            "label": r[3],
            "reasonCategory": r[4],
            "comment": r[5],
            "anonSubjectHash": r[6],
            "reviewStatus": r[7],
            "createdAt": r[8],
            "reviewedAt": r[9],
        }
        for r in rows
    ]

    dest = output_path or os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..", "..", "data", "evaluation", "reviewed_feedback_eval.json")
    )
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    payload = {
        "exportedAt": datetime.now(timezone.utc).isoformat(),
        "recordCount": len(records),
        "privacyMode": "pii_redacted_and_hashed",
        "records": records,
    }
    with open(dest, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2)

    return {
        "exported": True,
        "recordCount": len(records),
        "outputPath": dest,
    }
