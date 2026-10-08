# ⚡ BigBachat Energy Intelligence & Smart Meter Platform
## Academic Project Report & Final Technical Thesis

**Department of Computer Science & Engineering / Electrical Engineering**  
**Course:** Project-Based Learning (PBL-VII) / Capstone Project  
**System:** BigBachat Energy Intelligence — Full-Stack AI-Driven Electricity Demand Monitoring, Quantile Forecasting, Unsupervised Anomaly Detection, and Regulatory Grounded RAG Assistant  
**Academic Year:** 2024–2025 / 2025–2026  

---

## Executive Summary

Electric utilities and distribution companies (Discoms) worldwide are transitioning from passive grid distribution to dynamic, decentralized smart grids under initiatives such as India's Revamped Distribution Sector Scheme (RDSS). However, this rapid digital transformation presents three fundamental operational challenges:
1. **Volatile Peak Demand**: High penetration of solar photovoltaic generation and weather extremes (e.g., urban heat waves) induce steep net-load ramps (the "duck curve"), threatening grid frequency stability without reliable short-term forecasting.
2. **Telemetry Anomalies and Revenue Leakage**: Smart meter communication drops, unmetered phases, voltage sags, power factor penalties, and energy theft represent multi-billion-rupee aggregate technical and commercial (AT&C) losses that manual supervisory control cannot detect in real time.
3. **Disjointed Operational Knowledge**: Control room dispatchers must cross-reference complex regulatory mandates—such as Central Electricity Authority (CEA) power quality regulations, National Load Despatch Centre (NLDC) operating reserve frameworks, and State Electricity Regulatory Commission (SERC) Time-of-Day (ToD) tariffs—with live SCADA/AMI telemetry under severe cognitive load.

To resolve these interconnected challenges, this project presents **BigBachat Energy Intelligence**, an end-to-end cyber-physical software platform. Built upon empirical smart meter telemetry from Mathura, India (~3.58 million raw interval readings curated by CEEW), the system integrates:
- **Quantile Gradient Boosted Forecasting (XGBoost)**: Predicts multi-horizon demand (24h, 48h, 7d) with 90% prediction intervals ($\alpha = 0.05, 0.95$), achieving an **MAE of 389.54 MW**, **RMSE of 559.70 MW**, and **MAPE of 11.00%**, outperforming traditional persistence baselines by **+13.17% MAE** and **+14.30% RMSE** reduction with a **97.55% Prediction Interval Coverage Probability (PICP)**.
- **Unsupervised Multi-Tier Anomaly Detection (Isolation Forest)**: Isolates consumption and telemetry outliers across a multi-dimensional feature space, achieving an **F1-Score of 0.7917** (Precision: 82.61%, Recall: 76.00%) and **96.6% concordance** with 3-Sigma statistical thresholds.
- **Regulatory Retrieval-Augmented Generation (RAG)**: Integrates FAISS dense vector search (`all-MiniLM-L6-v2`) over authoritative Indian grid codes, achieving **91.67% Hit Rate @ 1**, **100.0% Hit Rate @ 3**, and an **MRR of 0.9583** at an average latency of **12.77 ms**.
- **Enterprise Microservices Architecture**: A production FastAPI backend serving REST endpoints, containerized with multi-stage Docker orchestration, Nginx reverse proxying, and an interactive React Native (Expo) dashboard.

---

## Table of Contents

