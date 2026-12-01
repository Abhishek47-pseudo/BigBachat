"""Knowledge Base Maintenance & Versioning Registry (Phase 21 Step 21.7).

Manages regulatory and technical energy documents with explicit versioning,
publication/effective dates, refresh/expiry policies, source authority levels,
superseded-tariff prevention, and a review workflow for newly ingested material.
"""

from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class DocumentStatus(str, Enum):
    ACTIVE = "ACTIVE"
    SUPERSEDED = "SUPERSEDED"
    EXPIRED = "EXPIRED"
    PENDING_REVIEW = "PENDING_REVIEW"


class AuthorityLevel(str, Enum):
    STATUTORY = "STATUTORY"
    REGULATORY = "REGULATORY"
    OPERATIONAL = "OPERATIONAL"
    ADVISORY = "ADVISORY"


class KnowledgeDocument(BaseModel):
    doc_id: str
    version: str = "1.0"
    title: str
    section: str
    page: int = 1
    author: str
    doc_type: str
    excerpt: str
    keywords: List[str] = Field(default_factory=list)
    jurisdiction: str = "India"
    consumer_category: str = "All"
    authority_level: AuthorityLevel = AuthorityLevel.REGULATORY
    published_date: str  # YYYY-MM-DD
    effective_from: str  # YYYY-MM-DD
    effective_to: Optional[str] = None
    refresh_interval_days: int = 180
    expiry_date: Optional[str] = None
    status: DocumentStatus = DocumentStatus.ACTIVE
    superseded_by: Optional[str] = None
    reviewed_by: Optional[str] = "system-seed"
    reviewed_at: Optional[str] = None


class ApplicabilityCheckResult(BaseModel):
    doc_id: str
    is_applicable: bool
    is_current: bool
    is_stale: bool
    status: DocumentStatus
    authority_level: AuthorityLevel
    reasons: List[str] = Field(default_factory=list)
    superseded_by: Optional[str] = None


