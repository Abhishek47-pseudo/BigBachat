# ⚡ BigBachat Energy Intelligence — Final Project Presentation Deck
## Academic Defense & Capstone Presentation Script (15-Slide Master Deck)

**Project Title:** BigBachat Energy Intelligence & Smart Meter Platform  
**Subtitle:** Full-Stack AI Demand Forecasting, Unsupervised Anomaly Detection & Regulatory RAG Assistant  
**Presentation Time:** 15–20 Minutes (including 5-minute Q&A)  
**Audience:** Academic Evaluation Committee, External Examiners, Department Faculty  

---

## Slide Navigation & Timing Overview

| Slide # | Title | Target Time | Focus Area |
|:---:|---|:---:|---|
| **Slide 1** | Title & Project Overview | 1:00 | Project Identity & Team |
| **Slide 2** | The Energy Trilemma: Motivation & Problem Statement | 1:30 | Grid Challenges & Gaps |
| **Slide 3** | System Objectives & Engineering Scope | 1:00 | Core Deliverables |
| **Slide 4** | End-to-End System Architecture | 1:30 | Full-Stack Microservices Design |
| **Slide 5** | Data Engineering & Smart Meter Telemetry Pipeline | 1:30 | CEEW Mathura Data & 19 Features |
| **Slide 6** | Demand Forecasting: Gradient Boosted Trees (XGBoost) | 1:30 | Quantile Forecaster & Mathematical Formulation |
| **Slide 7** | Forecasting Benchmarking: Overcoming Baselines | 1:15 | MAE, RMSE, MAPE & PICP Coverage |
| **Slide 8** | Anomaly Detection Engine: Isolation Forest | 1:30 | Unsupervised Space Partitioning & Scoring |
| **Slide 9** | Anomaly Validation: 3-Sigma Concordance & F1 Benchmark | 1:15 | 96.6% Overlap & Operational Tiers |
| **Slide 10** | RAG Knowledge Base: Regulatory Semantic Indexing | 1:30 | Indian Grid Codes & FAISS Vector Store |
| **Slide 11** | RAG Retrieval Performance & Groq LLM Grounding | 1:15 | MRR 0.9583, Hit Rate & Hallucination Guardrails |
| **Slide 12** | ML-RAG Fusion: Telemetry-Grounded Root Cause Analysis | 1:15 | Automated Dispatch Advisory & Meter Audits |
| **Slide 13** | Presentation Tier: React Native (Expo) Dashboard | 1:15 | 4-Tab Ergonomic Mobile & Web Interface |
| **Slide 14** | Deployment, Containerization & Test Suite | 1:00 | Docker Compose & 23/23 Passing Tests |
| **Slide 15** | Summary of Contributions, Future Scope & Q&A | 1:15 | Conclusion & Viva Defense Opening |

---

## Slide 1: Title & Project Overview
### 🖼️ Visual Content & Layout
- **Header**: BigBachat Energy Intelligence
- **Sub-header**: Full-Stack AI Platform for Smart Meter Telemetry Monitoring, Probabilistic Demand Forecasting, and Regulatory Grounded Decision Support
- **Key Visual Elements**:
  - Logos: Institutional Emblem / University Logo
  - High-level system preview: Mobile dashboard mockup alongside XGBoost forecast curves and Groq LLM citation cards
  - Metadata: Department of Computer Science & Engineering / Electrical Engineering | Course: PBL-VII / Capstone Project

### 📌 Core Bullet Points
- Integration of **Quantitative Time-Series Machine Learning** with **Qualitative Regulatory Intelligence (RAG)**.
- Built on empirical Indian smart meter data (~3.58M interval records from Mathura, UP).
- Real-world deployment ready: FastAPI microservices, FAISS vector indexing, Docker containerization.

### 🎙️ Speaker Notes (Script)
> *"Respected external examiner, members of the evaluation committee, and faculty mentors, good morning. Today, we are proud to present our capstone project: **BigBachat Energy Intelligence**.  
Modern power grids are experiencing a massive transition toward renewable energy and smart metering. However, control rooms are overwhelmed by massive telemetry streams and static regulatory manuals. BigBachat bridges this gap by unifying gradient boosted demand forecasting, unsupervised anomaly detection, and a Groq-powered Retrieval-Augmented Generation assistant grounded in official Indian electricity codes. Let us walk you through the system."*

