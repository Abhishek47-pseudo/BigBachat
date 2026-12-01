"""Resilient LLM Client with Timeout, Rate-Limit & Fallback Handling (Phase 21 Step 21.3).

Wraps Groq API calls with bounded timeouts, retry/backoff on rate limits,
completeness verification, and controlled fallback responses that never
fabricate missing metrics.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class LLMCallResult(BaseModel):
    content: str
    model_used: str
    is_fallback: bool = False
    is_complete: bool = True
    error: Optional[str] = None
    latency_ms: float = 0.0


class ResilientLLMClient:
    """Timeout- and rate-limit-aware LLM invocation wrapper."""

    def __init__(
        self,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
    ):
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else float(os.getenv("AI_LLM_TIMEOUT_SECONDS", "12.0"))
        )
        self.max_retries = (
            max_retries
            if max_retries is not None
            else int(os.getenv("AI_LLM_MAX_RETRIES", "2"))
        )

    @staticmethod
    def controlled_fallback(reason: str = "LLM service unavailable") -> LLMCallResult:
        """Return a safe fallback that never fabricates missing metrics."""
        return LLMCallResult(
            content=(
                "Live AI synthesis is temporarily unavailable. "
                "No estimated or synthetic metrics have been generated. "
                "Please rely on the verified deterministic endpoints or try again shortly."
            ),
            model_used="controlled-fallback",
            is_fallback=True,
            is_complete=True,
            error=reason,
            latency_ms=0.0,
        )

    def complete(
        self,
        messages: List[Dict[str, str]],
        models: Optional[List[str]] = None,
        temperature: float = 0.2,
        max_tokens: int = 700,
    ) -> LLMCallResult:
        api_key = (
            os.getenv("GROQ_API_KEY")
            or os.getenv("groq")
            or os.getenv("GROQ_KEY")
        )
        if not api_key:
            return self.controlled_fallback("GROQ_API_KEY not configured")

        preferred = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        candidates = models or [preferred, "openai/gpt-oss-20b"]
        start = time.perf_counter()

        try:
            import groq

            client = groq.Groq(api_key=api_key, timeout=self.timeout_seconds)
        except Exception as exc:
            return self.controlled_fallback(f"Groq client init failed: {exc}")

        last_err = "Unknown LLM error"
        for model in candidates:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=temperature,
                        max_tokens=max_tokens,
                    )
                    choice = resp.choices[0]
                    text = (choice.message.content or "").strip()
                    finish_reason = getattr(choice, "finish_reason", "stop")
                    elapsed = round((time.perf_counter() - start) * 1000.0, 2)

                    if not text or finish_reason == "length":
                        return LLMCallResult(
                            content=text or self.controlled_fallback("Incomplete LLM output").content,
                            model_used=model,
                            is_fallback=not bool(text),
                            is_complete=False if finish_reason == "length" else bool(text),
                            error="Response truncated at token limit" if finish_reason == "length" else None,
                            latency_ms=elapsed,
                        )

                    return LLMCallResult(
                        content=text,
                        model_used=model,
                        is_fallback=False,
                        is_complete=True,
                        latency_ms=elapsed,
                    )
                except Exception as exc:
                    last_err = str(exc)
                    is_rate_limit = "429" in last_err or "rate" in last_err.lower()
                    if is_rate_limit and attempt < self.max_retries:
                        time.sleep(0.25 * (attempt + 1))
                        continue
                    break

        return self.controlled_fallback(last_err)