def _parse_iso_date(value: Optional[str]) -> Optional[date]:
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _default_seed_documents() -> List[KnowledgeDocument]:
    now_iso = datetime.now(timezone.utc).isoformat()
    return [
        KnowledgeDocument(
            doc_id="src-1",
            version="2025.1",
            title="Energy Report 2025",
            section="Section 4.2: Urban Heat Island & Industrial Load Shifts",
            page=17,
            author="State Electricity Regulatory Commission",
            doc_type="Official Annual Operations Audit",
            excerpt=(
                "Industrial load shedding protocols were deferred between 14:00 and 16:00 "
                "during scheduled heatwave contingencies, inducing an unmodeled +500 to +600 MW "
                "surge across commercial sub-feeders. Cooling equipment thermal saturation "
                "compounded the ramp gradient by 12% across Northern zones."
            ),
            keywords=[
                "heat", "heatwave", "cooling", "air conditioning", "ac", "hvac",
                "temperature", "industrial", "load shift", "surge", "14:00", "16:00",
                "high demand", "yesterday", "today", "why", "spike", "thermal",
            ],
            jurisdiction="Northern Grid / Uttar Pradesh",
            consumer_category="All",
            authority_level=AuthorityLevel.REGULATORY,
            published_date="2025-01-15",
            effective_from="2025-01-15",
            expiry_date="2027-03-31",
            refresh_interval_days=365,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-2",
            version="2024.4",
            title="Grid Operations Guideline",
            section="Section 2.4: Peak Shaving & Spinning Reserve Protocols",
            page=4,
            author="National Load Despatch Centre (NLDC)",
            doc_type="Standard Operating Procedures",
            excerpt=(
                "When system demand exceeds 105% of the day-ahead forecasted baseline, "
                "peaker units 3 and 4 at the Western Substation automatically switch to "
                "primary ramp status within 15 minutes. Dispatchers must initiate "
                "demand-response incentives for eligible industrial subscribers."
            ),
            keywords=[
                "peak", "peak demand", "spinning reserve", "guideline", "protocols",
                "management", "peaker", "reserve", "105%", "ramp", "demand response",
                "incentives", "substation", "mitigate",
            ],
            jurisdiction="India",
            consumer_category="Grid & Industrial",
            authority_level=AuthorityLevel.STATUTORY,
            published_date="2024-11-01",
            effective_from="2024-11-01",
            expiry_date="2027-11-01",
            refresh_interval_days=365,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-3",
            version="FY25-26.1",
            title="Tariff Schedule FY25",
            section="Clause 7.1: Time-of-Day (ToD) Surcharge Matrix",
            page=29,
            author="Electricity Distribution Company",
            doc_type="Regulatory Tariff Filing",
            excerpt=(
                "High-tension commercial consumers are subjected to dynamic peak-hour "
                "surcharges (+25% base rate) between 18:00 and 22:00 to disincentivize "
                "non-essential load. Compliance audits monitor deviations beyond "
                "contractual maximum demand thresholds."
            ),
            keywords=[
                "tariff", "tod", "time of day", "surcharge", "cost", "rate", "pricing",
                "commercial", "bill", "evening", "18:00", "22:00", "off-peak",
                "saving", "penalty", "25%",
            ],
            jurisdiction="Maharashtra",
            consumer_category="Commercial HT",
            authority_level=AuthorityLevel.STATUTORY,
            published_date="2025-03-01",
            effective_from="2025-04-01",
            effective_to="2027-03-31",
            expiry_date="2027-03-31",
            refresh_interval_days=180,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-3-fy24",
            version="FY24.1",
            title="Tariff Schedule FY24 (Superseded)",
            section="Clause 7.1: Legacy Time-of-Day Surcharge Matrix",
            page=27,
            author="Electricity Distribution Company",
            doc_type="Regulatory Tariff Filing",
            excerpt=(
                "Legacy FY24 Time-of-Day surcharge applied a +15% surcharge between "
                "18:00 and 21:00. Superseded by Tariff Schedule FY25 (+25% between 18:00 and 22:00)."
            ),
            keywords=["tariff", "tod", "fy24", "15%", "legacy", "surcharge", "2024"],
            jurisdiction="Maharashtra",
            consumer_category="Commercial HT",
            authority_level=AuthorityLevel.STATUTORY,
            published_date="2024-03-01",
            effective_from="2024-04-01",
            effective_to="2025-03-31",
            expiry_date="2025-03-31",
            refresh_interval_days=180,
            status=DocumentStatus.SUPERSEDED,
            superseded_by="src-3",
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-4",
            version="2025.2",
            title="Smart Meter Telemetry & Power Quality Code",
            section="Section 5.3: Voltage Sag/Swell & Power Factor Compliance",
            page=12,
            author="Central Electricity Authority (CEA)",
            doc_type="Technical Code & Compliance Manual",
            excerpt=(
                "Grid nominal single-phase voltage is 230V +/- 6% (safe operational band "
                "216.2V to 243.8V). Operational power factor must remain above 0.90 lag; "
                "falling below 0.85 incurs utility reactive penalty surcharges. Persistent "
                "0 kWh with active bus voltage indicates potential phase tampering, meter "
                "bypass, or localized circuit isolation."
            ),
            keywords=[
                "voltage", "power factor", "current", "reactive power", "kvar", "pf",
                "sag", "swell", "quality", "theft", "tamper", "bypass", "outage",
                "offline", "meter", "safe", "230v",
            ],
            jurisdiction="India",
            consumer_category="All",
            authority_level=AuthorityLevel.STATUTORY,
            published_date="2025-02-01",
            effective_from="2025-02-01",
            expiry_date="2028-02-01",
            refresh_interval_days=365,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-5",
            version="2024.12",
            title="Renewable Integration & BESS Dispatch Framework",
            section="Section 3.1: Evening Ramp Smoothing & BESS Dispatch",
            page=38,
            author="Grid Controller of India (POSOCO)",
            doc_type="Grid Integration Study",
            excerpt=(
                "Rapid solar photovoltaic generation drop-off between 17:30 and 19:30 "
                "(duck curve transition) creates steep net-load ramps up to 450 MW/hour. "
                "Utility-scale Battery Energy Storage Systems (BESS) must discharge at a "
                "minimum 0.8C rate during this ramp window to maintain grid frequency at "
                "50.00 Hz (+/-0.05 Hz) and suppress frequency excursions."
            ),
            keywords=[
                "renewable", "solar", "bess", "battery", "duck curve", "frequency",
                "50hz", "50 hz", "ramp", "storage", "smoothing", "green", "sustainability",
            ],
            jurisdiction="India",
            consumer_category="All",
            authority_level=AuthorityLevel.OPERATIONAL,
            published_date="2024-12-10",
            effective_from="2024-12-10",
            expiry_date="2027-12-10",
            refresh_interval_days=365,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
        KnowledgeDocument(
            doc_id="src-6",
            version="2025.1",
            title="BIS IS 16444 Smart Meter Functional Specification",
            section="Clause 9.2: Tamper Event Logging & Revenue Protection",
            page=19,
            author="Bureau of Indian Standards (BIS)",
            doc_type="National Technical Standard",
            excerpt=(
                "IS 16444 smart meters must log cover-open, neutral disturbance, magnetic "
                "influence, and zero-consumption-under-voltage events. Logged tamper flags "
                "serve as investigation triggers and require field inspection before "
                "confirming revenue fraud."
            ),
            keywords=[
                "is 16444", "bis", "tamper", "fraud", "bypass", "neutral", "cover",
                "meter", "revenue", "inspection", "audit",
            ],
            jurisdiction="India",
            consumer_category="All",
            authority_level=AuthorityLevel.STATUTORY,
            published_date="2025-01-20",
            effective_from="2025-01-20",
            expiry_date="2028-01-20",
            refresh_interval_days=365,
            status=DocumentStatus.ACTIVE,
            reviewed_at=now_iso,
        ),
    ]


class KnowledgeRegistry:
    """Versioned Knowledge Base registry enforcing applicability and freshness."""

    _instance: Optional["KnowledgeRegistry"] = None

    def __init__(self, registry_path: Optional[str] = None):
        default_path = os.getenv(
            "KNOWLEDGE_REGISTRY_PATH", "data/knowledge/knowledge_registry.json"
        )
        self._path = Path(registry_path or default_path)
        self._documents: Dict[str, KnowledgeDocument] = {}
        self._load_or_seed()

    @classmethod
    def get_instance(cls) -> "KnowledgeRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _load_or_seed(self) -> None:
        if self._path.exists():
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                for item in raw.get("documents", []):
                    doc = KnowledgeDocument(**item)
                    self._documents[doc.doc_id] = doc
                if self._documents:
                    return
            except Exception:
                pass
        for doc in _default_seed_documents():
            self._documents[doc.doc_id] = doc

    def _persist(self) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "documents": [d.model_dump() for d in self._documents.values()],
            }
            self._path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            # Persistence failure should not crash read-only or sandboxed environments
            pass

    def list_documents(self, include_inactive: bool = True) -> List[KnowledgeDocument]:
        docs = list(self._documents.values())
        if include_inactive:
            return docs
        return [d for d in docs if d.status == DocumentStatus.ACTIVE]

    def get_document(self, doc_id: str) -> Optional[KnowledgeDocument]:
        return self._documents.get(doc_id)

    def is_document_stale(
        self, doc: KnowledgeDocument, as_of_date: Optional[date] = None
    ) -> bool:
        ref_date = as_of_date or date.today()
        expiry = _parse_iso_date(doc.expiry_date)
        if expiry and ref_date > expiry:
            return True
        effective_to = _parse_iso_date(doc.effective_to)
        if effective_to and ref_date > effective_to:
            return True
        if not expiry:
            published = _parse_iso_date(doc.published_date)
            if published and doc.refresh_interval_days > 0:
                if ref_date > (published + timedelta(days=doc.refresh_interval_days * 2)):
                    return True
        return False

    def check_applicability(
        self,
        doc_id: str,
        jurisdiction: Optional[str] = None,
        consumer_category: Optional[str] = None,
        as_of_date: Optional[date] = None,
    ) -> ApplicabilityCheckResult:
        doc = self._documents.get(doc_id)
        if not doc:
            return ApplicabilityCheckResult(
                doc_id=doc_id,
                is_applicable=False,
                is_current=False,
                is_stale=True,
                status=DocumentStatus.EXPIRED,
                authority_level=AuthorityLevel.ADVISORY,
                reasons=["Document not found in KnowledgeRegistry."],
            )

        ref_date = as_of_date or date.today()
        reasons: List[str] = []
        is_stale = self.is_document_stale(doc, ref_date)
        is_current = doc.status == DocumentStatus.ACTIVE and not is_stale

        if doc.status == DocumentStatus.SUPERSEDED:
            reasons.append(
                f"Document is SUPERSEDED by '{doc.superseded_by}'."
            )
        elif doc.status == DocumentStatus.PENDING_REVIEW:
            reasons.append("Document is PENDING_REVIEW and not yet approved for production.")
        elif doc.status == DocumentStatus.EXPIRED or is_stale:
            reasons.append("Document is expired or past its effective/refresh window.")

        eff_from = _parse_iso_date(doc.effective_from)
        if eff_from and ref_date < eff_from:
            is_current = False
            reasons.append(f"Document is not yet effective (starts {doc.effective_from}).")

        jurisdiction_ok = True
        if jurisdiction and doc.jurisdiction.lower() not in ("india", "national", "all"):
            if jurisdiction.lower() not in doc.jurisdiction.lower():
                jurisdiction_ok = False
                reasons.append(
                    f"Jurisdiction mismatch: requested '{jurisdiction}', document covers '{doc.jurisdiction}'."
                )

        category_ok = True
        if consumer_category and doc.consumer_category.lower() != "all":
            if consumer_category.lower() not in doc.consumer_category.lower():
                category_ok = False
                reasons.append(
                    f"Consumer category mismatch: requested '{consumer_category}', document covers '{doc.consumer_category}'."
                )

        is_applicable = is_current and jurisdiction_ok and category_ok
        return ApplicabilityCheckResult(
            doc_id=doc.doc_id,
            is_applicable=is_applicable,
            is_current=is_current,
            is_stale=is_stale,
            status=doc.status,
            authority_level=doc.authority_level,
            reasons=reasons,
            superseded_by=doc.superseded_by,
        )

    def get_active_documents(
        self,
        as_of_date: Optional[date] = None,
        jurisdiction: Optional[str] = None,
        consumer_category: Optional[str] = None,
    ) -> List[KnowledgeDocument]:
        """Return only ACTIVE, non-expired, non-superseded documents."""
        active: List[KnowledgeDocument] = []
        for doc in self._documents.values():
            check = self.check_applicability(
                doc.doc_id,
                jurisdiction=jurisdiction,
                consumer_category=consumer_category,
                as_of_date=as_of_date,
            )
            if check.is_applicable:
                active.append(doc)
        return active

    def submit_for_review(self, doc: KnowledgeDocument) -> KnowledgeDocument:
        """Register new regulatory material in PENDING_REVIEW state."""
        pending = doc.model_copy(
            update={
                "status": DocumentStatus.PENDING_REVIEW,
                "reviewed_by": None,
                "reviewed_at": None,
            }
        )
        self._documents[pending.doc_id] = pending
        self._persist()
        return pending

    def approve_document(self, doc_id: str, reviewer: str) -> KnowledgeDocument:
        """Approve a PENDING_REVIEW document into ACTIVE status."""
        doc = self._documents.get(doc_id)
        if not doc:
            raise KeyError(f"Document '{doc_id}' not found.")
        approved = doc.model_copy(
            update={
                "status": DocumentStatus.ACTIVE,
                "reviewed_by": reviewer,
                "reviewed_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        self._documents[doc_id] = approved
        self._persist()
        return approved

    def supersede_document(self, old_doc_id: str, new_doc_id: str) -> KnowledgeDocument:
        """Mark an older regulatory document as SUPERSEDED by a newer version."""
        old_doc = self._documents.get(old_doc_id)
        if not old_doc:
            raise KeyError(f"Document '{old_doc_id}' not found.")
        if new_doc_id not in self._documents:
            raise KeyError(f"Replacement document '{new_doc_id}' not found.")
        updated = old_doc.model_copy(
            update={
                "status": DocumentStatus.SUPERSEDED,
                "superseded_by": new_doc_id,
                "effective_to": date.today().isoformat(),
            }
        )
        self._documents[old_doc_id] = updated
        self._persist()
        return updated
