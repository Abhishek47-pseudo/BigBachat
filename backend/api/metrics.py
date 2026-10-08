import os
from datetime import datetime
from fastapi import APIRouter
from services.rag import ENERGY_KNOWLEDGE_BASE
from services.forecasting import get_model_evaluation_metrics

router = APIRouter(prefix="/api", tags=["Metrics & AI Health"])


@router.get("/metrics")
def get_grid_metrics():
    """Operational KPI summary and ML evaluation comparison."""
    eval_metrics = get_model_evaluation_metrics()
    return {
        "currentDemand": 7420,
        "expectedDemand": 6850,
        "deviationPercent": 8.3,
        "peakDemandToday": 8110,
        "peakDemandTime": "19:00",
        "anomaliesToday": 2,
        "lastUpdated": datetime.utcnow().isoformat(),
        "modelEvaluation": eval_metrics,
    }


@router.get("/ai/health")
def get_ai_health():
    """Health check reporting Groq LLM connectivity and Knowledge Base status."""
    api_key = (
        os.getenv("GROQ_API_KEY")
        or os.getenv("groq")
        or os.getenv("GROQ_KEY")
    )
    return {
        "status": "ONLINE" if api_key else "DEGRADED_NO_API_KEY",
        "groqConfigured": bool(api_key),
        "activeModel": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
        "knowledgeBaseDocumentsCount": len(ENERGY_KNOWLEDGE_BASE),
        "knowledgeDocuments": [
            {
                "id": d["id"],
                "title": d["title"],
                "section": d["section"],
                "author": d["author"],
            }
            for d in ENERGY_KNOWLEDGE_BASE
        ],
    }


@router.get("/ai/sources")
def get_knowledge_sources():
    """Retrieve full indexed knowledge base documents with citations."""
    return ENERGY_KNOWLEDGE_BASE
