"""Structured AI Response Contracts (Phase 21 Step 21.2).

Standardises every AI-generated response with explicit verification status,
evidence references, numeric claim traceability, data freshness timestamps,
and source provenance.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ResponseStatus(str, Enum):
    VERIFIED = "VERIFIED"
    ESTIMATED = "ESTIMATED"
    SIMULATED = "SIMULATED"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"


class SourceType(str, Enum):
    LIVE_TELEMETRY = "LIVE_TELEMETRY"
    MODEL_FORECAST = "MODEL_FORECAST"
    DETERMINISTIC_BILLING = "DETERMINISTIC_BILLING"
    ANOMALY_DETECTOR = "ANOMALY_DETECTOR"
    METER_TELEMETRY = "METER_TELEMETRY"
    RAG_KNOWLEDGE = "RAG_KNOWLEDGE"
    MULTI_AGENT = "MULTI_AGENT"
    DETERMINISTIC_ROUTER = "DETERMINISTIC_ROUTER"
    FALLBACK = "FALLBACK"


class EvidenceReference(BaseModel):
    doc_id: str
    title: str
    section: Optional[str] = None
    excerpt: Optional[str] = None
    authority_level: str = "REGULATORY"
    effective_from: Optional[str] = None
    is_current: bool = True


class NumericClaim(BaseModel):
    label: str
    value: float
    unit: str = ""
    source_id: Optional[str] = None
    verified: bool = False
    reason: Optional[str] = None


class StructuredAIResponse(BaseModel):
    request_id: str
    answer_text: str
    evidence_references: List[EvidenceReference] = Field(default_factory=list)
    numeric_claims: List[NumericClaim] = Field(default_factory=list)
    data_freshness_timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    source_type: SourceType = SourceType.RAG_KNOWLEDGE
    response_status: ResponseStatus = ResponseStatus.VERIFIED
    is_complete: bool = True
    validation_passed: bool = True
    validation_warnings: List[str] = Field(default_factory=list)
    rejected_claims: List[NumericClaim] = Field(default_factory=list)