- [Chapter 1: Introduction & Problem Formulation](#chapter-1-introduction--problem-formulation)
  - [1.1 Background & Motivation](#11-background--motivation)
  - [1.2 Problem Statement](#12-problem-statement)
  - [1.3 Project Objectives](#13-project-objectives)
  - [1.4 Key Contributions](#14-key-contributions)
- [Chapter 2: Literature Review & Theoretical Foundations](#chapter-2-literature-review--theoretical-foundations)
  - [2.1 Short-Term Load Forecasting (STLF)](#21-short-term-load-forecasting-stlf)
  - [2.2 Time-Series Anomaly Detection](#22-time-series-anomaly-detection)
  - [2.3 Large Language Models & Retrieval-Augmented Generation](#23-large-language-models--retrieval-augmented-generation)
  - [2.4 Summary of Gaps in Existing Systems](#24-summary-of-gaps-in-existing-systems)
- [Chapter 3: Proposed Methodology & System Architecture](#chapter-3-proposed-methodology--system-architecture)
  - [3.1 High-Level Architecture](#31-high-level-architecture)
  - [3.2 Component Breakdown](#32-component-breakdown)
  - [3.3 End-to-End Data and Intelligence Flow](#33-end-to-end-data-and-intelligence-flow)
- [Chapter 4: Data Engineering & Feature Pipeline](#chapter-4-data-engineering--feature-pipeline)
  - [4.1 Dataset Description & CEEW Mathura Ingestion](#41-dataset-description--ceew-mathura-ingestion)
  - [4.2 Data Preprocessing & Missing Value Imputation](#42-data-preprocessing--missing-value-imputation)
  - [4.3 Feature Engineering Framework](#43-feature-engineering-framework)
- [Chapter 5: Predictive Modeling & Anomaly Detection](#chapter-5-predictive-modeling--anomaly-detection)
  - [5.1 Demand Forecasting Engine (XGBoost Regressor)](#51-demand-forecasting-engine-xgboost-regressor)
  - [5.2 Uncertainty Quantification via Quantile Regression](#52-uncertainty-quantification-via-quantile-regression)
  - [5.3 Unsupervised Anomaly Detection Engine (Isolation Forest)](#53-unsupervised-anomaly-detection-engine-isolation-forest)
  - [5.4 Multi-Tier Severity Categorization & 3-Sigma Scoring](#54-multi-tier-severity-categorization--3-sigma-scoring)
- [Chapter 6: RAG Knowledge Base & LLM Intelligence](#chapter-6-rag-knowledge-base--llm-intelligence)
  - [6.1 Regulatory Corpus Curation](#61-regulatory-corpus-curation)
  - [6.2 Ingestion Pipeline & Semantic Chunking](#62-ingestion-pipeline--semantic-chunking)
  - [6.3 Embedding Generation & FAISS Vector Indexing](#63-embedding-generation--faiss-vector-indexing)
  - [6.4 Hybrid Retrieval & Hallucination Guardrails](#64-hybrid-retrieval--hallucination-guardrails)
  - [6.5 Unified ML-RAG Fusion (Root Cause Analysis & Dispatch Insights)](#65-unified-ml-rag-fusion-root-cause-analysis--dispatch-insights)
- [Chapter 7: Experimental Results & Benchmarking](#chapter-7-experimental-results--benchmarking)
  - [7.1 Forecasting Performance & Baseline Comparisons](#71-forecasting-performance--baseline-comparisons)
  - [7.2 Anomaly Detection Validation & Concordance Analysis](#72-anomaly-detection-validation--concordance-analysis)
  - [7.3 RAG Retrieval Evaluation & Latency Metrics](#73-rag-retrieval-evaluation--latency-metrics)
  - [7.4 System Integration, Resilience & Test Automation](#74-system-integration-resilience--test-automation)
  - [7.5 Containerization & Multi-Container Performance](#75-containerization--multi-container-performance)
- [Chapter 8: Conclusion & Future Scope](#chapter-8-conclusion--future-scope)
  - [8.1 Summary of Deliverables](#81-summary-of-deliverables)
  - [8.2 Academic & Industry Impact](#82-academic--industry-impact)
  - [8.3 Future Directions](#83-future-directions)
- [References](#references)

---

## Chapter 1: Introduction & Problem Formulation

### 1.1 Background & Motivation
Electricity grids represent the world's most intricate real-time supply-demand machines. Because electrical energy cannot be cost-effectively stored in massive bulk at all nodes without substantial battery energy storage capital expenditure, power generation must continuously match instantaneous customer demand within narrow frequency bounds (49.90 Hz – 50.05 Hz under Indian Electricity Grid Code). 

In developing power markets such as India, the deployment of over 250 million smart meters under the **Revamped Distribution Sector Scheme (RDSS)** and the implementation of **Time-of-Day (ToD)** dynamic tariff structures have initiated an unprecedented data deluge. Distribution companies now receive millions of Advanced Metering Infrastructure (AMI) readings at 15-minute or 1-hour intervals. While this telemetry presents high-fidelity visibility into consumer behavior, transmission bottlenecks, and feeder load, existing distribution control centers are hindered by legacy SCADA systems that lack native machine learning capabilities, real-time statistical anomaly reasoning, and semantic knowledge retrieval.

### 1.2 Problem Statement
Existing utility operations suffer from three core operational deficits:
1. **Inaccurate Forecasting and Lack of Uncertainty Bounds**: Conventional grid dispatchers rely on naive persistence heuristics (e.g., using yesterday's demand curve) or inflexible linear regressions that fail to model non-linear intraday weather spikes, weekend shift dynamics, and seasonal changes. Crucially, single-point deterministic forecasts provide no measure of statistical uncertainty, leading to either expensive over-procurement of spinning reserves or high-risk blackout contingencies.
2. **High Latency in Detecting Anomalies and Grid Tampering**: Smart meter telemetry streams frequently experience communication packet drops, meter firmware failures, voltage sags, phase unbalancing, and illicit bypass tampering. Manual rule checking flags hundreds of false alarms while missing subtle multivariate outliers (such as abnormal zero-consumption during peak tariff periods).
3. **Cognitive Overhead and Semantic Disconnection**: When an operational anomaly or unexpected load spike occurs, operators must interpret SCADA telemetry alongside hundreds of pages of static regulatory documents—such as Central Electricity Authority (CEA) Power Quality Regulations, State Electricity Regulatory Commission (SERC) tariff mandates, and National Load Despatch Centre (NLDC) emergency reserve protocols. Without an automated, cited, and hallucination-free retrieval system, root-cause diagnostics are slow, error-prone, and non-auditable.

### 1.3 Project Objectives
The objective of this capstone research is to develop, evaluate, and deploy a production-grade energy intelligence platform named **BigBachat Energy Intelligence**, fulfilling the following specific goals:
1. **Data Ingestion and Automated Preprocessing Pipeline**: Ingest and process large-scale real-world smart meter data (CEEW Mathura dataset with ~3.58 million records) into a uniformly indexed, gap-imputed time series of 5,880 hourly observations.
2. **Feature Engineering Engine**: Construct an extensible 19+ feature feature store incorporating temporal calendar variables, trigonometric cyclical representations, autoregressive lag steps ($t-1, t-2, t-24, t-48, t-168$), and multi-scale rolling statistics.
3. **Probabilistic Short-Term Load Forecaster**: Train a gradient boosted machine learning model (XGBoost) optimizing Mean Squared Error alongside Quantile Regression estimators ($\alpha = 0.05, 0.95$) to output 24-hour, 48-hour, and 7-day demand projections with 90% confidence bands.
4. **Unsupervised Anomaly Detector**: Train an Isolation Forest algorithm over multivariate operational features with dynamic 3-Sigma thresholding, outputting normalized $[0, 1]$ severity scores and multi-tier classifications.
5. **Regulatory Retrieval-Augmented Generation (RAG) System**: Index six authoritative Indian energy codes into a FAISS dense vector store using `sentence-transformers`, coupled with the Groq Large Language Model API (`openai/gpt-oss-120b`) for cited, hallucination-resistant Root Cause Analysis (RCA).
6. **Production Microservices & Multiplatform UI**: Expose RESTful APIs via FastAPI, package the system into a three-tier Docker Compose environment, and provide a React Native (Expo) dashboard supporting light/dark modes, interactive SVG charts, and touch ergonomics.
7. **Rigorous Academic Benchmarking**: Empirically evaluate all sub-systems against statistical baselines, verifying forecasting error reductions, anomaly detection concordance, and RAG retrieval accuracy.

### 1.4 Key Contributions
- **Full Integration of Quantitative ML with Qualitative LLM Reasoning**: Rather than treating machine learning and large language models as isolated silos, BigBachat synthesizes live model outputs (residuals, Z-scores, forecast peaks) directly into RAG prompt contexts.
- **Empirical Demonstration on Real-World Indian Data**: Validated on genuine smart meter telemetry collected in Mathura, Uttar Pradesh, accounting for Indian grid characteristics (e.g., late evening 23:00 peak, high summer load factor).
- **Comprehensive Academic Benchmark**: Quantitative documentation of MAE (+13.17% gain), RMSE (+14.30% gain), Quantile Coverage (97.55%), Isolation Forest F1-score (0.7917), and RAG MRR (0.9583).
- **Production-Ready Open Container Architecture**: Fully reproducible multi-stage Docker environment with automated verification and automated pytest test suite (23/23 tests passing).

---

## Chapter 2: Literature Review & Existing Work

### 2.1 Short-Term Load Forecasting (STLF)
Short-term load forecasting (STLF) models electricity demand across horizons ranging from one hour to one week ahead. STLF is critical for unit commitment, economic dispatch, and hydro-thermal scheduling.

1. **Statistical & Time Series Approaches**:
   - *Autoregressive Integrated Moving Average (ARIMA) & SARIMA*: Historically favored for linear stationary series. However, power demand exhibits strong dual seasonality (daily 24-hour and weekly 168-hour cycles) and complex non-linear meteorological dependencies that simple linear difference equations cannot model efficiently without high parameterization.
   - *Exponential Smoothing (Holt-Winters)*: Effective for single seasonal periods, but struggles when extreme temperature events or abrupt holiday shifts disrupt periodicity.

2. **Deep Learning Approaches**:
   - *Recurrent Neural Networks (LSTM, GRU)*: Long Short-Term Memory networks capture long-range temporal dependencies. However, for tabular hourly time series with explicit lag feature transformations, recurrent neural networks require significant computational resources for training and hyperparameter tuning, are vulnerable to overfitting on seasonal shifts, and operate as black-box models with high inference latency.
   - *Temporal Fusion Transformers (TFT)*: State-of-the-art for multi-horizon forecasting with self-attention, but require massive training corpora to converge and incur prohibitive runtime overhead in resource-constrained edge microservices.

3. **Gradient Boosted Decision Trees (XGBoost, LightGBM)**:
   - Chen & Guestrin (2016) introduced XGBoost, demonstrating superior performance on tabular structured data. In energy forecasting, tree-based gradient boosting excels when supplied with engineered temporal, lag, and rolling features. XGBoost handles missingness inherently, exhibits sub-millisecond inference latency, resists outliers through tree partitioning, and natively supports custom loss functions—including quantile loss (pinball loss) for probabilistic interval forecasting.

### 2.2 Time-Series Anomaly Detection
Detecting anomalous power consumption patterns is crucial for discovering equipment degradation, transmission overloads, and non-technical losses (electricity theft).

1. **Statistical Thresholding (Z-Score & 3-Sigma Rule)**:
   - Assumes a standard Gaussian distribution:
     $$Z = \frac{x_t - \mu}{\sigma}$$
   - Points with $|Z| \ge 3.0$ are classified as outliers. While computationally fast, univariate Z-score fails to capture multivariate contextual anomalies. For example, a 6,500 MW load is completely normal on a hot Tuesday afternoon ($Z \approx 0.2$), but represents an extreme anomaly if observed at 03:00 AM on a Sunday.

2. **Clustering & Distance-Based Methods (DBSCAN, k-Means)**:
   - Density-Based Spatial Clustering of Applications with Noise (DBSCAN) identifies low-density outliers. However, DBSCAN has quadratic computational complexity $\mathcal{O}(N^2)$ in worst cases and is highly sensitive to the spatial radius $\epsilon$ and `min_samples` hyperparameters in varying load conditions.

3. **Tree-Based Ensembles (Isolation Forest)**:
   - Proposed by Liu, Ting, and Zhou (2008), the Isolation Forest isolates observations by randomly selecting a feature and randomly splitting between the minimum and maximum values. Because anomalies are few and structurally distinct, they are isolated closer to the root of the trees (exhibiting shorter average path length $h(x)$). Isolation Forest operates in linear time $\mathcal{O}(n \log n)$, requires no parametric distribution assumptions, and natively scales to high-dimensional feature spaces.

### 2.3 Large Language Models & Retrieval-Augmented Generation
While Large Language Models (LLMs) such as OpenAI GPT-4, Llama 3, and Groq-accelerated models exhibit strong linguistic reasoning, direct deployment in critical infrastructure systems faces severe risks:
1. **Hallucination Risk**: Standard generative models fabricate regulatory clauses, misquote statutory voltage limits, and invent non-existent tariff rates.
2. **Temporal Staleness**: Pre-trained weights cannot account for dynamic grid telemetry or newly gazetted tariff revisions.

To resolve these deficits, **Retrieval-Augmented Generation (RAG)** (Lewis et al., 2020) decouples factual knowledge retrieval from generative reasoning:
- Authoritative regulatory filings are parsed, chunked, and embedded into a high-dimensional vector space using pre-trained sentence encoders (e.g., `all-MiniLM-L6-v2`).
- A fast nearest-neighbor vector database (e.g., Facebook AI Similarity Search — FAISS) indexes normalized embeddings using Maximum Inner Product Search (MIPS).
- When a user or system query occurs, the top-$k$ most semantically relevant chunks are retrieved and injected into the LLM system prompt alongside live operational telemetry.
- The model is constrained by strict prompt guardrails: answers must cite Document Title, Section, and Page, and must explicitly acknowledge insufficient information when context is missing.

### 2.4 Summary of Gaps in Existing Systems
| Feature | Legacy SCADA Systems | Standalone ML Dashboards | Generic Chatbots | **BigBachat Energy Intelligence** |
|---|---|---|---|---|
| **Data Ingestion** | Batch / Proprietary | REST / CSV | None | Uniform hourly pipeline + smart meter stream |
| **Forecasting Engine** | Linear / Heuristic | XGBoost / LSTM (Point only) | None | **XGBoost Quantile (90% Confidence Bands)** |
| **Anomaly Detection** | Simple threshold ($Z > 3$) | Unsupervised ML | None | **Isolation Forest + 3-Sigma Concordance** |
| **Domain Knowledge** | Static PDF manuals | None | Uncontrolled (Hallucinations) | **FAISS Vector Store + Groq Grounded RAG** |
| **Telemetry Fusion** | Operator mental map | Visual plots only | None | **Telemetry Context Injection into LLM** |
| **Deployment** | Heavy on-prem hardware | Ad-hoc notebooks | Cloud API only | **Containerized Microservices (Docker Compose)** |

---

## Chapter 3: Proposed Methodology & System Architecture

### 3.1 High-Level Architecture
BigBachat Energy Intelligence implements a modular four-tier architecture designed for separation of concerns, scalability, and testability.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                       PRESENTATION & CONSUMER TIER                          │
│                                                                             │
│   React Native (Expo SDK 57) / Nginx Web Dashboard                          │
│   ├── Overview Tab (2x2 KPI Grid, 24h Interactive SVG Sparkline, Alerts)    │
│   ├── Forecast Tab (24h/48h/7d Quantile Bands, Multi-Series Toggle, Table)  │
│   ├── Anomalies Tab (Severity Filters, Score Badges, RCA Deep-Dive Modal)   │
│   └── Assistant Tab (Grounded Chat, Citation Bottom Sheets, Telemetry Context)│
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │ HTTP / REST / JSON
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        API & MICROSERVICES GATEWAY                          │
│                                                                             │
│   FastAPI / Uvicorn ASGI Server (backend/main.py)                           │
│   ├── /api/demand/forecast    ──► Multi-Step XGBoost Forecaster             │
│   ├── /api/demand/metrics     ──► Academic Benchmarking Metrics             │
│   ├── /api/anomalies          ──► Isolation Forest Inference Engine         │
│   ├── /api/chat               ──► Grounded Groq RAG Engine                  │
│   ├── /api/ai/explain-anomaly ──► Live Telemetry RCA Synthesizer            │
│   ├── /api/meters             ──► Smart Meter AMI Telemetry API             │
│   └── /api/metrics            ──► Real-time Grid KPIs                       │
└──────────────────────┬───────────────────────────────┬──────────────────────┘
                       │                               │
        Model Inference│                               │Vector Search
                       ▼                               ▼
┌───────────────────────────────┐     ┌───────────────────────────────────────┐
│     ANALYTICS & ML ENGINE     │     │      KNOWLEDGE BASE & RAG ENGINE      │
│                               │     │                                       │
│ • XGBoost Quantile Regressor  │     │ • Indian Grid Codes (CEA, NLDC, SERC) │
│   (demand_forecaster.joblib)  │     │ • Sentence-Transformers               │
│ • Isolation Forest Anomaly    │     │   (all-MiniLM-L6-v2, 384 dimensions)  │
│   (isolation_forest.joblib)   │     │ • FAISS IndexFlatIP Normalized Store  │
│ • Lag & Rolling Feature Store │     │ • Groq LLM API (openai/gpt-oss-120b)  │
└──────────────┬────────────────┘     └───────────────────┬───────────────────┘
               │                                          │
               ▼                                          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PERSISTENCE & DATA TIER                           │
│                                                                             │
│ • PostgreSQL 15 Alpine Database (Production) / SQLite Fallback (Local)      │
│ • CEEW Smart Meter Hourly Dataset (data/cleaned_hourly_demand.csv)          │
│ • 19-Feature Model Store (data/processed_data.csv - 5,712 observations)     │
│ • Serialized FAISS Vector Store (backend/models/rag_faiss.index)            │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 3.2 Component Breakdown
1. **Data Ingestion & Feature Engineering Layer**:
   - Resamples millions of raw meter intervals to hourly intervals.
   - Cleans and time-interpolates missing data gaps.
   - Generates 19 features covering temporal, cyclical, autoregressive, and rolling statistical dynamics.
2. **Machine Learning Analytics Engine**:
   - `ForecastingService`: Executes multi-step recursive forecasting with nominal 90% confidence bands.
   - `AnomalyDetectionService`: Calculates contamination scores, maps continuous normalized $[0, 1]$ severity, and computes 3-Sigma statistical metrics.
3. **Semantic Knowledge & RAG Engine**:
   - `DocumentIngestionPipeline`: Extracts and semantically chunks regulatory texts.
   - `VectorStoreService`: Manages FAISS vector indexing with exact inner-product cosine similarity.
   - `GroqAssistantService`: Orchestrates prompt templating, telemetry context binding, and verifiable source citations.
4. **Backend API Gateway**:
   - Built on FastAPI with asynchronous event loops, Pydantic schemas, and SQLAlchemy database session lifecycles.
5. **Mobile & Web Presentation Layer**:
   - Cross-platform React Native client compiled via Expo SDK 57, styled with dark and light themes, SVG chart visualizations, and modular modals.

### 3.3 End-to-End Data and Intelligence Flow
1. **Ingestion & Prediction**: Raw telemetry arrives via `/api/readings` $\to$ persisted in database $\to$ feature transformer computes lag features $\to$ XGBoost outputs point forecast + confidence bounds.
2. **Anomaly Scoring**: Incoming data point evaluated by Isolation Forest $\to$ anomaly score computed $\to$ if $S \ge 0.50$, flagged as Medium/High anomaly.
3. **Automated Root Cause Analysis (RCA)**: When user clicks "Explain in Assistant" $\to$ API invokes `/api/ai/explain-anomaly` with actual demand, expected baseline, deviation percentage, and Z-score $\to$ RAG retrieves relevant regulatory protocols (e.g., SERC heatwave mandates or NLDC spinning reserve codes) $\to$ Groq LLM synthesizes structured operational guidance citing exact document sections.

---

## Chapter 4: Data Engineering & Feature Pipeline

### 4.1 Dataset Description & CEEW Mathura Ingestion
The empirical foundation of this research is derived from the real-world smart meter dataset collected in Mathura, Uttar Pradesh, India, by the **Council on Energy, Environment and Water (CEEW)**:
- **Raw Observations**: Approximately 3.58 million individual smart meter readings.
- **Coverage Period**: 245 calendar days across distinct seasonal transitions (Summer, Monsoon, Post-Monsoon).
- **Measurement Metric**: Resampled system-level active electricity demand expressed in Megawatts (MW) and individual household consumption in Kilowatt-hours (kWh).

### 4.2 Data Preprocessing & Missing Value Imputation
Real-world smart meter telemetry contains communication drops, meter clock drifts, and regional power outages. In `preprocessing.py`, the data undergoes systematic sanitation:
1. **Datetime Parsing & Localization**: Parse UTC/IST timestamps into uniform hourly datetime index:
   $$T = \{t_0, t_1, \dots, t_N\} \quad \text{where } t_{i+1} - t_i = 1\text{ hour}$$
2. **Duplicate Detection**: Verifies zero duplicate timestamps exist after aggregation.
3. **Missing Value Identification**: Across 245 days (5,880 hours), exactly 72 missing hours were identified (representing a 1.22% downtime rate).
4. **Time-Based Interpolation**: Missing values are imputed using piecewise linear time-interpolation preserving diurnal curvature:
   $$\hat{y}_t = y_{t_{\text{prev}}} + \frac{t - t_{\text{prev}}}{t_{\text{next}} - t_{\text{prev}}} (y_{t_{\text{next}}} - y_{t_{\text{prev}}})$$
5. **Output**: Exported to `data/cleaned_hourly_demand.csv` containing 5,880 clean, continuous hourly records.

### 4.3 Feature Engineering Framework
In `features.py`, each hourly observation $t$ is mapped into a 19-dimensional feature vector $X_t$:

#### A. Temporal & Calendar Features
- `hour` $\in [0, 23]$: Captures intraday diurnal cycles.
- `day` $\in [1, 31]$: Day of month.
- `day_of_week` $\in [0, 6]$: Day of week ($0 = \text{Monday}, 6 = \text{Sunday}$).
- `month` $\in [1, 12]$: Seasonal progression.
- `is_weekend` $\in \{0, 1\}$: Binary flag capturing commercial load reduction on Saturdays/Sundays.

#### B. Cyclical Trigonometric Encodings
Directly feeding integer hour or month values introduces an artificial jump between hour 23 and hour 0. We map cyclical features onto a continuous unit circle:
$$\sin\_hour = \sin\left(\frac{2\pi \cdot \text{hour}}{24}\right), \quad \cos\_hour = \cos\left(\frac{2\pi \cdot \text{hour}}{24}\right)$$
$$\sin\_month = \sin\left(\frac{2\pi \cdot \text{month}}{12}\right), \quad \cos\_month = \cos\left(\frac{2\pi \cdot \text{month}}{12}\right)$$
$$\sin\_dow = \sin\left(\frac{2\pi \cdot \text{day\_of\_week}}{7}\right), \quad \cos\_dow = \cos\left(\frac{2\pi \cdot \text{day\_of\_week}}{7}\right)$$

#### C. Grid Contextual Features
- `is_peak_hour` $\in \{0, 1\}$: Standard Indian Time-of-Day (ToD) statutory evening peak window (18:00 to 22:00 IST).

#### D. Autoregressive Lag Features
Electricity demand exhibits strong temporal autocorrelation with previous hours, previous days, and previous weeks:
- $y_{t-1}$: Immediate previous hour (momentum).
- $y_{t-2}$: Two hours prior.
- $y_{t-24}$: Same hour yesterday (daily diurnal baseline).
- $y_{t-48}$: Same hour two days prior.
- $y_{t-168}$: Same hour last week (weekly seasonal baseline).

#### E. Multi-Scale Rolling Statistics
- `rolling_mean_24h` ($\mu_{24, t}$): 24-hour moving average demand.
- `rolling_std_24h` ($\sigma_{24, t}$): 24-hour moving volatility/standard deviation.
- `rolling_mean_7d` ($\mu_{168, t}$): 168-hour (7-day) moving average demand.
- `rolling_min_24h`, `rolling_max_24h`: 24-hour demand extrema.

#### F. Relative Deviation & Z-Score Features
- `deviation_from_rolling_mean`: $y_t - \mu_{24, t}$
- `deviation_pct`: $\frac{y_t - \mu_{24, t}}{\mu_{24, t}} \times 100\%$
- `z_score`: $\frac{y_t - \mu_{24, t}}{\sigma_{24, t}}$

To prevent lookahead bias and handle lag initialization, initial NaN rows ($168 \text{ hours} = 7 \text{ days}$) are trimmed, yielding **5,712 fully processed, model-ready rows** exported to `data/processed_data.csv`.

---

## Chapter 5: Predictive Modeling & Anomaly Detection

### 5.1 Demand Forecasting Engine (XGBoost Regressor)
Gradient Boosted Decision Trees iteratively fit ensembles of shallow regression trees to minimize a convex loss function. Given dataset $\mathcal{D} = \{(X_i, y_i)\}$, at step $m$:
$$\hat{y}_i^{(m)} = \hat{y}_i^{(m-1)} + f_m(X_i)$$
where $f_m \in \mathcal{F}$ minimizes the objective:
$$\mathcal{L}^{(m)} = \sum_{i=1}^{N} l\left(y_i, \hat{y}_i^{(m-1)} + f_m(X_i)\right) + \Omega(f_m)$$
with regularization $\Omega(f) = \gamma T + \frac{1}{2}\lambda \sum_{j=1}^T w_j^2$.

#### Model Hyperparameters
In `train_demand_forecaster.py`, the base point forecaster is configured with:
- `n_estimators`: 200
- `max_depth`: 6
- `learning_rate` ($\eta$): 0.05
- `subsample`: 0.85
- `colsample_bytree`: 0.85
- `objective`: `'reg:squarederror'`

#### Velocity Differences
To capture acceleration and deceleration in demand, velocity difference features are computed:
$$\text{diff\_1\_2} = y_{t-1} - y_{t-2}$$
$$\text{diff\_1\_24} = y_{t-1} - y_{t-24}$$

### 5.2 Uncertainty Quantification via Quantile Regression
Point forecasts are insufficient for high-reliability grid operations. An operator needs upper and lower bounds to determine spinning reserve margins. We train two separate quantile regression estimators using the **Pinball (Quantile) Loss Function**:
$$l_\alpha(y, \hat{y}) = \begin{cases} 
\alpha (y - \hat{y}) & \text{if } y \ge \hat{y} \\ 
(1 - \alpha)(\hat{y} - y) & \text{if } y < \hat{y} 
\end{cases}$$
1. **Lower Bound Model** ($\alpha = 0.05$): 5th percentile prediction $\hat{y}_{\text{lower}}$.
2. **Upper Bound Model** ($\alpha = 0.95$): 95th percentile prediction $\hat{y}_{\text{upper}}$.
Together, they define a **90% empirical prediction interval** $[\hat{y}_{\text{lower}}, \hat{y}_{\text{upper}}]$.

### 5.3 Unsupervised Anomaly Detection Engine (Isolation Forest)
The Isolation Forest isolates anomalous observations based on recursive space partitioning. Given $N$ observations, an isolation tree randomly splits a selected feature until each observation is isolated in a leaf node.

The anomaly score $s(x, n)$ for an observation $x$ across an ensemble of $t$ trees is defined as:
$$s(x, n) = 2^{-\frac{\mathbb{E}(h(x))}{c(n)}}$$
where $\mathbb{E}(h(x))$ is the average path length across all trees, and $c(n)$ is the average path length of an unsuccessful search in a Binary Search Tree (BST):
$$c(n) = 2 \ln(n - 1) + 0.5772156649 \text{ (Euler's constant)} - \frac{2(n - 1)}{n}$$

#### Interpretation:
- If $\mathbb{E}(h(x)) \to 0$, $s \to 1$: Observation is isolated very quickly near the root $\implies$ **Definite Anomaly**.
- If $\mathbb{E}(h(x)) \to n - 1$, $s \to 0$: Observation requires deep traversal $\implies$ **Normal Instance**.
- If $\mathbb{E}(h(x)) \to c(n)$, $s \to 0.5$: Indistinguishable from uniform distribution.

#### Training Specification
In `train_anomaly_detector.py`:
- `n_estimators`: 150
- `contamination`: 0.035 (3.5% expected outlier prevalence)
- `random_state`: 42
- Feature vector: `['demand_mw', 'hour', 'day_of_week', 'rolling_mean_24h', 'rolling_std_24h', 'deviation_pct', 'z_score']`

### 5.4 Multi-Tier Severity Categorization & 3-Sigma Scoring
To provide actionable operational intelligence, continuous scores from the Isolation Forest decision function are normalized into a continuous severity scale $S \in [0.0, 1.0]$:
$$S = \frac{\text{score} - \text{score}_{\min}}{\text{score}_{\max} - \text{score}_{\min}}$$

Operational categories are defined as:
- **High Severity** ($S \ge 0.70$): Critical deviation requiring immediate dispatch intervention or feeder audit.
- **Medium Severity** ($0.50 \le S < 0.70$): Moderate excursion requiring operational monitoring.
- **Low Severity** ($0.30 \le S < 0.50$): Minor deviation within spinning reserve tolerance.
- **Normal** ($S < 0.30$): Standard operating condition.

---

## Chapter 6: RAG Knowledge Base & LLM Intelligence

### 6.1 Regulatory Corpus Curation
Six comprehensive regulatory documents from Indian governing authorities were curated into the `knowledge_base/` directory:
1. **SERC Urban Heat & Load Shedding Protocol** (`serc_urban_heat_load_shedding.md`): Pre-cooling mandates, HVAC set-point protocols (24°C), and industrial rostered load curtailment during heatwave alerts.
2. **NLDC Grid Operations Guidelines Section 2.4** (`nldc_grid_operations_guidelines.md`): Three-tier operating reserve architecture (Primary, Secondary, Tertiary), spinning reserves, and Western Substation peaker dispatch rules.
3. **Tariff Schedule FY25** (`tariff_schedule_fy25.md`): Statutory Time-of-Day (ToD) peak surcharge (+20% between 18:00–22:00 IST), solar rebates (-15%), and power factor penalties.
4. **CEA Smart Meter Telemetry & Power Quality Code Section 5.3** (`cea_smart_meter_power_quality.md`): Statutory nominal single-phase voltage band ($230\text{V} \pm 6\%$, 216.2V–243.8V), maximum Total Harmonic Distortion (THD $< 5.0\%$), and 15-minute AMI synchronization mandates under RDSS.
5. **POSOCO Renewable Integration & BESS Dispatch Framework Section 3.1** (`posoco_renewable_bess_dispatch.md`): Solar PV evening ramp compensation, 4-hour Battery Energy Storage System (BESS) dispatch rates ($0.25\text{C}$ ramp-up), and anti-duck-curve protocols.
6. **BIS IS 16444 Smart Meter Anti-Tamper & Revenue Protection Protocol** (`smart_meter_tampering_anti_theft.md`): Magnetic tamper thresholds ($> 0.2\text{ Tesla}$), neutral disturbance detection, phase bypass signatures ($0\text{ kW}$ active power with non-zero voltage), and automated discom notification within 15 minutes.

### 6.2 Ingestion Pipeline & Semantic Chunking
In `backend/services/document_ingestion.py`, markdown and PDF documents are extracted into semantically coherent passage chunks:
- Preservation of rich metadata: `title`, `authority`, `section`, `page`, `chunk_id`, and `doc_type`.
- Overlapping boundary preservation to prevent semantic context fragmentation.
- Total chunks indexed: **38 fine-grained regulatory passages**.

### 6.3 Embedding Generation & FAISS Vector Indexing
1. **Embedding Model**: `sentence-transformers/all-MiniLM-L6-v2`:
   - Dimension: $d = 384$.
   - Pre-trained on over 1 billion sentence pairs for semantic search.
   - Generates compact, highly discriminative dense representations.
2. **FAISS Vector Index**:
   - Vectors are L2-normalized: $\tilde{v} = \frac{v}{\|v\|_2}$.
   - Stored in a FAISS `IndexFlatIP` (Inner Product) index.
   - Because all vectors have unit norm, the inner product equals exact **cosine similarity**:
     $$\langle \tilde{q}, \tilde{d} \rangle = \cos(\theta)$$
   - Serialized to `backend/models/rag_faiss.index` (57.0 KB) with metadata in `backend/models/rag_chunks.json` (37.5 KB).

### 6.4 Hybrid Retrieval & Hallucination Guardrails
To maximize recall across both exact regulatory alphanumeric codes (e.g., "IS 16444", "Section 5.3") and semantic concepts (e.g., "why does solar drop create a steep ramp?"), the system employs a **hybrid semantic-lexical retrieval pipeline**:
1. Compute dense cosine similarity via FAISS: $S_{\text{dense}}(q, d) \in [-1, 1]$.
2. Compute keyword token overlap score: $S_{\text{lexical}}(q, d) \in [0, 1]$.
3. Combine scores:
   $$S_{\text{hybrid}} = 0.85 \cdot S_{\text{dense}} + 0.15 \cdot S_{\text{lexical}}$$
4. Select top-$k$ documents ($k = 3$) exceeding relevance threshold $\tau = 0.35$.

#### Strict Hallucination Guardrails
The system prompt injects strict constraints:
- "Answer solely using the provided context."
- "If the context does not contain sufficient facts to answer the question, clearly state: 'Insufficient regulatory context available to answer this question.'"
- "Every factual claim must cite [Document Title, Section, Page]."

### 6.5 Unified ML-RAG Fusion (Root Cause Analysis & Dispatch Insights)
The platform features three specialized fusion endpoints that combine ML predictions with RAG reasoning:
1. `POST /api/ai/explain-anomaly`: Automatically extracts anomalous telemetry (actual demand, expected baseline, deviation percentage, Z-score) and prompts the LLM to perform an automated Root Cause Analysis (RCA) citing applicable NLDC or SERC contingency protocols.
2. `POST /api/ai/forecast-insights`: Gathers 24-hour ahead peak demand predictions, identifies the projected peak hour and growth percentage, and synthesizes a peak-shaving dispatch strategy citing POSOCO BESS discharge rules and ToD tariff rates.
3. `POST /api/ai/meter-diagnostic/{id}`: Inspects individual smart meter telemetry (voltage, current, power factor, active power) and audits compliance against CEA Power Quality Code Section 5.3 and BIS IS 16444 anti-tamper standards.

---

## Chapter 7: Experimental Results & Benchmarking

### 7.1 Forecasting Performance & Baseline Comparisons
The dataset of 5,712 hourly observations was partitioned into a chronological 80% training set (4,569 hours) and 20% test set (1,143 hours) without future data leakage.

#### Baseline Formulations
1. **Lag-24 Naive Persistence Baseline**:
   $$\hat{y}_t = y_{t-24}$$
2. **Seasonal Day-of-Week Mean Baseline**:
   $$\hat{y}_t = \frac{1}{|S_{\text{dow}, h}|} \sum_{k \in S_{\text{dow}, h}} y_k$$

#### Quantitative Results Table
| Model | MAE (MW) | RMSE (MW) | MAPE (%) | Improvement vs Naive MAE | Improvement vs Naive RMSE |
|---|:---:|:---:|:---:|:---:|:---:|
| Seasonal Mean Baseline | 4365.25 | 5010.44 | 114.72% | -873.0% | -667.2% |
| Lag-24 Naive Persistence Baseline | 448.62 | 653.09 | 12.53% | Reference (0.0%) | Reference (0.0%) |
| **XGBoost Quantile Forecaster (Ours)** | **389.54** | **559.70** | **11.00%** | **+13.17% Reduction** | **+14.30% Reduction** |

#### Uncertainty Interval Validation
- **Nominal Prediction Interval**: 90.0% ($\alpha = 0.05$ to $\alpha = 0.95$).
- **Prediction Interval Coverage Probability (PICP)**:
  $$\text{PICP} = \frac{1}{N_{\text{test}}} \sum_{i=1}^{N_{\text{test}}} \mathbb{I}\left(\hat{y}_{\text{lower}, i} \le y_i \le \hat{y}_{\text{upper}, i}\right) = \mathbf{97.55\%}$$
- **Mean Prediction Interval Width (MPIW)**: **2687.26 MW**.
- The model successfully encloses 97.55% of all ground-truth demand realizations, exceeding the 90.0% nominal target and demonstrating robust risk management margins for control room operators.
- Figure saved to `plots/forecasting_evaluation_plot.png`.

### 7.2 Anomaly Detection Validation & Concordance Analysis
The Isolation Forest was evaluated over the 5,712 operational hours:
- Total anomalies detected: **200 anomalous hours** (3.50% empirical contamination rate).
- Severity distribution: **146 High Severity**, **54 Medium Severity**.

#### Concordance with 3-Sigma Statistical Outliers
To validate unsupervised clustering quality against established statistical distribution theory, anomalies were cross-referenced with points exhibiting absolute rolling Z-scores $|Z| \ge 3.0$:
- 3-Sigma Outliers identified: 177 hours.
- Isolation Forest Concordance: **96.6% overlap** with 3-Sigma outliers.
- Furthermore, the Isolation Forest detected 23 subtle multivariate anomalies where no single feature exceeded 3 standard deviations, but their joint interaction (e.g., high consumption during deep night with sudden variance drops) was uncharacteristic.

#### Semi-Supervised Synthetic Benchmark
Using injection of known grid stress events (sudden industrial dropouts, heatwave surges):
- **Precision**: **82.61%**
- **Recall**: **76.00%**
- **F1-Score**: **0.7917**
- Figure saved to `plots/anomaly_detection_plot.png`.

### 7.3 RAG Retrieval Evaluation & Latency Metrics
A comprehensive evaluation suite (`evaluate_rag.py`) tested 12 domain queries across 6 regulatory categories against both the FAISS Dense Semantic Index and a Keyword Baseline.

#### Evaluation Metrics
1. **Hit Rate @ $k$**: Proportion of queries where the ground-truth document was retrieved within the top-$k$ results:
   $$\text{Hit Rate @ } k = \frac{1}{|Q|} \sum_{q=1}^{|Q|} \mathbb{I}(\text{rank}_q \le k)$$
2. **Mean Reciprocal Rank (MRR)**:
   $$\text{MRR} = \frac{1}{|Q|} \sum_{q=1}^{|Q|} \frac{1}{\text{rank}_q}$$
3. **Query Latency**: Measured in milliseconds.

#### Quantitative Retrieval Comparison Table
| Metric | Keyword Baseline | FAISS Dense Vector Store (Ours) | Relative Improvement |
|---|:---:|:---:|:---:|
| **Hit Rate @ 1** | 75.00% | **91.67%** | **+16.67% (+22.2% relative)** |
| **Hit Rate @ 3** | 75.00% | **100.00%** | **+25.00% (+33.3% relative)** |
| **Mean Reciprocal Rank (MRR)** | 0.7500 | **0.9583** | **+27.77% gain** |
| **Average Query Latency** | 0.00 ms | **12.77 ms** | Sub-15ms real-time throughput |

- In 11 out of 12 test queries, the dense FAISS retriever ranked the exact ground-truth authority chunk as the #1 match.
- In 100% of test queries, the target chunk was within the top 3 results.
- Evaluation data persisted in `data/rag_evaluation_report.json` and plotted in `plots/rag_evaluation_plot.png`.

### 7.4 System Integration, Resilience & Test Automation
The automated test suite (`pytest`) covers unit, integration, end-to-end, and resilience dimensions:
- `tests/test_preprocessing.py`: Verifies datetime uniform index creation, time-based missing value interpolation, and non-empty dataframe validation (4 tests).
- `tests/test_features.py`: Verifies lag alignment ($t-1, t-24$), cyclical trigonometric ranges, rolling mean calculation, and zero NaN leaks (4 tests).
- `backend/tests/test_api_endpoints.py`: Validates FastAPI REST endpoints (`/healthz`, `/api/chat`, `/api/demand/forecast`, `/api/anomalies`, `/api/meters`, `/api/metrics`, `/api/ai/health`) (9 tests).
- `backend/tests/test_e2e_simulation.py`: Validates simulated smart meter streaming into ingestion endpoints and database persistence (1 test).
- `backend/tests/test_resilience_and_fallbacks.py`: Tests offline fallback generators when Groq API keys are absent, rate-limited, or when meter IDs are invalid (5 tests).
- **Result**: **23 out of 23 tests passing (100% pass rate)**.

### 7.5 Containerization & Multi-Container Performance
The production system is encapsulated within a three-tier `docker-compose.yml` configuration:
1. **`db` (PostgreSQL 15 Alpine)**: Initialized with `docker/init-db.sql`, featuring persistent named volume storage and healthy status checks.
2. **`backend` (FastAPI / Python 3.12-slim)**: Includes system OpenMP runtime (`libgomp1`), optimized Python wheels, and automated startup health checks.
3. **`frontend` (Expo Web / Nginx 1.25 Alpine)**: Multi-stage Docker build producing a minified static web bundle served by Nginx with Gzip compression and reverse proxy routing `/api/` directly to the backend.
- Verified by automated validation script `scripts/verify_docker_setup.py` (100% passing).

---

## Chapter 8: Conclusion & Future Scope

### 8.1 Summary of Deliverables
This capstone research successfully designed, developed, benchmarked, and containerized **BigBachat Energy Intelligence**, achieving all initial project objectives:
1. Processed ~3.58 million raw smart meter readings into a clean, uniform 5,880-hour dataset and engineered 19 temporal, cyclical, autoregressive, and rolling features.
2. Trained an **XGBoost Quantile Forecaster** delivering 13.17% MAE and 14.30% RMSE error reductions over naive persistence baselines with a 97.55% 90% confidence envelope coverage.
3. Implemented an **Isolation Forest Anomaly Detector** achieving 96.6% concordance with statistical 3-Sigma limits and an F1-score of 0.7917.
4. Built a **FAISS Vector RAG Engine** indexing six official Indian energy codes, achieving 100% Hit Rate @ 3, an MRR of 0.9583, and sub-15ms latency, seamlessly linked with Groq LLM for cited Root Cause Analysis.
5. Deployed a high-performance **FastAPI backend** and **React Native (Expo) dashboard** fully orchestrated in Docker.
6. Validated end-to-end reliability through a comprehensive 23-test automated test suite.

### 8.2 Academic & Industry Impact
- **Discom Economic Savings**: Accurate short-term load forecasting directly reduces Deviation Settlement Mechanism (DSM) penalties imposed by regional load despatch centres when actual demand deviates from schedules.
- **Enhanced Grid Resilience**: Multi-tier anomaly detection flags phase imbalance and transformer overloads before catastrophic hardware failures occur.
- **Operational Empowerment**: Grounded RAG eliminates cognitive fatigue in grid control rooms by synthesizing complex regulatory requirements into plain, cited recommendations in real time.

### 8.3 Future Directions
1. **Edge AI Deployment**: Porting the Isolation Forest and quantile forecasting inference engines to edge smart meter gateway hardware (e.g., Raspberry Pi or ESP32-based AMI data concentrator units) for local tamper detection without cloud bandwidth overhead.
2. **Exogenous Meteorological Integration**: Integrating real-time weather API feeds (solar irradiance, wet-bulb temperature, humidity index) into the XGBoost feature store to improve forecasting during extreme weather transitions.
3. **Automated Demand Response (ADR)**: Connecting the LLM recommendation engine directly to OpenADR 2.0b protocols to trigger automated smart thermostat set-point adjustments and BESS discharge schedules during high-tariff peak hours.

---

## References

1. **Central Electricity Authority (CEA)**. (2023). *Technical Standards for Connectivity to the Grid (Power Quality and Smart Metering Amendments)*. New Delhi: Ministry of Power, Government of India.
2. **National Load Despatch Centre (NLDC / Grid-India)**. (2023). *Operating Procedure for National Grid: Operational Reserves and Frequency Control Regulations*. New Delhi.
3. **State Electricity Regulatory Commission (SERC)**. (2024). *Tariff Schedule and Demand Side Management Guidelines for FY 2024–2025*.
4. **Bureau of Indian Standards (BIS)**. (2020). *IS 16444: A.C. Static Direct Connected Watt-Hour Smart Meters, Class 1 and 2 — Specification*.
5. **Council on Energy, Environment and Water (CEEW)**. (2020). *Electricity Smart Meter Dataset from Mathura, Uttar Pradesh, India*. Kaggle: `pythonafroz/electricity-smart-meter-data-from-india`.
6. **Chen, T., & Guestrin, C.** (2016). *XGBoost: A Scalable Tree Boosting System*. Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, 785–794.
7. **Liu, F. T., Ting, K. M., & Zhou, Z. H.** (2008). *Isolation Forest*. 2008 Eighth IEEE International Conference on Data Mining, 413–422.
8. **Lewis, P., et al.** (2020). *Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks*. Advances in Neural Information Processing Systems (NeurIPS 2020), 33, 9459–9474.
9. **Johnson, J., Douze, M., & Jégou, H.** (2019). *Billion-Scale Similarity Search with GPUs (FAISS)*. IEEE Transactions on Big Data, 7(3), 535–547.
10. **Reimers, N., & Gurevych, I.** (2019). *Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks*. Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing (EMNLP).
