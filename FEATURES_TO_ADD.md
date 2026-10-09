# 🚀 BigBachat: Features to Add & Future Enhancements

> **Document Scope**: Proposed feature specifications, architectural requirements, and implementation priorities for the next evolution of the **BigBachat Energy Intelligence & Smart Meter Platform**.

---

## 📌 Executive Summary

Building upon BigBachat's core strengths—**XGBoost demand forecasting**, **Isolation Forest anomaly detection**, **RAG regulatory intelligence**, and **multi-agent grid consensus**—these enhancements elevate the platform from an analytical dashboard to an **action-oriented, consumer-first, and prosumer-ready smart energy ecosystem**.

---

## 📑 Feature Modules Overview

| # | Feature Module | Target Audience | Primary Impact | Priority | Status |
|---|---|---|---|:---:|:---:|
| 1 | **Bill Predictor & Tariff Slab Tracker** | Residential & Commercial Consumers | Direct household savings & budget control | **P0 (Critical)** | ✅ **Implemented** |
| 2 | **Appliance-Level Disaggregation (NILM)** | All Consumers | Actionable power consumption insights | **P0 (Critical)** | Planned |
| 3 | **Live Ticking Telemetry & Meter Switcher** | Grid Operators, Demonstrators, Users | Real-time engagement & multi-property support | **P1 (High)** | Planned |
| 4 | **Voice Assistant & Bilingual Localization (EN/HI)** | Everyday Indian Households | Accessibility & broad adoption | **P1 (High)** | Planned |
| 5 | **Rooftop Solar & Net Metering (Prosumer Mode)** | Solar Rooftop Owners | Clean energy ROI & export tracking | **P1 (High)** | Planned |
| 6 | **Eco-Gamification & Carbon Offset Tracker** | Sustainability-Focused Consumers | Behavior change through rewards & streaks | **P2 (Medium)** | ✅ **Implemented** |
| 7 | **In-App Notification Center & Energy Audit Reports** | Consumers & Utility Auditors | Proactive surge alerts & shareable audit PDFs | **P2 (Medium)** | Planned |
| 8 | **Enterprise PostgreSQL & TimescaleDB Migration** | DevOps & Cloud Enterprise Infrastructure | Scalable timeseries storage & multi-tenant cloud clustering | **P2 (Future)** | Planned |

---

## 🔍 Detailed Feature Specifications

---

### Module 1: Bill Predictor & Tariff Slab Tracker ("Bachat Engine")

#### Objective
Demystify electricity bills by projecting month-end expenditure in real time and warning users before they graduate into higher tariff slabs.

#### Key Capabilities
1. **Live Projected Monthly Bill (₹):**
   - Continuously computes estimated monthly cost based on month-to-date (MTD) consumption run-rate and historical diurnal patterns.
   - Compares against previous month's bill with a savings delta: *e.g., "Trending ₹420 lower than last month (-12%)"*.
2. **Interactive Tariff Slab Progress Bar:**
   - Visual tiered progress tracker mapped to State Electricity Regulatory Commission (SERC) tariff slabs:
     - **Slab 1 (0 – 100 kWh)**: Subsidized / Lifeline rate (e.g., ₹3.50/unit)
     - **Slab 2 (101 – 300 kWh)**: Standard domestic rate (e.g., ₹5.80/unit)
     - **Slab 3 (301+ kWh)**: Peak slab rate (e.g., ₹7.90/unit)
   - Proactive alert when approaching next slab: *"18 kWh remaining in Slab 1 before rate increases"*.
3. **Time-of-Day (ToD) Surcharge Calculator:**
   - Quantifies the financial cost of running heavy appliances during peak hours (18:00 – 22:00) vs off-peak hours (solar / late-night).
   - Shows potential savings: *"Shifting washing machine & water heater saves up to ₹380/month"*.
4. **Monthly Budget Ceiling & Alerts:**
   - User-configurable budget cap (e.g., ₹2,500/month).
   - In-app warning when consumption velocity exceeds the budget target by 10%.

