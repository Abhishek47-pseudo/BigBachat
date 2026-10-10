# BigBachat Energy Intelligence & Smart Meter Platform (PBL VII)

A full-stack, AI-powered electricity demand monitoring and forecasting platform combining time-series analytics, statistical anomaly detection, and a Groq-powered Energy Intelligence assistant grounded in regulatory guidelines and live telemetry.

## System Architecture

- **Backend**: **FastAPI** (Python 3.12, Uvicorn, SQLAlchemy, Groq SDK, Pydantic)
- **Multi-Agent Network**: Autonomous specialist agents (**Grid Dispatcher**, **Revenue & Tamper Investigator**, **Regulatory Economist**, **Forecasting Analyst**) coordinated by **EnergySupervisorOrchestrator** with consensus scoring
- **AI / LLM Layer**: **Groq API** (`openai/gpt-oss-120b`, `openai/gpt-oss-20b`) with **Retrieval-Augmented Generation (RAG)**
- **Database**: SQLite local zero-configuration database (PostgreSQL enterprise migration in future roadmap)
- **Frontend / Dashboard**: React Native (Expo SDK 57)
- **ML / Analytics**: XGBoost Quantile Regression, Isolation Forest Anomaly Detection

## Documentation
- [Final Academic Project Report & Thesis (8 Chapters)](./docs/PROJECT_REPORT.md)
- [Viva Voce Defense & Question Bank Guide](./docs/VIVA_DEFENSE_PREP.md)
- [Final Academic Presentation Deck (15 Slides & Script)](./docs/PRESENTATION_DECK.md)
- [Design & Architecture Specification](./design.md)
- [Feature Specifications Checklist](./features.md)
- [Master Roadmap & Sprint Progress Checklist](./ROADMAP_CHECKLIST.md)
- [Future Enhancements & Features Roadmap](./FEATURES_TO_ADD.md)
- [FastAPI Interactive Swagger Docs](http://localhost:3000/docs) (when server is running)

---

## Getting Started

### 1. Environment Configuration

Copy `.env.example` to `.env` or populate your `backend/.env`:
```env
PORT=3000
# Zero-config SQLite (default) or PostgreSQL
DATABASE_URL="sqlite:///./electricity_demand.db"
# DATABASE_URL="postgresql://user:password@localhost:5432/electricity_demand"
GROQ_API_KEY=gsk_your_groq_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

### 2. Multi-Container Docker Deployment (Recommended)

Run the entire platform (FastAPI backend with SQLite persistence, and Expo Web frontend with Nginx reverse proxy) in one command:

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

### Multi-Agent Operations Network (Phase 14)
| Endpoint | Method | Description |
|---|---|---|
| `/api/agents/registry` | `GET` | Registered autonomous specialist agents, focus domains, and statutory codes |
| `/api/agents/chat` | `POST` | Multi-Agent collaborative chat with dynamic intent routing & consensus scoring |
| `/api/agents/collaborative-rca` | `POST` | Multi-Agent Root Cause Analysis synthesizing operational, forensic, and economic audits |
| `/api/agents/forecast-consensus` | `POST` | Multi-Agent forecast peak review fusing ML uncertainty with reserve & tariff dispatch |

### Run Multi-Agent System Demonstration
Experience the full multi-agent deliberation, intent routing, and collaborative consensus in your terminal:
```bash
python scripts/demonstrate_multi_agents.py
```