---

## Slide 2: The Energy Trilemma: Motivation & Problem Statement
### 🖼️ Visual Content & Layout
- **Header**: The Modern Power Grid Crisis: The Data Deluge & Cognitive Overload
- **3-Pillar Diagram**:
  1. *The Duck Curve & Volatile Peaks*: Solar PV drop-off creates steep evening net-load ramps.
  2. *Hidden Revenue Leakage & Faults*: Phase loss, power factor penalties, and illegal bypassing account for massive AT&C losses.
  3. *Unusable Regulatory Silos*: Control room operators must manually cross-reference SCADA metrics with hundreds of pages of CEA/NLDC/SERC documents.

### 📌 Core Bullet Points
- **Uncertainty Gap**: Deterministic point forecasts fail to provide confidence margins for spinning reserves.
- **Latency Gap**: Traditional supervisory checks flag outliers hours after revenue loss occurs.
- **Cognitive Gap**: Dispatchers lack cited, auditable AI guidance during fast-moving contingency events.

### 🎙️ Speaker Notes (Script)
> *"Under India's Revamped Distribution Sector Scheme (RDSS), over 250 million smart meters are being deployed. While utilities now collect telemetry every 15 minutes, distribution companies face three fundamental bottlenecks:  
First, solar adoption causes the notorious 'duck curve', leading to abrupt net-load ramps where traditional heuristic forecasts fail.  
Second, subtle anomalies—such as phase dropouts or magnetic tampering—cost utilities billions in non-technical losses.  
Third, when an alarm triggers, operators must manually search through dense regulatory documents like Central Electricity Authority codes or SERC tariff schedules to determine compliance. Our goal was to create a single, unified intelligent platform to solve all three."*

---

## Slide 3: System Objectives & Engineering Scope
### 🖼️ Visual Content & Layout
- **Header**: Engineering Scope & Measurable Objectives
- **4 Key Targets Grid**:
  - 📈 **Forecast Target**: Multi-horizon (24h/48h/7d) demand forecasting with 90% confidence bands, beating Naive persistence by >10% MAE reduction.
  - 🛡️ **Anomaly Target**: Unsupervised Isolation Forest achieving >90% concordance with statistical 3-Sigma limits.
  - 📚 **RAG Target**: FAISS dense vector retrieval over Indian grid codes achieving >90% Hit Rate @ 1 and sub-20ms latency.
  - 🚀 **Full-Stack Target**: Production FastAPI REST backend, 23/23 passing automated tests, and Docker containerization.

### 🎙️ Speaker Notes (Script)
> *"To ensure academic rigor, we established concrete, quantifiable benchmarks from day one. Rather than building a generic proof-of-concept, we committed to engineering a production-grade system with measurable improvements: beating standard persistence baselines by over 10% on forecasting, achieving over 90% concordance on anomaly detection, delivering sub-20 millisecond RAG retrieval over statutory grid codes, and wrapping the entire stack in automated test suites and Docker containers."*

---

## Slide 4: End-to-End System Architecture
### 🖼️ Visual Content & Layout
- **Header**: High-Level System Architecture & Microservices Gateway
- **Architecture Diagram**:
  - *Tier 1: Clients*: React Native (Expo) Mobile & Nginx Web SPA.
  - *Tier 2: API Gateway*: FastAPI ASGI server routing to specialized services.
  - *Tier 3: Analytical Engines*: XGBoost Regressor, Isolation Forest, Sentence-Transformers, FAISS IndexFlatIP, Groq LLM API.
  - *Tier 4: Data Layer*: PostgreSQL 15, Serialized Joblib models, FAISS vector indices, and preprocessed CEEW dataset.

### 📌 Core Bullet Points
- Decoupled client-server architecture communicating via typed REST APIs.
- In-process vector retrieval (FAISS) eliminates external cloud database latency and protects grid telemetry privacy.
- Automated reverse proxying in Nginx eliminates Cross-Origin Resource Sharing (CORS) overhead.

