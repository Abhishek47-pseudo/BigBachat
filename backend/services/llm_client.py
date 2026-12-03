"""Resilient LLM Client with Timeout, Rate-Limit, Structured Output & Fallback Handling.

Wraps Groq API calls with bounded timeouts, retry/backoff on rate limits,
strict JSON mode (`response_format`), schema validation, Markdown normalization,
completeness verification, and controlled fallback responses that never fabricate
missing metrics.
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Callable, Dict, List, Optional, Tuple, Type, TypeVar

from pydantic import BaseModel, ValidationError

T = TypeVar("T", bound=BaseModel)


class LLMCallResult(BaseModel):
    content: str
    model_used: str
    is_fallback: bool = False
    is_complete: bool = True
    error: Optional[str] = None
    latency_ms: float = 0.0


def strip_markdown_fences(text: str) -> str:
    """Remove outer ```json ... ``` or ``` ... ``` fences from LLM output."""
    cleaned = (text or "").strip()
    if cleaned.startswith("```"):
        # Drop opening fence line (e.g. ```json or ```)
        first_nl = cleaned.find("\n")
        if first_nl != -1:
            cleaned = cleaned[first_nl + 1 :]
        else:
            cleaned = cleaned[3:]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
    return cleaned.strip()


def _extract_balanced_json_object(text: str) -> Optional[str]:
    """Find the first balanced top-level `{ ... }` JSON object in text."""
    start = text.find("{")
    if start == -1:
        return None
    depth = 0
    in_string = False
    escape = False
    for idx in range(start, len(text)):
        ch = text[idx]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start : idx + 1]
    return None


def extract_json_payload(raw_text: str) -> Optional[Dict[str, Any]]:
    """Robustly extract a JSON object from LLM output, handling fences and preamble."""
    if not raw_text or not raw_text.strip():
        return None

    cleaned = strip_markdown_fences(raw_text)

    # 1. Direct parse
    for candidate in (cleaned, _extract_balanced_json_object(cleaned)):
        if not candidate:
            continue
        try:
            parsed = json.loads(candidate)
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            # Retry after removing trailing commas before } or ]
            fixed = re.sub(r",\s*([}\]])", r"\1", candidate)
            try:
                parsed = json.loads(fixed)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                continue

    return None


def normalize_markdown_for_chat(text: str) -> str:
    """Normalize LLM Markdown so mobile & web renderers display clean structure."""
    if not text:
        return ""
    cleaned = text.strip()
    # Normalize heading levels (#, ##, ####, etc.) to ### so CleanMessageMarkdown renders them uniformly
    cleaned = re.sub(r"(?m)^#{1,6}\s+", "### ", cleaned)
    # Remove standalone horizontal rules (--- or ***)
    cleaned = re.sub(r"(?m)^(?:-{3,}|\*{3,}|_{3,})\s*$", "", cleaned)
    # Normalize duplicated units
    cleaned = cleaned.replace("MW MW", "MW").replace("kW kW", "kW")
    # Collapse 3+ consecutive newlines into 2
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


class ResilientLLMClient:
    """Timeout-, rate-limit-, and schema-aware LLM invocation wrapper."""

    def __init__(
        self,
        timeout_seconds: Optional[float] = None,
        max_retries: Optional[int] = None,
        client_factory: Optional[Callable[[], Any]] = None,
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
        self.client_factory = client_factory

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

    def _get_client(self) -> Tuple[Optional[Any], Optional[str]]:
        if self.client_factory is not None:
            try:
                return self.client_factory(), None
            except Exception as exc:
                return None, f"Client init failed: {exc}"

        api_key = (
            os.getenv("GROQ_API_KEY")
            or os.getenv("groq")
            or os.getenv("GROQ_KEY")
        )
        if not api_key:
            return None, "GROQ_API_KEY not configured"

        try:
            import groq

            return groq.Groq(api_key=api_key, timeout=self.timeout_seconds), None
        except Exception as exc:
            return None, f"Groq client init failed: {exc}"

    def complete(
        self,
        messages: List[Dict[str, str]],
        models: Optional[List[str]] = None,
        temperature: float = 0.2,
        max_tokens: int = 700,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> LLMCallResult:
        if os.getenv("AI_DISABLE_LIVE_LLM", "false").lower() == "true":
            return self.controlled_fallback("Live LLM disabled via AI_DISABLE_LIVE_LLM")

        client, init_err = self._get_client()
        if client is None:
            return self.controlled_fallback(init_err or "GROQ_API_KEY not configured")

        preferred = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
        candidates = models or [preferred, "openai/gpt-oss-20b"]
        # Deduplicate while preserving order
        candidates = list(dict.fromkeys(candidates))
        start = time.perf_counter()

        last_err = "Unknown LLM error"
        for model in candidates:
            use_resp_format = response_format
            for attempt in range(self.max_retries + 1):
                try:
                    create_kwargs: Dict[str, Any] = {
                        "model": model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens,
                    }
                    if use_resp_format is not None:
                        create_kwargs["response_format"] = use_resp_format

                    resp = client.chat.completions.create(**create_kwargs)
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
                    # If model rejects response_format (e.g. 400 unsupported), retry once without it
                    if use_resp_format is not None and (
                        "response_format" in last_err.lower() or "json_object" in last_err.lower()
                    ):
                        use_resp_format = None
                        continue
                    is_rate_limit = "429" in last_err or "rate" in last_err.lower()
                    if is_rate_limit and attempt < self.max_retries:
                        time.sleep(0.25 * (attempt + 1))
                        continue
                    break

        return self.controlled_fallback(last_err)

    def complete_structured(
        self,
        messages: List[Dict[str, str]],
        schema_model: Type[T],
        models: Optional[List[str]] = None,
        temperature: float = 0.2,
        max_tokens: int = 900,
    ) -> Tuple[Optional[T], LLMCallResult]:
        """Invoke LLM in JSON mode and validate the parsed payload against `schema_model`."""
        result = self.complete(
            messages=messages,
            models=models,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format={"type": "json_object"},
        )
        if result.is_fallback or not result.content:
            return None, result

        payload = extract_json_payload(result.content)
        if payload is None:
            return None, result.model_copy(
                update={"error": "LLM response was not valid JSON"}
            )

        try:
            validated = schema_model.model_validate(payload)
            return validated, result
        except ValidationError as exc:
            return None, result.model_copy(
                update={"error": f"Schema validation failed: {exc}"}
            )
