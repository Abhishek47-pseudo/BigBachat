"""Phase 21 Trustworthy AI, RAG & Multi-Agent Evaluation API Router."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from services.ai_tool_interface import AIToolInterface
from services.knowledge_registry import KnowledgeDocument, KnowledgeRegistry
from services.multi_agent_evaluator import MultiAgentEvaluator
from services.rag_evaluator import RAGEvaluator
from security.auth import AuthContext, Role, require_role

router = APIRouter(prefix="/api/ai", tags=["AI Evaluation & Knowledge Governance"])


class DocumentReviewAction(BaseModel):
    action: str  # "submit" | "approve" | "supersede"
    doc_id: str
    reviewer: Optional[str] = None
    new_doc_id: Optional[str] = None
    document: Optional[KnowledgeDocument] = None


@router.get("/knowledge/registry")
def get_knowledge_registry(include_inactive: bool = True):
    """List versioned regulatory documents, effective dates, and applicability statuses."""
    registry = KnowledgeRegistry.get_instance()
    docs = registry.list_documents(include_inactive=include_inactive)
    return {
        "total_documents": len(docs),
        "active_documents": len(registry.get_active_documents()),
        "documents": [
            {
                **d.model_dump(),
                "is_stale": registry.is_document_stale(d),
            }
            for d in docs
        ],
    }


@router.post("/knowledge/review")
def review_knowledge_document(
    payload: DocumentReviewAction,
    _auth: AuthContext = require_role(Role.OPERATOR),
):
    """Submit, approve, or supersede a regulatory document in KnowledgeRegistry."""
    registry = KnowledgeRegistry.get_instance()
    action = payload.action.lower()
    if action == "submit":
        if not payload.document:
            raise HTTPException(status_code=400, detail="Missing 'document' payload.")
        doc = registry.submit_for_review(payload.document)
        return {"status": "PENDING_REVIEW", "document": doc.model_dump()}
    if action == "approve":
        if not payload.reviewer:
            raise HTTPException(status_code=400, detail="Missing 'reviewer'.")
        try:
            doc = registry.approve_document(payload.doc_id, payload.reviewer)
            return {"status": "ACTIVE", "document": doc.model_dump()}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
    if action == "supersede":
        if not payload.new_doc_id:
            raise HTTPException(status_code=400, detail="Missing 'new_doc_id'.")
        try:
            doc = registry.supersede_document(payload.doc_id, payload.new_doc_id)
            return {"status": "SUPERSEDED", "document": doc.model_dump()}
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc))
    raise HTTPException(status_code=400, detail=f"Unsupported action '{payload.action}'.")


@router.get("/tools/schema")
def get_ai_tool_schemas():
    """Return JSON schemas for all typed backend AI tools."""
    return {"tools": AIToolInterface.get_tool_schemas()}


@router.post("/evaluate/rag")
def run_rag_evaluation() -> Dict[str, Any]:
    """Run expanded RAG benchmark evaluation comparing dense, lexical, and hybrid retrieval."""
    evaluator = RAGEvaluator()
    return evaluator.evaluate_end_to_end()


@router.post("/evaluate/multi-agent")
def run_multi_agent_evaluation() -> Dict[str, Any]:
    """Run multi-agent panel vs single-agent vs deterministic baseline evaluation."""
    return MultiAgentEvaluator.run_evaluation()
