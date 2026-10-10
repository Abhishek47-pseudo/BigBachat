from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from services.rag import get_rag_health_status
from schemas.chat import ChatMessageRequest, ChatMessageResponse
from routing.dispatcher import RequestDispatcher

router = APIRouter(prefix="/api", tags=["Chat & Intelligence"])


@router.get("/ai/health")
def ai_health_endpoint():
    """
    Diagnostic endpoint exposing FAISS Vector Store health, chunk count,
    embedding model, dimension, and Groq LLM integration status.
    """
    return get_rag_health_status()


@router.post("/chat", response_model=ChatMessageResponse)
def chat_endpoint(payload: ChatMessageRequest, db: Session = Depends(get_db)):
    """
    Energy Intelligence Chatbot implementing the BigBachat Implementation Roadmap:
    - Grounded intent routing
    - Zero energy tools invoked for greetings/identity
    - Deterministic demand calculations & verified telemetry
    - Official tariff verification without hallucinated claims
    - Tracing & observability across all stages
    """
    if not payload.message.strip():
        raise HTTPException(status_code=400, detail="Field 'message' cannot be empty.")

    response = RequestDispatcher.dispatch_request(payload)
    return response
