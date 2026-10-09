# Features

This document outlines the features implemented in the **BigBachat** Energy Intelligence application.

---

## 1. Backend & Data Layer
- **SQLite Relational Data Storage**: Zero-configuration local database storage for smart meters and time-series telemetry (Enterprise PostgreSQL migration scheduled in future roadmap; see [FEATURES_TO_ADD.md](file:///d:/PBL%20VII/FEATURES_TO_ADD.md)).
- **Prisma ORM Implementation**: Type-safe database queries and schema migrations.
- **Synthetic Data Generation**: High-fidelity electricity telemetry generator with realistic daily curves, weather covariates, and anomaly injections.
- **RESTful API**: Exposes `/api/meters/:id` and telemetry endpoints.

---

## 2. BigBachat Mobile Application (React Native / Expo)

### Cross-Platform & Device Optimization
- Tailored for iOS and Android with mobile-first viewport design (390 x 844 px).
- WCAG AA compliant contrast and 44px minimum touch targets.
- Dynamic Theme Engine: Instant toggle between **Light Mode** and **Dark Mode**.

### Navigation & Tabs
- **4-Tab Bottom Navigation Bar**: Overview, Forecast, Anomalies, and a prominent elevated center Assistant tab.

### Screen 1: Overview (Home)
- **Header**: BigBachat branding with live telemetry status indicator (green = live, amber = stale, red = offline) and last-updated timestamp.
- **2x2 Operational KPI Grid**:
  - Current Demand (`7,420 MW`) with prominent deviation badge (`▲ +8.3% vs expected`).
  - Expected Baseline (`6,850 MW`).
  - Peak Demand Today (`8,110 MW` at `19:00`).
  - Anomalies Today (`2` unresolved).
- **24-Hour Sparkline**: Interactive actual vs. expected demand curve with touch-and-scrub data point inspection and anomaly markers.
- **Recent Alerts List**: 3 urgent telemetry events with time, zone description, and severity tags (`High`, `Medium`).
- **Prominent Assistant Quick Launch**: Direct shortcut to ask *"Why was demand high today?"*.
- **Pull-to-Refresh**: Native pull-to-refresh to sync grid status.

### Screen 2: Demand Forecast
- **Segmented Range Control**: Switch dynamically between `24h` (default), `48h`, and `7d` forecast windows.
- **Interactive Multi-Series Chart**:
  - Solid line for historical telemetry.
  - Dashed line in accent cyan for XGBoost model projections.
  - Shaded 90% confidence envelope polygon.
  - Vertical `"NOW"` pin indicating real-time dividing line.
  - Touch-and-drag scrubbing tooltip showing timestamp, predicted MW, and confidence interval.
- **Summary Metrics Row**: Projected Peak (time & MW), Forecast Average, and expected load growth % vs yesterday.
- **Collapsible Model Info Section**: Algorithm breakdown (`XGBoost v3.2-prod`), last trained time, and error metrics (MAE, RMSE, MAPE %) compared against persistent naive baseline.
- **View Mode Switcher**: Alternate between chart mode and hourly tabular list view.

### Screen 3: Anomaly Detection & Auditing
- **Dual-Axis Filters**: Date range (`Today`, `7 days`, `30 days`) and severity filter chips (`All`, `High`, `Medium`, `Low`).
- **Summary Metric Strip**: Total anomalies in window, maximum deviation %, and most affected calendar day.
- **Rich Anomaly Cards**:
  - Date and timestamp.
  - Actual vs expected demand in tabular figures.
  - Semantic color badges (`High` = Red, `Medium` = Amber, `Low` = Green).
  - Anomaly severity score bar from `0.00` to `1.00`.
  - Sparkline mini-chart highlighting the deviation window.
- **Deep-Dive Anomaly Detail Bottom Sheet**:
  - Zoomed comparison chart around detection time (T-3h to T+3h).
  - Statistical context: Rolling 24h mean, standard deviation, and Z-score deviation (+4.28σ).
  - *"Explain this anomaly in Assistant"* action pre-filling chat context.
  - Interactive *"Mark as Reviewed"* status action.
- **Empty State**: Friendly illustration and prompt when no anomalies match the active filter criteria.

### Screen 4: Energy RAG Assistant (Chat)
- **Document-Grounded Conversations**: Header info dialog detailing citation verifiability.
- **Suggested Inquiry Chips**: Quick-start prompt chips for common operational investigations.
- **Distinct Chat Threads**: User messages highlighted on right; assistant responses formatted on neutral cards.
- **Live Telemetry Context Card**: Distinct callout displayed above answers when live numbers are referenced.
- **Document Source Citation Chips**: Direct links to cited reports (e.g., `Energy Report 2025 · p. 17`, `Grid Operations Guideline · p. 4`).
- **Source Citation Bottom Sheet**: Displays exact quoted passage excerpt, issuing authority, publication date, and section clause.
- **System States**: Animated typing indicator (`"Searching indexed documents…"`), insufficient information notice, and retry error card.
- **Input Bar**: Message input field with send action and microphone placeholder.

### State Resilience Simulation
- Built-in simulation control panel in header to test **Stale Telemetry Banners**, **Offline Network Modes**, and **Shimmering Skeleton Loaders**.