### 🎙️ Speaker Notes (Script)
> *"Here is the architectural blueprint of BigBachat. It follows a clean four-tier microservices architecture:  
At the top, our client tier runs on React Native and Expo, deployable to both web and mobile.  
The client communicates via REST with our FastAPI backend. The backend manages two analytical engines: the Time-Series ML engine running XGBoost and Isolation Forest, and the Knowledge Intelligence engine running FAISS and Groq.  
Notice that our vector database runs locally in C++ memory via FAISS. This provides air-gapped security for sensitive grid telemetry and sub-15ms search speeds. The entire setup is persisted in PostgreSQL and orchestrated via Docker."*

---

## Slide 5: Data Engineering & Smart Meter Telemetry Pipeline
### 🖼️ Visual Content & Layout
- **Header**: Data Engineering & 19-Dimensional Feature Store
- **Pipeline Graphic**:
  - Raw CEEW Data (~3.58M records) $\to$ Resample 1h $\to$ Time Interpolation (72 missing hours imputed) $\to$ 5,880 hourly records $\to$ Feature Store (5,712 rows, 19 features).
- **Feature Categories Table**:
  - *Temporal*: hour, day, day_of_week, month, is_weekend, is_peak_hour.
  - *Cyclical*: sin/cos transformations for hour, day of week, and month.
  - *Autoregressive Lags*: $t-1, t-2, t-24, t-48, t-168$.
  - *Rolling Statistics*: 24h & 7d moving averages, rolling std dev, rolling min/max.
  - *Deviations*: deviation %, rolling Z-score.

### 🎙️ Speaker Notes (Script)
> *"Every machine learning model is only as good as its data. We utilized the real-world CEEW Mathura dataset, covering 245 days of smart meter telemetry.  
In `preprocessing.py`, we identified 72 missing hours (a 1.22% downtime rate) and repaired them using piecewise linear time-interpolation to preserve diurnal curvature.  
In `features.py`, we engineered 19 domain-specific features. Notice our cyclical sine and cosine transformations: this ensures that 11:00 PM and midnight are mathematically contiguous on a circle rather than experiencing a numeric jump from 23 to 0. Crucially, all lag features are strictly backward-looking, eliminating any possibility of lookahead bias."*

---

## Slide 6: Demand Forecasting: Gradient Boosted Trees (XGBoost)
### 🖼️ Visual Content & Layout
- **Header**: Probabilistic Demand Forecasting Engine
- **Mathematical Formulations**:
  - Objective: $\mathcal{L} = \sum l(y_i, \hat{y}_i) + \gamma T + \frac{1}{2}\lambda \sum w_j^2$
  - Quantile Pinball Loss ($\alpha = 0.05, 0.95$):
    $$l_\alpha(y, \hat{y}) = \max(\alpha(y - \hat{y}), (1 - \alpha)(\hat{y} - y))$$
- **Model Graph**: Multi-step recursive forecasting curve showing nominal 90% confidence envelope enfolding ground-truth demand.

### 📌 Core Bullet Points
- Gradient Boosted Decision Trees (200 estimators, max depth 6, learning rate 0.05).
- Velocity features (`diff_1_2`, `diff_1_24`) capture acceleration and deceleration in grid load.
- Asymmetric quantile regression models supply lower (5%) and upper (95%) operational boundaries.

### 🎙️ Speaker Notes (Script)
> *"For forecasting, we selected XGBoost Regressor over heavy deep-learning networks. In tabular time series with explicit lag features, gradient boosted trees consistently achieve superior accuracy with sub-millisecond CPU inference.  
Furthermore, deterministic single-point forecasts are insufficient for grid dispatchers who must schedule spinning reserves. We trained dual quantile regression models at $\alpha = 0.05$ and $\alpha = 0.95$ using pinball loss. This outputs a dynamic 90% confidence envelope, allowing dispatchers to anticipate worst-case peak surges and plan reserve capacity accordingly."*

---

## Slide 7: Forecasting Benchmarking: Overcoming Baselines
### 🖼️ Visual Content & Layout
- **Header**: Academic Forecasting Evaluation & Benchmark Results
- **Comparison Table**:
  | Model | MAE (MW) | RMSE (MW) | MAPE (%) | MAE Gain | RMSE Gain |
  |---|:---:|:---:|:---:|:---:|:---:|
  | Seasonal Mean Baseline | 4365.25 | 5010.44 | 114.72% | - | - |
  | Lag-24 Naive Persistence | 448.62 | 653.09 | 12.53% | Ref (0.0%) | Ref (0.0%) |
  | **XGBoost Quantile (Ours)** | **389.54** | **559.70** | **11.00%** | **+13.17%** | **+14.30%** |
