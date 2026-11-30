"""
BigBachat — Central Numerical Consistency & AI Grounding Validator
Phase 19: Deterministic Calculations & Numerical Trust

Validates numerical claims, prevents duplicated unit formatting,
verifies percentage changes, and grounds AI responses against deterministic truths.
"""

from __future__ import annotations
import re
from typing import Dict, Any, List, Tuple, Optional


DUPLICATE_UNIT_PATTERNS = [
    (re.compile(r"₹\s*₹"), "₹"),
    (re.compile(r"\b(\d+)\s*MW\s*MW\b", re.IGNORECASE), r"\1 MW"),
    (re.compile(r"\b(\d+)\s*kWh\s*kWh\b", re.IGNORECASE), r"\1 kWh"),
    (re.compile(r"\b(\d+)\s*kW\s*kW\b", re.IGNORECASE), r"\1 kW"),
    (re.compile(r"%\s*%"), "%"),
    (re.compile(r"Rs\.?\s*Rs\.?", re.IGNORECASE), "₹"),
    (re.compile(r"₹\s*Rs\.?", re.IGNORECASE), "₹"),
]


def validate_and_sanitize_unit_formatting(text: str) -> Tuple[bool, str]:
    """
    Checks for and cleans duplicated currency/unit formatting in presentation text.
    Returns (had_duplication, sanitized_text).
    """
    had_duplication = False
    sanitized = text

    for pattern, replacement in DUPLICATE_UNIT_PATTERNS:
        if pattern.search(sanitized):
            had_duplication = True
            sanitized = pattern.sub(replacement, sanitized)

    return had_duplication, sanitized


def calculate_percentage_change_safe(old_val: float, new_val: float) -> float:
    """
    Safely calculates percentage change: ((new - old) / old) * 100.
    Handles zero denominator gracefully.
    """
    if old_val == 0:
        return 0.0 if new_val == 0 else 100.0
    return round(((new_val - old_val) / abs(old_val)) * 100.0, 2)


def verify_percentage_consistency(
    old_val: float,
    new_val: float,
    reported_pct: float,
    tolerance: float = 0.5,
) -> Tuple[bool, float]:
    """
    Verifies that a reported percentage matches deterministic calculation within tolerance.
    """
    expected_pct = calculate_percentage_change_safe(old_val, new_val)
    is_valid = abs(reported_pct - expected_pct) <= tolerance
    return is_valid, expected_pct


def extract_numbers_with_context(text: str) -> List[Dict[str, Any]]:
    """
    Extracts numerical tokens from text along with their associated measurement unit.
    """
    tokens = []
    # Match patterns like ₹1,200, 7420 MW, 225.5 kWh, +8.3%, 150 W
    pattern = re.compile(
        r"(?:(₹|Rs\.?)\s*)?([+-]?\d+(?:,\d+)*(?:\.\d+)?)\s*(MW|kW|kWh|kVAR|V|Hz|%|INR|kg_CO2)?",
        re.IGNORECASE,
    )
    for match in pattern.finditer(text):
        currency, num_str, unit = match.groups()
        clean_num_str = num_str.replace(",", "")
        try:
            val = float(clean_num_str)
            resolved_unit = "INR" if currency else (unit.upper() if unit else "NONE")
            tokens.append({
                "value": val,
                "unit": resolved_unit,
                "raw": match.group(0),
                "span": match.span(),
            })
        except ValueError:
            continue
    return tokens


def verify_ai_numerical_claims(
    ai_text: str,
    ground_truth_metrics: Dict[str, float],
    tolerance: float = 0.05,
) -> Dict[str, Any]:
    """
    Verifies numerical claims in AI responses against deterministic backend metrics.
    Flags fabricated or hallucinated values.
    """
    extracted = extract_numbers_with_context(ai_text)
    verified_claims = []
    unverified_claims = []

    gt_values = list(ground_truth_metrics.values())

    for item in extracted:
        val = item["value"]
        # Skip small integers like list item numbers 1, 2, 3 or hours
        if val in [1.0, 2.0, 3.0, 4.0, 5.0, 24.0, 48.0]:
            continue

        matched = False
        matching_key = None
        for k, gt_val in ground_truth_metrics.items():
            if gt_val == 0 and val == 0:
                matched = True
                matching_key = k
                break
            if gt_val != 0 and abs(val - gt_val) / abs(gt_val) <= tolerance:
                matched = True
                matching_key = k
                break

        if matched:
            verified_claims.append({
                "claimed_value": val,
                "unit": item["unit"],
                "ground_truth_key": matching_key,
                "ground_truth_value": ground_truth_metrics[matching_key],
            })
        else:
            # Significant numbers (> 10) that do not match ground truth
            if abs(val) > 10.0:
                unverified_claims.append({
                    "claimed_value": val,
                    "unit": item["unit"],
                    "raw_text": item["raw"],
                })

    has_hallucinations = len(unverified_claims) > 0
    grounding_score = (
        round((len(verified_claims) / max(1, len(verified_claims) + len(unverified_claims))) * 100.0, 1)
        if (verified_claims or unverified_claims)
        else 100.0
    )

    return {
        "grounding_score": grounding_score,
        "is_fully_grounded": not has_hallucinations,
        "verified_claims": verified_claims,
        "unverified_claims": unverified_claims,
    }
