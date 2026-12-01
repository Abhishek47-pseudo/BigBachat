from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field
from schemas.energy import DemandTelemetryResponse
from schemas.response_contract import StructuredAIResponse


class Citation(BaseModel):
    id: str
    title: str
    section: Optional[str] = None
    page: Optional[int] = None
    author: Optional[str] = None
    doc_type: Optional[str] = None
    excerpt: Optional[str] = None
    url: Optional[str] = None


class ChatMessageRequest(BaseModel):
    message: str
    meterId: Optional[str] = None
    state: Optional[str] = None
    discom: Optional[str] = None
    consumerCategory: Optional[str] = None
    context: Optional[Dict[str, Any]] = None
    history: Optional[List[Dict[str, str]]] = None
    requestId: Optional[str] = None


class ChatMessageResponse(BaseModel):
    requestId: str
    intent: str
    reply: str
    text: str  # Backwards compatibility
    telemetry: Optional[DemandTelemetryResponse] = None
    liveContext: Optional[Dict[str, Any]] = None  # Backwards compatibility
    sources: List[str] = Field(default_factory=list)
    citations: List[Citation] = Field(default_factory=list)
    isInsufficient: bool = False
    requiresContext: bool = False
    missingContextFields: List[str] = Field(default_factory=list)
    suggestedFollowUps: List[str] = Field(default_factory=list)
    confidenceScore: Optional[float] = None
    modelUsed: Optional[str] = None
    trace: Optional[Dict[str, Any]] = None
    responseContract: Optional[StructuredAIResponse] = None
    uiFormatted: Optional[Dict[str, Any]] = None