- **Quantile Metric Badge**: **PICP = 97.55%** (Exceeds 90% nominal target; MPIW = 2687.26 MW).
- **Plot Thumbnail**: `plots/forecasting_evaluation_plot.png`.

### 🎙️ Speaker Notes (Script)
> *"Here are our empirical forecasting results on the unseen test set of 1,143 hours.  
Compared to the industry standard Lag-24 Naive Persistence baseline, our XGBoost model achieved an **MAE of 389.54 MW**—a **13.17% error reduction**—and an **RMSE of 559.70 MW**, representing a **14.30% reduction**.  
On uncertainty quantification, our 90% confidence envelope achieved an empirical coverage probability of **97.55%**, proving that actual demand falls inside our safety envelope 97.5% of the time. This directly shields utilities from costly Deviation Settlement Mechanism penalties."*

---

## Slide 8: Anomaly Detection Engine: Isolation Forest
### 🖼️ Visual Content & Layout
- **Header**: Unsupervised Anomaly Detection & Scoring
- **Algorithm Concept**:
  - Anomaly score: $s(x, n) = 2^{-\frac{\mathbb{E}(h(x))}{c(n)}}$
  - Tree partitioning diagram: Normal points require deep traversal; anomalies are isolated near the root ($h(x) \ll c(n)$).
- **Operational Tiers**:
  - High ($S \ge 0.70$), Medium ($0.50 \le S < 0.70$), Low ($0.30 \le S < 0.50$), Normal ($S < 0.30$).

### 📌 Core Bullet Points
- Unsupervised Isolation Forest (150 estimators, 3.5% contamination factor).
- High-dimensional evaluation: demand, hour, day-of-week, rolling mean/std, deviation %, and Z-score.
- Continuous normalized score mapping $[0.0, 1.0]$.

### 🎙️ Speaker Notes (Script)
> *"In grid telemetry, labeled anomaly data is virtually non-existent. Therefore, supervised classification is inappropriate. We implemented an unsupervised Isolation Forest.  
Unlike density-based clustering like DBSCAN, which has quadratic complexity, Isolation Forest partitions data randomly in linear time $\mathcal{O}(n \log n)$. Because anomalies are structurally rare and distinct, they are isolated in leaf nodes very close to the tree root.  
We evaluate telemetry across a 7-dimensional feature space, mapping raw isolation scores into a normalized 0 to 1 severity index with distinct High, Medium, and Low operational alert tiers."*

---

## Slide 9: Anomaly Validation: 3-Sigma Concordance & F1 Benchmark
### 🖼️ Visual Content & Layout
- **Header**: Anomaly Detection Validation: Statistics & Synthetic Ground Truth
- **Metrics Dashboard**:
  - 🎯 **3-Sigma Concordance**: **96.6% Overlap** with $|Z| \ge 3.0$ statistical outliers.
  - 📊 **Synthetic Benchmark**: Precision **82.61%**, Recall **76.00%**, F1-Score **0.7917**.
  - 🔍 **Detected Anomalies**: 200 total anomalous hours (146 High, 54 Medium).
- **Plot Thumbnail**: `plots/anomaly_detection_plot.png`.

### 🎙️ Speaker Notes (Script)
> *"How do you validate an unsupervised model? We used a two-part validation strategy:  
First, statistical concordance: we checked how well our model agreed with classical 3-Sigma Gaussian outliers. The Isolation Forest achieved a **96.6% concordance rate**, while successfully identifying 23 subtle multivariate anomalies that univariate Z-scores completely missed.  
Second, in semi-supervised benchmark testing with injected grid stress events, our detector achieved an **F1-score of 0.7917** with **82.61% precision**. This guarantees that operators receive actionable alerts rather than drowning in false alarms."*

---

