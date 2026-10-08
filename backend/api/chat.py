from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from database import get_db, InstantaneousReading
from services.rag import query_energy_assistant, get_rag_health_status

router = APIRouter(prefix="/api", tags=["Chat & Intelligence"])


class ChatMessageRequest(BaseModel):
    message: str
    meterId: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    history: Optional[List[Dict[str, str]]] = None


@router.get("/ai/health")
def ai_health_endpoint():
    """
    Diagnostic endpoint exposing FAISS Vector Store health, chunk count,
    embedding model, dimension, and Groq LLM integration status.
    """
    return get_rag_health_status()


@router.post("/chat")
def chat_endpoint(payload: ChatMessageRequest, db: Session = Depends(get_db)):
    """Conversational Energy Intelligence Chatbot powered by Groq and RAG."""
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Field 'message' cannot be empty.")

    live_context = payload.context or {}
    if payload.meterId:
        try:
            last_reading = (
                db.query(InstantaneousReading)
                .filter(InstantaneousReading.meter_id == payload.meterId)
                .order_by(InstantaneousReading.timestamp.desc())
                .first()
            )
            if last_reading:
                live_context = {
                    "currentDemand": f"{last_reading.active_power_kw:.2f} kW",
                    "expectedDemand": "2.10 kW",
                    "deviation": "+12.4%",
                }
        except Exception:
            pass

    response = query_energy_assistant(
        message=payload.message,
        meter_id=payload.meterId,
        context=live_context,
        history=payload.history,
    )
    return response
