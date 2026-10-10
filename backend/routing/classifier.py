import re
from enum import Enum


class Intent(str, Enum):
    GREETING_IDENTITY = "greeting_identity"
    LIVE_DEMAND = "live_demand"
    DEMAND_EXPLANATION = "demand_explanation"
    TARIFF_ADVICE = "tariff_advice"
    FORECASTING = "forecasting"
    METER_SAFETY = "meter_safety"
    OUT_OF_SCOPE = "out_of_scope"
    UNKNOWN = "unknown"


GREETING_PATTERNS = [
    r"^(hi|hello|hey|greetings|namaste|good morning|good evening|good afternoon)\b",
    r"\bwhat is your name\b",
    r"\bwho are you\b",
    r"\bwhat are you\b",
    r"\btell me about yourself\b",
    r"\bintroduce yourself\b",
    r"\bwhat can you do\b",
    r"\bhow can you help\b",
]

OUT_OF_SCOPE_WORDS = [
    "recipe", "cookie", "cake", "movie", "actor", "joke", "poem", "song",
    "crypto", "bitcoin", "ethereum", "football", "cricket score",
]

LIVE_DEMAND_PATTERNS = [
    r"\bcurrent demand\b",
    r"\blive demand\b",
    r"\bwhat is the demand right now\b",
    r"\bcurrent power\b",
    r"\bpresent load\b",
    r"\bpower draw right now\b",
    r"\bwhat is the load now\b",
    r"\bshow demand\b",
]

DEMAND_EXPLANATION_PATTERNS = [
    r"\bwhy (did|is|has) demand (increase|increased|surge|surged|high|spike|spiked)\b",
    r"\bwhy was (electricity|power) demand so high\b",
    r"\bwhat caused (the|this) (surge|spike|jump|increase|peak)\b",
    r"\bwhy did (power|electricity) spike\b",
    r"\bexplain the surge\b",
    r"\broot cause of\b",
]

TARIFF_PATTERNS = [
    r"\b(tariff|bill|rates?|charges?|surcharge|tod|time of day|cost|pricing|save on|lower .* bill)\b",
    r"\b(150 bill|₹\s*150|rs\.?\s*150)\b",
    r"\b25% higher\b",
    r"\bafter 6 pm\b",
    r"\bpeak hours?\b",
]

FORECAST_PATTERNS = [
    r"\b(forecast|prediction|tomorrow'?s demand|next 24 hours|next 7 days|upcoming peak)\b",
]

METER_SAFETY_PATTERNS = [
    r"\b(voltage|power factor|pf|tamper|theft|bypass|sag|swell|frequency|50 hz|hertz)\b",
]


def classify_intent(query: str) -> Intent:
    """
    Classify query into an explicit intent.
    Ensures greetings and identity queries are never dispatched to energy tools.
    """
    q = query.strip().lower()

    # 1. Check Out of Scope
    if any(re.search(rf"\b{re.escape(w)}\b", q) for w in OUT_OF_SCOPE_WORDS):
        return Intent.OUT_OF_SCOPE

    # 2. Check Greetings and Identity first
    for pat in GREETING_PATTERNS:
        if re.search(pat, q):
            return Intent.GREETING_IDENTITY

    # 3. Demand Explanation (e.g. "Why did demand increase?")
    for pat in DEMAND_EXPLANATION_PATTERNS:
        if re.search(pat, q):
            return Intent.DEMAND_EXPLANATION

    # 4. Live Demand
    for pat in LIVE_DEMAND_PATTERNS:
        if re.search(pat, q):
            return Intent.LIVE_DEMAND

    # 5. Tariff & Billing Advice
    for pat in TARIFF_PATTERNS:
        if re.search(pat, q):
            return Intent.TARIFF_ADVICE

    # 6. Forecasting
    for pat in FORECAST_PATTERNS:
        if re.search(pat, q):
            return Intent.FORECASTING

    # 7. Meter Safety
    for pat in METER_SAFETY_PATTERNS:
        if re.search(pat, q):
            return Intent.METER_SAFETY

    return Intent.UNKNOWN