## Slide 10: RAG Knowledge Base: Regulatory Semantic Indexing
### 🖼️ Visual Content & Layout
- **Header**: Retrieval-Augmented Generation & The Energy Knowledge Base
- **Corpus Architecture Flow**:
  - 6 Authoritative Indian Codes $\to$ Markdown Parsing $\to$ 38 Semantic Chunks with Metadata $\to$ Sentence-Transformers (`all-MiniLM-L6-v2`, 384-dim) $\to$ FAISS `IndexFlatIP`.
- **Indexed Authorities**:
  - Central Electricity Authority (CEA) Power Quality Code Section 5.3
  - National Load Despatch Centre (NLDC) Section 2.4 (Reserves & Peakers)
  - State Electricity Regulatory Commission (SERC) ToD Tariff Schedule FY25
  - POSOCO Renewable Integration & BESS Dispatch Framework
  - BIS IS 16444 Smart Meter Anti-Tamper & Revenue Protection Protocol

### 🎙️ Speaker Notes (Script)
> *"When an anomaly occurs, an operator needs to know: What rule applies? What action is mandated?  
To answer this, we built a domain-specific Knowledge Base indexing six official Indian regulatory frameworks.  
In `backend/services/document_ingestion.py`, we parse these codes into 38 granular chunks while preserving rich metadata: Document Title, Authority, Section, and Page Number.  
Embeddings are generated using `all-MiniLM-L6-v2`, producing 384-dimensional dense vectors stored in a FAISS `IndexFlatIP` index with L2-normalized vectors for exact cosine similarity."*

---

## Slide 11: RAG Retrieval Performance & Groq LLM Grounding
### 🖼️ Visual Content & Layout
- **Header**: Retrieval Performance Benchmarking & Hallucination Defense
- **Retrieval Benchmark Table**:
  | Metric | Keyword Baseline | FAISS Dense Vector Store | Gain |
  |---|:---:|:---:|:---:|
  | **Hit Rate @ 1** | 75.00% | **91.67%** | **+16.67%** |
  | **Hit Rate @ 3** | 75.00% | **100.00%** | **+25.00%** |
  | **Mean Reciprocal Rank (MRR)** | 0.7500 | **0.9583** | **+27.77%** |
  | **Average Latency** | 0.00 ms | **12.77 ms** | Sub-15ms real-time |
- **Guardrail Checklist**:
  - ✅ Strict context grounding
  - ✅ Verifiable statutory citations
  - ✅ Explicit "Insufficient context" fallback

### 🎙️ Speaker Notes (Script)
> *"We rigorously benchmarked our FAISS retrieval engine against keyword search across 12 domain test queries.  
The FAISS dense vector store achieved a **100% Hit Rate @ 3**, a **91.67% Hit Rate @ 1**, and an outstanding **MRR of 0.9583**, outperforming keyword search by **+27.8%**. Search execution takes just **12.77 milliseconds**.  
We integrate this with the Groq LLM API. The model operates under strict guardrails: it is restricted exclusively to retrieved regulatory excerpts, required to cite Document, Section, and Page, and mandated to state 'insufficient information' if a query cannot be verified."*

---

## Slide 12: ML-RAG Fusion: Telemetry-Grounded Root Cause Analysis
### 🖼️ Visual Content & Layout
- **Header**: Fusing Quantitative ML Telemetry with Qualitative LLM Reasoning
- **3 Specialized Fusion Workflows**:
  1. *Anomaly Root Cause Analysis (`/api/ai/explain-anomaly`)*: Injects actual demand, expected baseline, deviation %, and Z-score into prompt $\to$ cites NLDC/SERC contingency protocols.
  2. *Peak Dispatch Advisory (`/api/ai/forecast-insights`)*: Evaluates projected peak MW and hour $\to$ calculates ToD financial surcharges $\to$ recommends BESS discharge rates under POSOCO rules.
  3. *Smart Meter Diagnostic (`/api/ai/meter-diagnostic/{id}`)*: Evaluates voltage sags, power factor penalties, and zero-consumption tamper events under CEA and IS 16444 standards.

### 🎙️ Speaker Notes (Script)
> *"The true innovation of BigBachat is what we call **ML-RAG Fusion**. We do not treat machine learning and language models as separate silos.  
When an operator clicks 'Explain Anomaly', the system automatically injects live telemetry metrics—such as actual demand, deviation percentage, and rolling Z-score—directly into the RAG prompt.  
The Groq LLM synthesizes these numerical facts with statutory rules, producing an instant Root Cause Analysis that advises dispatchers whether to ramp peaker turbines or inspect a transformer for phase bypass."*

