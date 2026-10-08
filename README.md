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

Ensure your `backend/.env` file has your Groq API key:
```env
PORT=3000
DATABASE_URL="postgresql://postgres:password@localhost:5432/electricity_demand?schema=public"
GROQ_API_KEY=gsk_your_groq_key_here
GROQ_MODEL=openai/gpt-oss-120b
```

### 2. FastAPI Backend Setup

Open a terminal in `backend/`:

```bash
cd backend
pip install -r requirements.txt
python main.py
```
Or with Uvicorn directly:
```bash
uvicorn main:app --reload --port 3000
```
Interactive API documentation will be available at:
👉 **[http://localhost:3000/docs](http://localhost:3000/docs)**

### 3. Smart Meter Simulator (Optional Live Stream)

To simulate live smart meter fleet telemetry and ingest into the FastAPI backend:
```bash
cd backend/smart_meter
python run_simulation.py --live --post http://localhost:3000/api/readings --interval 2 --faults
```

### 4. Mobile Dashboard Setup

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
