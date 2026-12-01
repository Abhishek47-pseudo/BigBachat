"""Central UI Response Formatter (Phase 21 Step 21.3).

Normalizes Markdown, attaches status badges, freshness metadata, and verified
evidence cards so mobile and web clients render consistent, trustworthy AI outputs.
"""

from __future__ import annotations

from typing import Any, Dict

from schemas.response_contract import ResponseStatus, StructuredAIResponse

_STATUS_BADGES = {
    ResponseStatus.VERIFIED: {"label": "Verified", "tone": "success"},
    ResponseStatus.ESTIMATED: {"label": "Estimated", "tone": "info"},
    ResponseStatus.SIMULATED: {"label": "Simulated", "tone": "warning"},
    ResponseStatus.STALE: {"label": "Stale Data", "tone": "warning"},
    ResponseStatus.UNAVAILABLE: {"label": "Unavailable", "tone": "danger"},
}


class ResponseFormatter:
    """Central formatter converting StructuredAIResponse into UI-safe payloads."""

    @staticmethod
    def format_for_ui(contract: StructuredAIResponse) -> Dict[str, Any]:
        text = (contract.answer_text or "").strip()
        # Normalize excessive blank lines and duplicate units
        text = text.replace("MW MW", "MW").replace("kW kW", "kW")
        while "\n\n\n" in text:
            text = text.replace("\n\n\n", "\n\n")

        if not contract.is_complete:
            text = (
                "I could not complete a full verified response. "
                "Please retry or refine your query."
            )

        badge = _STATUS_BADGES.get(
            contract.response_status, {"label": "Unknown", "tone": "neutral"}
        )

        return {
            "requestId": contract.request_id,
            "formattedText": text,
            "status": contract.response_status.value,
            "statusBadge": badge,
            "sourceType": contract.source_type.value,
            "dataFreshnessTimestamp": contract.data_freshness_timestamp,
            "validationPassed": contract.validation_passed,
            "warnings": contract.validation_warnings,
            "evidenceCount": len(contract.evidence_references),
            "evidence": [ref.model_dump() for ref in contract.evidence_references],
            "verifiedNumericClaims": [
                c.model_dump() for c in contract.numeric_claims if c.verified
            ],
            "rejectedNumericClaims": [c.model_dump() for c in contract.rejected_claims],
        }
