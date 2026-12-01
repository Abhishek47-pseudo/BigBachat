"""AI Response Validation & Claim Grounding (Phase 21 Steps 21.2 & 21.3).

Validates generated AI responses against:
1. Numeric consistency with authoritative backend tool facts & retrieved evidence.
2. Unit and data freshness checks.
3. Citation verification against retrieved evidence IDs.
4. Markdown structure and completeness checks.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from schemas.ai_tools import NumericFact
from schemas.response_contract import (
    NumericClaim,
    ResponseStatus,
    StructuredAIResponse,
)

# Matches numbers followed by common energy/tariff units, or currency prefix
_UNIT_NUMBER_PATTERN = re.compile(
    r"(?:(₹|INR|Rs\.?)\s*([0-9][0-9,]*(?:\.[0-9]+)?))"
    r"|"
    r"(?:([0-9][0-9,]*(?:\.[0-9]+)?)\s*(MW|kW|kWh|MWh|Hz|V|%))",
    re.IGNORECASE,
)

_CITATION_PATTERN = re.compile(r"\[(src-[a-zA-Z0-9_-]+)\]")


def extract_numeric_claims_from_text(text: str) -> List[NumericClaim]:
    """Extract numeric claims with explicit units or currency symbols from text."""
    claims: List[NumericClaim] = []
    for match in _UNIT_NUMBER_PATTERN.finditer(text or ""):
        if match.group(2):
            raw_num = match.group(2).replace(",", "")
            unit = "INR"
        else:
            raw_num = match.group(3).replace(",", "")
            unit = match.group(4) or ""
        try:
            val = float(raw_num)
        except ValueError:
            continue
        claims.append(
            NumericClaim(
                label=match.group(0).strip(),
                value=val,
                unit=unit,
                verified=False,
            )
        )
    return claims


def validate_numeric_consistency(
    claims: List[NumericClaim],
    authoritative_facts: List[NumericFact],
    retrieved_excerpts: Optional[List[str]] = None,
    tolerance_pct: Optional[float] = None,
) -> Tuple[List[NumericClaim], List[NumericClaim]]:
    """Verify extracted numeric claims against backend tool facts & retrieved text.

    Returns:
        (verified_claims, rejected_claims)
    """
    tol = (
        tolerance_pct
        if tolerance_pct is not None
        else float(os.getenv("AI_CLAIM_TOLERANCE_PCT", "1.0"))
    )
    excerpt_blob = " ".join(retrieved_excerpts or [])
    excerpt_nums = {c.value for c in extract_numeric_claims_from_text(excerpt_blob)}

    verified: List[NumericClaim] = []
    rejected: List[NumericClaim] = []

    for claim in claims:
        matched_fact: Optional[NumericFact] = None
        for fact in authoritative_facts:
            if fact.unit.lower() == claim.unit.lower() or not claim.unit:
                denom = max(abs(fact.value), 1e-6)
                diff_pct = abs(claim.value - fact.value) / denom * 100.0
                if diff_pct <= max(tol, fact.tolerance_pct):
                    matched_fact = fact
                    break

        if matched_fact:
            verified.append(
                claim.model_copy(
                    update={
                        "verified": True,
                        "source_id": matched_fact.source_id,
                        "reason": f"Matched backend fact '{matched_fact.key}'",
                    }
                )
            )
        elif any(abs(claim.value - en) <= 1e-3 for en in excerpt_nums):
            verified.append(
                claim.model_copy(
                    update={
                        "verified": True,
                        "source_id": "retrieved-evidence",
                        "reason": "Matched retrieved regulatory excerpt",
                    }
                )
            )
        else:
            rejected.append(
                claim.model_copy(
                    update={
                        "verified": False,
                        "reason": "Unsupported numeric claim not found in backend facts or retrieved evidence.",
                    }
                )
            )

    return verified, rejected


def validate_citations_against_evidence(
    text: str, retrieved_doc_ids: List[str]
) -> Tuple[List[str], List[str]]:
    """Return (valid_citations, invalid_citations) found in text."""
    found = list(dict.fromkeys(_CITATION_PATTERN.findall(text or "")))
    allowed = set(retrieved_doc_ids)
    valid = [cid for cid in found if cid in allowed]
    invalid = [cid for cid in found if cid not in allowed]
    return valid, invalid


def validate_data_freshness(
    freshness_ts: Optional[str], max_age_hours: Optional[float] = None
) -> Tuple[bool, Optional[str]]:
    """Check whether data_freshness_timestamp is within acceptable age."""
    if not freshness_ts:
        return False, "Missing data freshness timestamp."
    limit_hours = (
        max_age_hours
        if max_age_hours is not None
        else float(os.getenv("TELEMETRY_FRESHNESS_HOURS", "3.0"))
    )
    try:
        ts_clean = freshness_ts.replace("Z", "+00:00")
        parsed = datetime.fromisoformat(ts_clean)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - parsed).total_seconds() / 3600.0
        if age_hours > limit_hours:
            return False, f"Data is stale ({age_hours:.1f}h old > {limit_hours:.1f}h limit)."
        return True, None
    except Exception:
        return True, None


def validate_markdown_structure(text: str) -> Tuple[bool, List[str]]:
    """Validate Markdown structure and detect incomplete/truncated responses."""
    warnings: List[str] = []
    stripped = (text or "").strip()
    if not stripped:
        return False, ["Response text is empty."]

    if stripped.count("```") % 2 != 0:
        warnings.append("Unclosed Markdown code fence detected.")

    if stripped.count("**") % 2 != 0:
        warnings.append("Unbalanced bold Markdown markers detected.")

    if stripped.endswith("...") or stripped.endswith("…"):
        warnings.append("Response appears truncated with trailing ellipsis.")

    is_complete = len(warnings) == 0
    return is_complete, warnings


def validate_structured_response(
    response: StructuredAIResponse,
    authoritative_facts: Optional[List[NumericFact]] = None,
    retrieved_docs: Optional[List[Dict[str, Any]]] = None,
    strict: Optional[bool] = None,
) -> StructuredAIResponse:
    """Validate a StructuredAIResponse against numeric facts, citations, freshness, and Markdown."""
    strict_mode = (
        strict
        if strict is not None
        else os.getenv("AI_RESPONSE_STRICT_VALIDATION", "true").lower() == "true"
    )
    facts = authoritative_facts or []
    docs = retrieved_docs or []
    doc_ids = [str(d.get("id") or d.get("doc_id")) for d in docs if d.get("id") or d.get("doc_id")]
    excerpts = [str(d.get("excerpt") or d.get("text") or "") for d in docs]

    warnings: List[str] = list(response.validation_warnings)

    # 1. Markdown & completeness check
    is_complete, md_warnings = validate_markdown_structure(response.answer_text)
    warnings.extend(md_warnings)

    # 2. Citation verification
    _, invalid_cits = validate_citations_against_evidence(response.answer_text, doc_ids)
    if invalid_cits:
        warnings.append(f"Ungrounded citations referenced: {', '.join(invalid_cits)}")

    # 3. Numeric claim verification
    extracted_claims = extract_numeric_claims_from_text(response.answer_text)
    verified_claims, rejected_claims = validate_numeric_consistency(
        extracted_claims, facts, retrieved_excerpts=excerpts
    )
    if rejected_claims:
        warnings.append(
            f"Rejected {len(rejected_claims)} unsupported numeric claim(s)."
        )

    # 4. Freshness check (only downgrade VERIFIED -> STALE if telemetry is stale)
    is_fresh, fresh_msg = validate_data_freshness(response.data_freshness_timestamp)
    new_status = response.response_status
    if not is_fresh and fresh_msg:
        warnings.append(fresh_msg)
        if new_status == ResponseStatus.VERIFIED:
            new_status = ResponseStatus.STALE

    if not is_complete and new_status == ResponseStatus.VERIFIED:
        new_status = ResponseStatus.UNAVAILABLE

    validation_passed = (
        is_complete
        and len(invalid_cits) == 0
        and (not strict_mode or len(rejected_claims) == 0)
    )

    return response.model_copy(
        update={
            "numeric_claims": verified_claims + rejected_claims,
            "rejected_claims": rejected_claims,
            "response_status": new_status,
            "is_complete": is_complete,
            "validation_passed": validation_passed,
            "validation_warnings": list(dict.fromkeys(warnings)),
        }
    )
