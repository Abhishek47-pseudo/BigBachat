import os
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"
import uvicorn
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from config.settings import get_settings, validate_startup_config
from observability.logger import configure_logging, get_logger
from observability.middleware import RequestObservabilityMiddleware
from security.rate_limiter import RateLimitMiddleware
from security.sanitizer import SecurityHeadersMiddleware

from api.auth import router as auth_router
from api.households import router as households_router
from api.chat import router as chat_router
from api.forecast import router as forecast_router
from api.anomaly import router as anomaly_router
from api.meters import router as meters_router
from api.metrics import router as metrics_router
from api.multi_agent import router as multi_agent_router
from api.billing import router as billing_router
from api.gamification import router as gamification_router
from api.calculations import router as calculations_router
from api.forecasting_validation import router as forecasting_validation_router
from api.ai_evaluation import router as ai_evaluation_router
from api.infra import router as infra_router
from api.explainability import router as explainability_router
from api.integrations import router as integrations_router
from api.notifications import router as notifications_router
from api.personalisation import router as personalisation_router
from api.appliances import router as appliances_router

settings = get_settings()
configure_logging(level=settings.log_level, log_format=settings.log_format)
_startup_logger = get_logger("startup")
_startup_validation = validate_startup_config(settings)
for _warn in _startup_validation.get("warnings", []):
    _startup_logger.warning(_warn)

app = FastAPI(
    title="BigBachat Energy Intelligence API",
    description="Full-stack AI & Electricity Demand Analytics Backend powered by FastAPI, XGBoost Analytics, and Groq LLM RAG Layer.",
    version="1.0.0",
)

# Middleware stack (outermost executes first: Observability -> RateLimit -> SecurityHeaders -> CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials="*" not in settings.cors_allowed_origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-API-Key", "X-Request-ID", "X-CSRF-Token", "X-Client-Type"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(RequestObservabilityMiddleware)

# Include API Routers
app.include_router(auth_router)
app.include_router(households_router)
app.include_router(chat_router)
app.include_router(forecast_router)
app.include_router(anomaly_router)
app.include_router(meters_router)
app.include_router(metrics_router)
app.include_router(multi_agent_router)
app.include_router(billing_router)
app.include_router(gamification_router)
app.include_router(calculations_router)
app.include_router(forecasting_validation_router)
app.include_router(ai_evaluation_router)
app.include_router(infra_router)
app.include_router(explainability_router)
app.include_router(integrations_router)
app.include_router(notifications_router)
app.include_router(personalisation_router)
app.include_router(appliances_router)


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
