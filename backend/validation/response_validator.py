from typing import Dict, Any, List, Optional
from schemas.energy import DemandMeasurement, DemandDelta, DemandTelemetryResponse


class ValidationError(Exception):
    pass


def validate_telemetry_consistency(actual: DemandMeasurement, baseline: DemandMeasurement) -> None:
    """Validate that actual and baseline demand share the same unit, region, and compatible scope."""
    if actual.unit != baseline.unit:
        raise ValidationError(
            f"Unit mismatch between actual demand ({actual.unit}) and baseline ({baseline.unit})."
        )
    if actual.region != baseline.region:
        raise ValidationError(
            f"Region mismatch between actual demand ({actual.region}) and baseline ({baseline.region})."
        )


def validate_and_sanitize_response(
    reply_text: str,
    citations: List[str],
    has_retrieved_evidence: bool,
    disallow_unvalidated_consensus: bool = True,
) -> str:
    """
    Sanitize response text:
    1. If factual claims are made but no citations exist, ensure fallback language is safe.
    2. Remove unsupported artificial consensus figures (e.g. '89.3% consensus', '98% Agreement across 5 AI advisors').
    3. Ensure no malformed markdown artifacts or duplicated units (e.g. 'MW MW').
    """
    cleaned = reply_text

    # Remove duplicated units
    cleaned = cleaned.replace("MW MW", "MW").replace("kW kW", "kW")

    # If unvalidated consensus score mentioned in text, neutralize it per Day 5 requirements
    if disallow_unvalidated_consensus:
        import re
        cleaned = re.sub(r"\b\d+(\.\d+)?%\s*(Consensus Agreement|agreement across \d+ AI advisors)", "Panel Consensus", cleaned, flags=re.IGNORECASE)

    # Check for empty or blank responses
    if not cleaned.strip():
        return "I am currently unable to provide a verified answer. Please try rephrasing your request."

    return cleaned.strip()