#### Technical Touchpoints
- **Backend**: Endpoint `GET /api/billing/estimate?meter_id={id}` calculating progressive slab costs, fixed charges, and fuel adjustment charges (FAC).
- **Mobile**: `BillEstimatorCard.js` component integrated into `OverviewScreen`.

---

### Module 2: Appliance-Level Usage Breakdown (NILM Estimation)

#### Objective
Provide consumers with an intuitive breakdown of *where* their power is going, using Non-Intrusive Load Monitoring (NILM) statistical signatures.

#### Key Capabilities
1. **Category Breakdown Donut / Bar Chart:**
   - **Cooling & HVAC (Air Conditioner)**: Estimated % and kWh (typically 40–50% during summer afternoons).
   - **Refrigeration**: Continuous compressor cycle estimation (15–20%).
   - **Water Heating / Geyser**: High-wattage morning/evening spikes (10–15%).
   - **Lighting, Electronics & Base Load**: Standby and baseline load (15–20%).
2. **Actionable Micro-Recommendations per Category:**
   - AC: *"Setting temperature to 24°C instead of 20°C saves ~24% on cooling costs"*.
   - Standby Vampire Load: *"Base load during 02:00–05:00 is high (450W). Check unplugged entertainment devices"*.
3. **Appliance Anomaly Flag:**
   - Detects abnormal appliance behavior (e.g., refrigerator compressor running continuously without cycling, indicating a faulty door seal or low refrigerant).

#### Technical Touchpoints
- **Backend**: Statistical disaggregation algorithm or pretrained lightweight NILM model estimating category consumption from 15-minute interval telemetry.
- **Mobile**: `ApplianceBreakdownCard.js` with interactive expandable category drawers.

---

### Module 3: Live Ticking Telemetry & Multi-Meter Switcher

#### Objective
Make the application feel dynamically alive during live demonstrations and support multi-property accounts (e.g., home, shop, solar installation).

#### Key Capabilities
1. **Animated "Live Pulse" Meter Counter:**
   - Real-time animated wattage counter ticking subtly every few seconds to reflect simulated or incoming smart meter telemetry.
   - Status badge toggling between:
     - 🟢 **Live Telemetry (Real-Time)**
     - 🟡 **Cached / Stale (> 15 min)**
     - 🔴 **Offline Simulation Mode**
2. **Header Multi-Meter Switcher Dropdown:**
   - Quick bottom-sheet or dropdown menu in the header:
     - 🏠 **Home Smart Meter** (`#MATH-1042` · Domestic Single Phase)
     - 🏪 **Grocery Shop** (`#MATH-2091` · Commercial Three Phase)
     - 🌾 **Agricultural Pump** (`#MATH-0814` · Dedicated Feeder)
     - ☀️ **Solar Prosumer Feeder** (`#MATH-3108` · Net Metered)
   - Seamlessly switches state, charts, anomalies, and assistant context per meter.

#### Technical Touchpoints
- **Mobile**: `MeterSelectorModal.js` + state context provider `MeterContext.js`.
- **Backend**: Multi-meter fixtures in database (`meters` table with category types).

---

### Module 4: Voice Assistant & Bilingual Localization (EN / HI)

#### Objective
Enable natural language spoken queries and bilingual Hindi/English support to cater directly to Indian smart meter deployments.

#### Key Capabilities
1. **Speech-to-Text (Voice Query) for Assistant:**
   - Wire up the microphone button on `AssistantScreen`.
   - Uses Web Speech API (on Web) and Expo Speech / Voice recognition (on iOS/Android).
   - Direct speech queries: *"Mera bill kitna banega?"* or *"Why is power usage high today?"*.
2. **1-Tap Language Toggle (English / हिन्दी):**
   - Seamless toggle button in the header (`EN` | `हिन्दी`).
   - Translates all KPI metrics, navigation tabs, alert cards, and assistant quick-prompt chips:
     - *"Power Used Now"* → *"वर्तमान बिजली खपत"*
     - *"Peak Rush Today"* → *"आज का अधिकतम लोड"*
     - *"Normal Eco-Target"* → *"सामान्य बचत लक्ष्य"*
     - *"High Power Surge"* → *"असामान्य बिजली वृद्धि"*