---

## Slide 13: Presentation Tier: React Native (Expo) Dashboard
### 🖼️ Visual Content & Layout
- **Header**: Presentation Layer: Cross-Platform Ergonomic Dashboard
- **Screens Showcase (4 Tabs)**:
  - *Overview Tab*: 2x2 KPI grid, 24h interactive SVG sparkline with touch scrubbing, live status indicator.
  - *Forecast Tab*: 24h/48h/7d toggles, multi-series chart with 90% confidence bands and "NOW" pin, hourly data table.
  - *Anomalies Tab*: Severity chips, score progress bars, multi-hour deep dive modal.
  - *AI Assistant Tab*: Grounded chat thread, inline live telemetry cards, clickable citation bottom sheets.
- **Design Tokens**: Dual Dark/Light themes (`#0A0F1D` dark canvas, Deep Teal `#14B8A6` brand accent, WCAG AA compliant).

### 🎙️ Speaker Notes (Script)
> *"For the frontend, we built a cross-platform application using React Native and Expo SDK 57, runnable natively on iOS, Android, and Web browsers.  
The UI follows an information-first design system with full Light and Dark mode support.  
Operators have access to four dedicated screens: an Overview dashboard with interactive SVG scrubbing, a Forecast screen displaying the XGBoost confidence envelope, an Anomalies center with severity filtering, and an AI Assistant screen featuring inline telemetry cards and clickable regulatory citation bottom sheets."*

---

## Slide 14: Deployment, Containerization & Test Suite
### 🖼️ Visual Content & Layout
- **Header**: Production Architecture, Containerization & Automated QA
- **Docker Composition Diagram**:
  - `docker-compose up -d` orchestrating `db` (Postgres 15), `backend` (FastAPI / Python 3.12-slim), `frontend` (Expo Web / Nginx 1.25), and `simulator`.
- **Quality Assurance Summary**:
  - Automated Pytest Suite: **23 passed, 0 failed (100% pass rate)**.
  - Tests covering preprocessing, feature math, REST endpoints, end-to-end telemetry simulation, and Groq offline resilience fallbacks.

### 🎙️ Speaker Notes (Script)
> *"BigBachat is engineered for turnkey production deployment. The entire ecosystem is packaged into a three-tier `docker-compose.yml` environment.  
Our frontend uses a multi-stage Docker build, compiling the Expo web bundle into a 25 MB Nginx Alpine container with gzip compression and reverse proxying.  
Our codebase is reinforced by a rigorous automated test suite: 23 out of 23 tests pass cleanly across unit, integration, simulation, and offline fallback scenarios. If external LLM APIs fail or network disconnects occur, rule-based fallback generators ensure uninterrupted control room operations."*

---

## Slide 15: Summary of Contributions, Future Scope & Q&A
### 🖼️ Visual Content & Layout
- **Header**: Conclusions, Future Scope & Open Defense
- **Summary Checklist**:
  - ✅ Processed ~3.58M CEEW records with 19-feature engineered pipeline.
  - ✅ XGBoost Quantile Forecaster (+13.17% MAE gain, 97.55% PICP coverage).
  - ✅ Isolation Forest Anomaly Detector (96.6% 3-Sigma concordance, 0.7917 F1).
  - ✅ FAISS Dense RAG Engine (100% Hit Rate @ 3, MRR 0.9583, 12.77ms latency).
  - ✅ Containerized Full-Stack Architecture with 23/23 passing automated tests.
- **Future Directions**: Edge AI on smart meter gateways, meteorological weather API integration, and automated demand response (OpenADR).
- **Footer**: Thank You! We invite questions from the examination committee.

### 🎙️ Speaker Notes (Script)
> *"To conclude: BigBachat Energy Intelligence demonstrates how classical machine learning and modern generative AI can be harmoniously fused to solve high-stakes critical infrastructure problems. We have achieved measurable improvements across forecasting accuracy, anomaly detection, regulatory compliance, and software engineering standards.  
We would like to thank our faculty guides and project coordinators for their support throughout this development cycle.  
We are now open and ready for your questions. Thank you!"*
