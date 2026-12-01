"""Base Agent & Structured Deliberation Contracts (Phase 21 Steps 21.5 & 21.6)."""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from services.knowledge_registry import KnowledgeRegistry
from services.llm_client import ResilientLLMClient


class EvidenceItem(BaseModel):
    doc_id: str
    title: str
    section: Optional[str] = None
    excerpt: Optional[str] = None
    authority_level: str = "REGULATORY"
    effective_from: Optional[str] = None
    is_current: bool = True


class AgentClaim(BaseModel):
    claim: str
    value: Optional[float] = None
    unit: str = ""
    source_id: str
    verified: bool = True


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
    # Phase 21 additions (backwards-compatible defaults)
    evidence_items: List[EvidenceItem] = Field(default_factory=list)
    claims: List[AgentClaim] = Field(default_factory=list)
    is_simulated_context: bool = False
    abstained: bool = False
    abstention_reason: Optional[str] = None
    requires_human_review: bool = False
    confidence_description: str = "Evidence-backed analytical assessment"
    latency_ms: float = 0.0
    tool_failures: List[str] = Field(default_factory=list)


class BaseEnergyAgent:
    """Abstract Base Agent for BigBachat Multi-Agent Energy Operations Network."""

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
        self._llm_client = ResilientLLMClient()

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "name": self.name,
            "role": self.role,
            "icon": self.icon,
            "focus_areas": self.focus_areas,
            "assigned_doc_ids": self.assigned_doc_ids,
        }

    def build_evidence_items(self, doc_ids: List[str]) -> List[EvidenceItem]:
        """Resolve doc IDs against KnowledgeRegistry, ensuring only active/current docs are cited."""
        registry = KnowledgeRegistry.get_instance()
        items: List[EvidenceItem] = []
        for did in doc_ids:
            doc = registry.get_document(did)
            if not doc:
                continue
            check = registry.check_applicability(did)
            if not check.is_current and doc.superseded_by:
                # Automatically resolve to superseding current document
                replacement = registry.get_document(doc.superseded_by)
                if replacement:
                    doc = replacement
                    check = registry.check_applicability(doc.doc_id)
            items.append(
                EvidenceItem(
                    doc_id=doc.doc_id,
                    title=doc.title,
                    section=doc.section,
                    excerpt=doc.excerpt,
                    authority_level=doc.authority_level.value,
                    effective_from=doc.effective_from,
                    is_current=check.is_current,
                )
            )
        return items

    def _call_llm(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """Attempt LLM completion via ResilientLLMClient (returns None on fallback)."""
        if os.getenv("AI_DISABLE_LIVE_LLM", "false").lower() == "true":
            return None
        api_key = (
            os.getenv("GROQ_API_KEY")
            or os.getenv("groq")
            or os.getenv("GROQ_KEY")
        )
        if not api_key:
            return None

        res = self._llm_client.complete(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
            max_tokens=650,
        )
        if res.is_fallback or not res.is_complete:
            return None
        return res.content

    def deliberate(
        self,
        query: str,
        telemetry_context: Dict[str, Any],
        retrieved_docs: List[Dict[str, Any]],
    ) -> AgentDeliberation:
        """Must be implemented by concrete specialist agents."""
        raise NotImplementedError