#### Technical Touchpoints
- **Mobile**: `i18n.js` lightweight localization map; integration with `expo-speech` / Web Speech Recognition.

---

### Module 5: Rooftop Solar & Net Metering (Prosumer Mode)

#### Objective
Empower households and commercial entities with solar rooftop photovoltaic (PV) systems to track generation, grid export, and net billing credits.

#### Key Capabilities
1. **Three-Way Power Flow Diagram:**
   - Interactive visual flow: **Solar PV Generation** ➡️ **Home Consumption** ➡️ **Battery Storage (BESS)** ➡️ **Grid Export**.
2. **Dual-Curve Visualization:**
   - Overlay solar generation bell curve (peak at 12:00–14:00) against household consumption curve.
   - Highlights **Self-Consumption Ratio** vs **Net Exported Units**.
3. **Net Metering Savings Calculator:**
   - Tracks credits earned for electricity fed back into the grid at feed-in tariff (FiT) rates.

#### Technical Touchpoints
- **Backend**: Endpoint `GET /api/solar/telemetry` with solar generation modeling.
- **Mobile**: `SolarProsumerCard.js` toggleable via meter type.

---

### Module 6: Eco-Gamification & Carbon Offset Tracker

#### Objective
Drive long-term behavioral change through streaks, eco-badges, and tangible carbon offset metrics.

#### Key Capabilities
1. **Carbon Footprint Metric ($\text{CO}_2$ Avoided):**
   - Computes greenhouse gas savings: $\text{Units Saved (kWh)} \times 0.82 \text{ kg CO}_2/\text{kWh}$ (India grid emission factor).
   - Relatable metric: *"Equivalent to planting 4 trees this month"*.
2. **Eco-Badges & Achievements:**
   - 🏅 **Peak Shifter**: Shifted heavy loads outside peak hours for 5 consecutive days.
   - 🌟 **Green Champion**: Kept consumption below the eco-target for an entire billing cycle.
   - ⚡ **Vampire Hunter**: Reduced night-time idle base load below 150W.
3. **Neighborhood Benchmark ("Eco-Rank"):**
   - Anonymous community comparison: *"You used 18% less electricity than similar homes in Mathura West"*.
   - Percentile ranking (`Top 14% in Mathura West`) and community feeder distribution.
4. **Daily Streaks, Levels & Action Logger:**
   - 7-day streak calendar with daily kg CO₂ avoided tracking.
   - Level progression system (e.g. `Lvl 3: Green Luminary`) with XP progress bars.
   - Interactive 1-tap eco-action logging (+40 XP for laundry shift, +50 XP for AC at 24°C+).

#### Technical Touchpoints
- **Backend Service**: `backend/services/gamification_service.py` calculating carbon footprint, badge criteria evaluation, neighborhood percentile, and action logging.
- **FastAPI Endpoints**: `backend/api/gamification.py` with `GET /api/gamification/dashboard`, `GET /api/gamification/carbon`, `GET /api/gamification/badges`, `GET /api/gamification/neighborhood`, and `POST /api/gamification/log-action`.
- **Mobile Component**: `mobile/src/components/EcoGamificationCard.js` integrated into `OverviewScreen.js` with subtabs, streak flame pill, badge modal, and offline fallback in `mobile/src/services/api.js`.
- **Tests**: `backend/tests/test_gamification.py` (5/5 automated unit & integration tests passing).

---

### Module 7: In-App Notification Center & Energy Audit Reports

#### Objective
Ensure critical grid and tariff alerts are never missed, and allow users to export documented reports for review or subsidy claims.

#### Key Capabilities
1. **Header Notification Bell Tray:**
   - Displays unread notifications with badge count:
     - ⚡ **Surge Alert**: *"Current draw +12% over normal baseline"*.
     - ⏰ **Peak Hours Approaching**: *"Peak tariff starts in 30 minutes (18:00). Switch off high-load devices"*.
     - 💳 **Bill Milestone**: *"Monthly bill has crossed ₹2,000 threshold"*.
2. **Exportable Energy Audit Report (PDF / Image Summary):**
   - One-tap generation of a clean, branded **"BigBachat Monthly Energy Statement"**:
     - Total units consumed & peak demand.
     - Detected anomalies & resolution status.
     - Total rupees saved via off-peak scheduling.
     - AI Auditor summary remarks.
   - Easy sharing via WhatsApp, email, or local download.

