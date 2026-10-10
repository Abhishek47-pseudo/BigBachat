import time
import uuid
import re
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone


SENSITIVE_PATTERNS = [
    re.compile(r"gsk_[a-zA-Z0-9]{20,}", re.IGNORECASE),  # Groq API keys
    re.compile(r"bearer\s+[a-zA-Z0-9_\-\.]{20,}", re.IGNORECASE),
]

SENSITIVE_KEYS = {
    "api_key", "groq_api_key", "password", "token", "secret", "authorization",
    "access_token", "private_key"
}


def redact_sensitive_data(obj: Any) -> Any:
    """Recursively redact API keys, tokens, and sensitive credentials."""
    if isinstance(obj, dict):
        redacted = {}
        for k, v in obj.items():
            if any(sens in k.lower() for sens in SENSITIVE_KEYS):
                redacted[k] = "[REDACTED_CREDENTIAL]"
            else:
                redacted[k] = redact_sensitive_data(v)
        return redacted
    elif isinstance(obj, list):
        return [redact_sensitive_data(item) for item in obj]
    elif isinstance(obj, str):
        val = obj
        for pat in SENSITIVE_PATTERNS:
            val = pat.sub("[REDACTED_API_KEY]", val)
        return val
    return obj


class RequestTrace:
    def __init__(self, query: str, request_id: Optional[str] = None):
        self.request_id = request_id or f"req-{uuid.uuid4().hex[:12]}"
        self.start_time = time.perf_counter()
        self.timestamp = datetime.now(timezone.utc).isoformat()
        self.normalized_query = query.strip()
        self.intent: Optional[str] = None
        self.telemetry_metadata: Optional[Dict[str, Any]] = None
        self.retrieval_doc_ids: List[str] = []
        self.retrieval_scores: List[float] = []
        self.agent_invocations: List[Dict[str, Any]] = []
        self.calculations: List[Dict[str, Any]] = []
        self.validation_errors: List[str] = []
        self.citations: List[str] = []
        self.status: str = "IN_PROGRESS"
        self.latency_ms: float = 0.0

    def record_intent(self, intent: str):
        self.intent = intent

    def record_telemetry(self, meta: Dict[str, Any]):
        self.telemetry_metadata = redact_sensitive_data(meta)

    def record_retrieval(self, doc_ids: List[str], scores: Optional[List[float]] = None):
        self.retrieval_doc_ids = doc_ids
        if scores:
            self.retrieval_scores = scores

    def record_agent_invocation(self, agent_id: str, action: str, output_summary: str):
        self.agent_invocations.append({
            "agent_id": agent_id,
            "action": action,
            "summary": output_summary[:200],
        })

    def record_calculation(self, formula: str, inputs: Dict[str, Any], result: Any):
        self.calculations.append({
            "formula": formula,
            "inputs": inputs,
            "result": result,
        })

    def record_validation_error(self, error: str):
        self.validation_errors.append(error)

    def record_citations(self, citations: List[str]):
        self.citations = citations

    def finish(self, status: str = "SUCCESS") -> Dict[str, Any]:
        self.latency_ms = round((time.perf_counter() - self.start_time) * 1000.0, 2)
        self.status = status
        return self.to_dict()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "requestId": self.request_id,
            "timestamp": self.timestamp,
            "query": self.normalized_query,
            "intent": self.intent,
            "telemetry": self.telemetry_metadata,
            "retrievedDocs": self.retrieval_doc_ids,
            "calculations": self.calculations,
            "validationErrors": self.validation_errors,
            "citations": self.citations,
            "status": self.status,
            "latencyMs": self.latency_ms,
        }
