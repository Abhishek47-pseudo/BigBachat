# BigBachat Energy Intelligence & Smart Meter Platform (PBL VII)

A full-stack, AI-powered electricity demand monitoring and forecasting platform combining time-series analytics, statistical anomaly detection, and a Groq-powered Energy Intelligence assistant grounded in regulatory guidelines and live telemetry.

## System Architecture

- **Backend**: **FastAPI** (Python 3.12, Uvicorn, SQLAlchemy, Groq SDK, Pydantic)
- **AI / LLM Layer**: **Groq API** (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`) with **Retrieval-Augmented Generation (RAG)**
- **Database**: PostgreSQL (Docker) with automatic SQLite local fallback
- **Frontend / Dashboard**: React Native (Expo SDK 57)
- **ML / Analytics**: XGBoost / Statistical Baselines, Z-score Anomaly Detection

## Documentation
- [Design & Architecture](./design.md)
- [Feature Specifications](./features.md)
- [FastAPI Interactive Swagger Docs](http://localhost:3000/docs) (when server is running)

---

## Getting Started

### 1. Environment Configuration

Copy `.env.example` to `.env` or populate your `backend/.env`:
```env
PORT=3000
DATABASE_URL="postgresql://postgres:password@localhost:5432/electricity_demand?schema=public"
GROQ_API_KEY=gsk_your_groq_key_here
```

### 2. Multi-Container Docker Deployment (Recommended)

Run the entire platform (PostgreSQL 15, FastAPI backend, and Expo Web frontend with Nginx reverse proxy) in one command:

```bash
docker compose up --build
```

- **Frontend Dashboard**: [http://localhost](http://localhost) (or [http://localhost:19006](http://localhost:19006))
- **FastAPI Swagger API**: [http://localhost:3000/docs](http://localhost:3000/docs)
- **Backend Health Check**: [http://localhost:3000/healthz](http://localhost:3000/healthz)
- **Frontend Health Check**: [http://localhost/healthz](http://localhost/healthz)

To run with live telemetry streaming simulation:
```bash
docker compose --profile simulation up --build
```

Verify deployment configuration:
```bash
python scripts/verify_docker_setup.py
```

### 3. Local Development (Alternative)

#### FastAPI Backend
Open a terminal in `backend/`:
```bash
cd backend
pip install -r requirements.txt
python main.py
```
Or with Uvicorn:
```bash
uvicorn main:app --reload --port 3000
```

#### Smart Meter Simulator
Simulate live fleet telemetry and ingest into the FastAPI backend:
```bash
cd backend/smart_meter
python run_simulation.py --live --post http://localhost:3000/api/readings --interval 2 --faults
```

#### Mobile & Web Dashboard
Open a terminal in `mobile/`:
```bash
cd mobile
npm install
npm start
```
- Press `w` in terminal to preview in the web browser.
- Or scan QR code using Expo Go on Android / iOS.

---

## Key API Endpoints

### AI & Intelligence Layer (Groq LLM)
| Endpoint | Method | Description |
|---|---|---|
| `/api/chat` | `POST` | Grounded Energy Assistant with RAG knowledge base & live telemetry citations |
| `/api/ai/explain-anomaly` | `POST` | Root Cause Analysis (RCA) breakdown with mitigation actions |
| `/api/ai/forecast-insights` | `POST` | Predictive load shifting & Time-of-Day (ToD) tariff optimization |
| `/api/ai/meter-diagnostic/{id}` | `POST` | Power quality (power factor, voltage sags, phase bypass theft audit) |
| `/api/ai/health` | `GET` | Health check for Groq connectivity & indexed regulatory documents |

### Demand & Telemetry Analytics
| Endpoint | Method | Description |
|---|---|---|
| `/api/demand/history` | `GET` | 24-hour actual vs expected demand series |
| `/api/demand/forecast` | `GET` | 24h / 48h / 7d demand forecasts with 90% confidence bands |
| `/api/anomalies` | `GET` | Active anomalies with Z-scores, deviations, and severity levels |
| `/api/metrics` | `GET` | Real-time grid KPIs, peak demand, and MAE/RMSE/MAPE metrics |
| `/api/meters` | `GET` | Registered smart meters and current operational states |
| `/api/meters/{id}` | `GET` | Detailed meter telemetry and cumulative energy |
| `/api/readings` | `POST` | Ingestion pipeline for smart meter interval readings |