---

### Module 8: Enterprise Cloud PostgreSQL & TimescaleDB Migration (Future Infrastructure)

#### Objective
Scale BigBachat from local single-tenant zero-config SQLite (`electricity_demand.db`) to an enterprise-grade, high-throughput cloud PostgreSQL 15+ / TimescaleDB cluster capable of ingesting millions of 15-minute smart meter intervals concurrently across multiple DISCOM utility circles.

#### Rationale for Future Phase
- **Current Architecture**: SQLite provides 100% self-contained, zero-configuration local execution with instant startup and no background daemon dependencies, which is ideal for development, testing, and academic project evaluation.
- **Production Needs**: Real-world utility deployment requires distributed connection pooling, concurrent multi-feeder ingestion, table partitioning by timestamp and meter ID, and cloud managed failover (Supabase, Neon serverless, AWS Aurora).

#### Key Capabilities
1. **TimescaleDB Hypertables & Compression:**
   - Automatic time-series chunking on `interval_data` and `instantaneous_readings` based on 7-day chunk intervals.
   - Native columnar compression achieving up to 90% disk reduction for historical telemetry.
2. **Connection Pooling & Concurrency:**
   - PgBouncer or SQLAlchemy `QueuePool` configuration supporting thousands of concurrent HTTP POST telemetry flushes from smart meters.
3. **Database Migration Pipeline (Alembic):**
   - Automated schema evolution toolchain to version tables, indexes, and triggers across development, staging, and production.
4. **Cloud Database Provisioning:**
   - 1-click cloud configuration with managed PostgreSQL providers (Supabase / Neon / RDS) via standard `DATABASE_URL` environment variables.

#### Technical Touchpoints
- **ORM Configuration**: Toggle SQLAlchemy engine driver (`postgresql+psycopg2://` or `postgresql+asyncpg://`).
- **Migration Scripts**: Initial Alembic baseline migration matching the unified schema.
- **Docker Compose Profile**: Optional `--profile enterprise` service definition.

---

## 🏗️ Architecture & Implementation Roadmap

```
Phase A: Consumer Core (Sprints 12-13)
├── Bill Predictor & Slab Tracker (Module 1)
└── Live Ticking Meter & Meter Switcher (Module 3)
         ↓
Phase B: Deep Analytics & AI Voice (Sprints 14-15)
├── Appliance Disaggregation NILM (Module 2)
└── Voice Assistant & Hindi Localization (Module 4)
         ↓
Phase C: Advanced Sustainability & Reporting (Sprints 16-17)
├── Solar Prosumer & Net Metering (Module 5)
├── Eco-Gamification & Badges (Module 6)
└── Notification Bell & PDF Export (Module 7)
         ↓
Phase D: Enterprise Infrastructure & Scaling (Future Development)
├── Enterprise Cloud PostgreSQL & TimescaleDB Migration (Module 8)
└── Automated Alembic Database Migrations & Cloud Clustered Replication
```

---

## 📊 Summary Priority & Complexity Matrix

| Feature | User Impact | Tech Complexity | Recommended Order |
|---|:---:|:---:|:---:|
| **Bill Predictor & Slab Tracker** | ⭐⭐⭐⭐⭐ | Medium | **1st** |
| **Live Ticking Meter & Switcher** | ⭐⭐⭐⭐ | Low | **2nd** |
| **Appliance Disaggregation (NILM)** | ⭐⭐⭐⭐⭐ | Medium | **3rd** |
| **Hindi Language & Voice Input** | ⭐⭐⭐⭐ | Low-Medium | **4th** |
| **Solar Prosumer Mode** | ⭐⭐⭐⭐ | Medium | **5th** |
| **Eco-Badges & Carbon Offset** | ⭐⭐⭐ | Low | **6th** |
| **Energy Audit PDF Export** | ⭐⭐⭐ | Medium | **7th** |
| **Enterprise PostgreSQL & TimescaleDB** | ⭐⭐⭐⭐ | High | **8th (Future)** |
