"""Step 24.1 — Official Tariff Integration & Revision Management Service."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional

from schemas.integrations import (
    IntegrationDescriptor,
    IntegrationPermission,
    TariffIngestionPayload,
    TariffScheduleRecord,
    TariffSlabSchema,
)
from services.integrations.base import (
    ExternalIntegrationAdapter,
    execute_with_reliability,
    get_health_monitor,
)


AUTHORITATIVE_DISCOM_SOURCES: List[Dict[str, str]] = [
    {
        "authority": "MERC",
        "state": "Maharashtra",
        "discom": "MSEDCL",
        "portal_url": "https://merc.gov.in/tariff-orders/",
        "update_cadence": "annual",
    },
    {
        "authority": "KERC",
        "state": "Karnataka",
        "discom": "BESCOM",
        "portal_url": "https://kerc.karnataka.gov.in/tariff-orders",
        "update_cadence": "annual",
    },
    {
        "authority": "UPERC",
        "state": "Uttar Pradesh",
        "discom": "PVVNL",
        "portal_url": "https://www.uperc.org/TariffOrders.aspx",
        "update_cadence": "annual",
    },
    {
        "authority": "DERC",
        "state": "Delhi",
        "discom": "BRPL",
        "portal_url": "https://www.derc.gov.in/tariff-orders",
        "update_cadence": "annual",
    },
]


def _seed_tariff_records() -> List[Dict[str, Any]]:
    now = datetime.now(timezone.utc).isoformat()
    return [
        {
            "revision_id": "rev-msedcl-lt1-fy25",
            "authority": "MERC",
            "state": "Maharashtra",
            "discom": "MSEDCL",
            "category": "Domestic LT-I Residential",
            "order_id": "MERC/Order-2024/092",
            "effective_from": "2024-04-01",
            "effective_to": "2026-03-31",
            "status": "active",
            "slabs": [
                {"min_units": 0, "max_units": 100, "rate_per_kwh": 3.36},
                {"min_units": 101, "max_units": 300, "rate_per_kwh": 7.34},
                {"min_units": 301, "max_units": 500, "rate_per_kwh": 10.37},
                {"min_units": 501, "max_units": 99999, "rate_per_kwh": 11.86},
            ],
            "fixed_charge_single_phase": 115.0,
            "tod_peak_start_hour": None,
            "tod_peak_end_hour": None,
            "tod_peak_surcharge_percent": 0.0,
            "source_url": "https://merc.gov.in/tariff/orders/FY25_Domestic_LT.pdf",
            "checksum": hashlib.sha256(b"MERC/Order-2024/092-LT1").hexdigest()[:16],
            "fetched_at": now,
            "confidence": 1.0,
            "validation_errors": [],
            "review_note": "Seeded authoritative MERC FY25 domestic schedule",
        },
        {
            "revision_id": "rev-msedcl-ht-fy25",
            "authority": "MERC",
            "state": "Maharashtra",
            "discom": "MSEDCL",
            "category": "High-Tension Commercial",
            "order_id": "MERC/Order-2024/091",
            "effective_from": "2024-04-01",
            "effective_to": "2026-03-31",
            "status": "active",
            "slabs": [
                {"min_units": 0, "max_units": 999999, "rate_per_kwh": 8.95},
            ],
            "fixed_charge_single_phase": 450.0,
            "tod_peak_start_hour": 18,
            "tod_peak_end_hour": 22,
            "tod_peak_surcharge_percent": 25.0,
            "source_url": "https://merc.gov.in/tariff/orders/FY25_MSEDCL_Schedule.pdf",
            "checksum": hashlib.sha256(b"MERC/Order-2024/091-HT").hexdigest()[:16],
            "fetched_at": now,
            "confidence": 1.0,
            "validation_errors": [],
            "review_note": "Seeded authoritative MERC FY25 HT commercial schedule",
        },
    ]


class OfficialTariffIntegrationService(ExternalIntegrationAdapter):
    """Ingests, validates, versions, and serves authoritative DISCOM tariff schedules."""

    INTEGRATION_ID = "official_tariff_registry"

    def __init__(self, store_path: Optional[str] = None) -> None:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
        self._store_path = store_path or os.path.join(root, "data", "integrations", "tariff_registry.json")
        self._records: List[TariffScheduleRecord] = []
        get_health_monitor().register(self.descriptor())
        self._load()

    def descriptor(self) -> IntegrationDescriptor:
        return IntegrationDescriptor(
            integration_id=self.INTEGRATION_ID,
            name="Official DISCOM Tariff Registry",
            category="tariff",
            source="MERC / KERC / UPERC / DERC Official Tariff Orders",
            documentation="Ingests, validates, and versions official state electricity regulatory tariff orders with manual review gates.",
            refresh_interval_minutes=1440,
            freshness_policy_minutes=10080,  # 7 days
            permissions=[IntegrationPermission.READ_ONLY, IntegrationPermission.INGEST],
            timeout_seconds=8.0,
            max_retries=2,
        )

    def _load(self) -> None:
        if os.path.exists(self._store_path):
            try:
                with open(self._store_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                self._records = [TariffScheduleRecord(**item) for item in raw]
                return
            except Exception:
                self._records = []
        self._records = [TariffScheduleRecord(**item) for item in _seed_tariff_records()]
        self._save()

    def _save(self) -> None:
        os.makedirs(os.path.dirname(self._store_path), exist_ok=True)
        with open(self._store_path, "w", encoding="utf-8") as f:
            json.dump([r.model_dump() for r in self._records], f, indent=2)

    @staticmethod
    def validate_payload(payload: TariffIngestionPayload) -> List[str]:
        errors: List[str] = []
        if not payload.source_url.startswith(("http://", "https://")):
            errors.append("source_url must be a valid HTTP/HTTPS regulatory URL.")
        if not payload.order_id.strip():
            errors.append("order_id is required for regulatory traceability.")

        try:
            eff_from = date.fromisoformat(payload.effective_from)
            if payload.effective_to:
                eff_to = date.fromisoformat(payload.effective_to)
                if eff_to < eff_from:
                    errors.append("effective_to cannot be earlier than effective_from.")
        except ValueError:
            errors.append("effective_from and effective_to must be ISO dates (YYYY-MM-DD).")

        if not payload.slabs:
            errors.append("At least one consumption slab is required.")
        else:
            sorted_slabs = sorted(payload.slabs, key=lambda s: s.min_units)
            prev_max: Optional[float] = None
            for idx, slab in enumerate(sorted_slabs):
                if slab.min_units >= slab.max_units:
                    errors.append(f"Slab {idx + 1} has min_units >= max_units.")
                if prev_max is not None and slab.min_units <= prev_max:
                    errors.append(f"Slab {idx + 1} overlaps with previous slab (min_units={slab.min_units}, prev_max={prev_max}).")
                prev_max = slab.max_units

        return errors

    def ingest_tariff(
        self,
        payload: TariffIngestionPayload,
        auto_activate_min_confidence: float = 0.85,
    ) -> TariffScheduleRecord:
        """Validate and ingest a tariff revision; low-confidence or invalid entries go to review or fail."""
        def _do_ingest() -> TariffScheduleRecord:
            validation_errors = self.validate_payload(payload)
            canonical_str = json.dumps(payload.model_dump(), sort_keys=True)
            checksum = hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()[:16]
            revision_id = f"rev-{payload.discom.lower()}-{checksum[:8]}"

            if validation_errors:
                status = "pending_review"
            elif payload.confidence < auto_activate_min_confidence:
                status = "pending_review"
            else:
                status = "active"
                self._supersede_existing(payload.state, payload.discom, payload.category)

            record = TariffScheduleRecord(
                revision_id=revision_id,
                authority=payload.authority,
                state=payload.state,
                discom=payload.discom,
                category=payload.category,
                order_id=payload.order_id,
                effective_from=payload.effective_from,
                effective_to=payload.effective_to,
                status=status,
                slabs=sorted(payload.slabs, key=lambda s: s.min_units),
                fixed_charge_single_phase=payload.fixed_charge_single_phase,
                tod_peak_start_hour=payload.tod_peak_start_hour,
                tod_peak_end_hour=payload.tod_peak_end_hour,
                tod_peak_surcharge_percent=payload.tod_peak_surcharge_percent,
                source_url=payload.source_url,
                checksum=checksum,
                fetched_at=datetime.now(timezone.utc).isoformat(),
                confidence=payload.confidence,
                validation_errors=validation_errors,
            )
            self._records = [r for r in self._records if r.revision_id != revision_id]
            self._records.append(record)
            self._save()
            return record

        ok, rec, err = execute_with_reliability(self.INTEGRATION_ID, _do_ingest, max_retries=0)
        if not ok or rec is None:
            raise RuntimeError(err or "Tariff ingestion failed")
        return rec

    def _supersede_existing(self, state: str, discom: str, category: str) -> None:
        for r in self._records:
            if (
                r.state.lower() == state.lower()
                and r.discom.lower() == discom.lower()
                and r.category.lower() == category.lower()
                and r.status == "active"
            ):
                r.status = "superseded"

    def review_revision(self, revision_id: str, decision: str, note: Optional[str] = None) -> TariffScheduleRecord:
        decision_norm = decision.strip().lower()
        if decision_norm not in ("approve", "reject"):
            raise ValueError("decision must be 'approve' or 'reject'.")

        target = next((r for r in self._records if r.revision_id == revision_id), None)
        if target is None:
            raise KeyError(f"Tariff revision '{revision_id}' not found.")

        if decision_norm == "approve":
            if target.validation_errors:
                raise ValueError(
                    "Cannot activate revision with unresolved validation errors: "
                    + "; ".join(target.validation_errors)
                )
            self._supersede_existing(target.state, target.discom, target.category)
            target.status = "active"
        else:
            target.status = "rejected"

        target.review_note = note
        self._save()
        return target

    def list_revisions(
        self,
        status: Optional[str] = None,
        discom: Optional[str] = None,
    ) -> List[TariffScheduleRecord]:
        results = self._records
        if status:
            results = [r for r in results if r.status == status]
        if discom:
            results = [r for r in results if r.discom.lower() == discom.lower()]
        return results

    def get_active_tariff(
        self,
        state: str = "Maharashtra",
        discom: str = "MSEDCL",
        category: str = "Domestic LT-I Residential",
    ) -> Optional[TariffScheduleRecord]:
        for r in self._records:
            if (
                r.status == "active"
                and r.state.lower() == state.lower()
                and r.discom.lower() == discom.lower()
                and r.category.lower() == category.lower()
            ):
                return r
        return None

    def list_sources(self) -> List[Dict[str, str]]:
        return list(AUTHORITATIVE_DISCOM_SOURCES)


_tariff_integration_singleton: Optional[OfficialTariffIntegrationService] = None


def get_tariff_integration_service() -> OfficialTariffIntegrationService:
    global _tariff_integration_singleton
    if _tariff_integration_singleton is None:
        _tariff_integration_singleton = OfficialTariffIntegrationService()
    return _tariff_integration_singleton
