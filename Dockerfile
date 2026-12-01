# ==============================================================================
# BigBachat Energy Intelligence & Smart Meter Platform - Root Backend Dockerfile
# Python 3.12 Runtime with XGBoost, FAISS, & RAG Engine
# ==============================================================================

FROM python:3.12-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=3000 \
    PYTHONPATH=/app/backend

# Install OS dependencies: curl, gcc, g++, libgomp1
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

# Copy backend code, models, and data
COPY backend/ /app/backend/
COPY data/ /app/data/
COPY knowledge_base/ /app/knowledge_base/

# Run as non-root user for container security hardening
RUN useradd --create-home --shell /bin/bash bigbachat && \
    mkdir -p /app/backend/data /app/data/backups && \
    chown -R bigbachat:bigbachat /app
USER bigbachat

WORKDIR /app/backend

EXPOSE 3000

HEALTHCHECK --interval=20s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://localhost:3000/healthz || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "3000"]
