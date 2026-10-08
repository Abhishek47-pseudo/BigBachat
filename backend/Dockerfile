# ==============================================================================
# BigBachat Energy Intelligence & Smart Meter Platform - FastAPI Backend
# Multi-stage / Optimized Python 3.12 Runtime with XGBoost, FAISS, & RAG Engine
# ==============================================================================

FROM python:3.12-slim AS runtime

# Set environment flags
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=3000 \
    PYTHONPATH=/app/backend

# Install OS dependencies: curl (healthchecks), libgomp1 (XGBoost/FAISS OpenMP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    gcc \
    g++ \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy dependency definition and install
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy backend code, trained models, knowledge base documents, and processed data
COPY backend/ /app/backend/
COPY data/ /app/data/
COPY knowledge_base/ /app/knowledge_base/

# Set working directory to backend application
WORKDIR /app/backend

# Expose FastAPI service port
EXPOSE 3000

# Docker healthcheck querying /healthz endpoint
HEALTHCHECK --interval=20s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:3000/healthz || exit 1

# Start Uvicorn ASGI server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "3000"]
