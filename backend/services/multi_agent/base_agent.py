import os
import re
import json
from typing import Dict, Any, List, Optional
from pydantic import BaseModel, Field


class AgentDeliberation(BaseModel):
    agent_id: str
    agent_name: str
    agent_role: str
    perspective: str
    key_findings: List[str] = Field(default_factory=list)
    recommended_action: str
    regulatory_citations: List[str] = Field(default_factory=list)
    confidence: float = 0.90
    metrics_evaluated: Dict[str, Any] = Field(default_factory=dict)


class BaseEnergyAgent:
    """
    Abstract Base Agent for BigBachat Multi-Agent Energy Operations Network.
    Every specialized agent has a distinct domain persona, assigned statutory codes,
    and grounded analytical tools.
    """

    def __init__(
        self,
        agent_id: str,
        name: str,
        role: str,
        icon: str,
        focus_areas: List[str],
        assigned_doc_ids: List[str],
    ):
        self.agent_id = agent_id
        self.name = name
        self.role = role
        self.icon = icon
        self.focus_areas = focus_areas
        self.assigned_doc_ids = assigned_doc_ids

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role,
            "icon": self.icon,
            "focus_areas": self.focus_areas,
            "assigned_doc_ids": self.assigned_doc_ids,
        }

    def _call_llm(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Attempt LLM completion via Groq with multi-model fallback."""
        api_key = (
            os.getenv("GROQ_API_KEY")
            or os.getenv("groq")
            or os.getenv("GROQ_KEY")
        )
        if not api_key:
            return None

        try:
            import groq
            client = groq.Groq(api_key=api_key)
            preferred_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
            candidates = [preferred_model, "openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            for model in candidates:
                try:
                    resp = client.chat.completions.create(
                        model=model,
                        messages=messages,
                        temperature=0.2,
                        max_tokens=650,
                    )
                    return resp.choices[0].message.content
                except Exception as e:
                    print(f"[{self.name}] Model {model} error: {e}")
                    continue
        except Exception as e:
            print(f"[{self.name}] LLM invocation failed: {e}")

        return None

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        """Must be implemented by concrete specialist agents."""
        raise NotImplementedError
