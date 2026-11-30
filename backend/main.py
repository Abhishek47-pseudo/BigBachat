import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from api.chat import router as chat_router
from api.forecast import router as forecast_router
from api.anomaly import router as anomaly_router
from api.meters import router as meters_router
from api.metrics import router as metrics_router
from api.multi_agent import router as multi_agent_router
from api.billing import router as billing_router
from api.gamification import router as gamification_router
from api.calculations import router as calculations_router

app = FastAPI(
    title="BigBachat Energy Intelligence API",
    description="Full-stack AI & Electricity Demand Analytics Backend powered by FastAPI, XGBoost Analytics, and Groq LLM RAG Layer.",
    version="1.0.0",
)

# CORS configuration allowing mobile app, emulator, and web dashboards
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(chat_router)
app.include_router(forecast_router)
app.include_router(anomaly_router)
app.include_router(meters_router)
app.include_router(metrics_router)
app.include_router(multi_agent_router)
app.include_router(billing_router)
app.include_router(gamification_router)
app.include_router(calculations_router)


@app.get("/")
def root():
    return {
        "system": "BigBachat Energy Intelligence Backend",
        "framework": "FastAPI",
        "status": "OPERATIONAL",
        "ai_engine": "Groq LLM (RAG grounded)",
        "docs_url": "/docs",
    }


@app.get("/healthz")
def healthz():
    """Liveness & readiness probe for Docker / Kubernetes container orchestration."""
    from database import engine
    db_status = "UP"
    try:
        with engine.connect() as conn:
            pass
    except Exception:
        db_status = "DEGRADED"

    return {
        "status": "HEALTHY" if db_status == "UP" else "DEGRADED",
        "database": db_status,
        "service": "bigbachat-backend",
    }


if __name__ == "__main__":
    port = int(os.getenv("PORT", "3000"))
    print(f"Starting FastAPI server on port {port}...")
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=True)
