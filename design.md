# BigBachat Energy Intelligence - Architecture & Design System

## 1. System Architecture

The application is structured around an Energy Intelligence & Monitoring architecture for operators and analysts:

- **Presentation Layer**: Mobile-first application built with React Native and Expo targeting iOS and Android (390 x 844 px standard baseline).
- **Forecasting & Analytics Engine**: Machine learning demand forecasting based on gradient boosted trees (XGBoost), quantile confidence intervals, and dynamic anomaly scoring (Z-score + residual deviation).
- **Energy RAG Assistant Engine**: Contextual LLM assistant with live telemetry grounding and verifiable citations linked directly to official regulatory filings and operating manuals.

---

## 2. UI/UX Design System

### Design Principles
- **Clarity over Decoration**: Crisp typography, high contrast, tabular numerals for megawatts (MW) and timestamps.
- **Calm Semantic Colors**: Deep teal as primary brand identity, vivid sky-cyan for predictive curves, and strict semantic reserving of Red for anomalies/critical limits.
- **Dual Theme Support**: Full dynamic Light and Dark mode switching with accessible WCAG AA contrast.
- **Touch Ergonomics**: Minimum 44px touch targets on all interactive tabs, chips, buttons, and scrubber points.

### Color Tokens

| Token | Dark Mode | Light Mode | Usage |
|---|---|---|---|
| **Background** | `#0A0F1D` | `#F8FAFC` | Primary screen canvas |
| **Card Surface** | `#131B2E` | `#FFFFFF` | Metric and analytical cards |
| **Primary Brand** | `#14B8A6` | `#0F766E` | Deep Teal brand, active states |
| **Forecast Accent** | `#38BDF8` | `#0284C7` | Forecast curves, scrubbing cursor |
| **Danger (Anomaly)**| `#EF4444` | `#DC2626` | High deviation alerts, critical spikes |
| **Warning** | `#F59E0B` | `#D97706` | Moderate deviation, stale banner |
| **Success** | `#10B981` | `#16A34A` | Baseline stability, live sync |

---

## 3. Screen Hierarchy & Navigation

A four-tab bottom navigation bar anchors the experience:

1. **Overview (Home)**:
   - Live telemetry status dot & last-updated timestamp
   - 2x2 Operational KPI grid (`7,420 MW` current, `6,850 MW` expected baseline, `8,110 MW` peak today at 19:00, `2` anomalies today)
   - Interactive 24-hour actual vs. expected sparkline with touch scrubbing
   - Recent alerts feed (3 items) with severity indicators
   - Quick launch card: "Ask why demand changed"
2. **Forecast**:
   - Time window segmented control: `24h` (default), `48h`, `7d`
   - Dual-series line chart: solid historical telemetry, dashed XGBoost forecast, shaded 90% confidence envelope, and a "NOW" vertical divider
   - Metric summary: Forecast peak, forecast mean, and load growth % vs yesterday
   - Collapsible model performance card: MAE, RMSE, MAPE %, training timestamp
   - View mode toggle between interactive chart and hourly tabular view
3. **Anomalies**:
   - Date range selector (`Today`, `7 days`, `30 days`) and severity chip filters (`All`, `High`, `Medium`, `Low`)
   - Anomaly summary strip (detected count, peak deviation, most affected date)
   - Anomaly cards with actual vs expected demand, colored severity chip, 0–1 score bar, and miniature trend sparkline
   - Deep-dive bottom sheet: multi-hour comparison plot, rolling mean/std dev context, Z-score, "Explain in Assistant" button, and "Mark as reviewed" action
   - Calm empty state when filters find no anomalies
4. **Assistant (Chat)**:
   - Header with grounding info dialog explaining citation verification
   - Suggested investigation prompt chips
   - Chat thread with user messages in accent color and assistant cards on neutral surface
   - Inline **Live Telemetry Context Card** displaying real-time figures used in reasoning
   - Clickable source citation chips (e.g., `Energy Report 2025 · p. 17`)
   - **Source Citation Bottom Sheet** with exact quoted excerpt, section name, publication date, and authority
   - Special states: animated document searching indicator, insufficient information notice, and retry error handling
   - Bottom input bar with text field, send action, and voice input placeholder

---

## 4. Component Architecture

```
mobile/src/
├── theme/
│   ├── colors.js           # Light & Dark color token definitions
│   └── ThemeContext.js     # Theme provider + simulation flags (stale, offline, skeleton)
├── data/
│   └── mockData.js         # Domain data, XGBoost forecast points, anomaly records, citations
├── components/
│   ├── Header.js           # Top header with live dot, theme switch & dev simulation controls
│   ├── TabBar.js           # Bottom tab bar with prominent Assistant center button
│   ├── MetricCard.js       # KPI card with tabular numbers, units, and deviation indicator
│   ├── SparklineChart.js   # 24h interactive actual vs expected SVG line & scrub cursor
│   ├── ForecastChart.js    # Multi-series chart with confidence band polygon & "NOW" pin
│   ├── AnomalyMiniChart.js # Sparkline for anomaly list cards
│   ├── AnomalyCard.js      # Card showing deviation, score bar, and mini-chart
│   ├── AnomalyDetailModal.js # Bottom sheet deep-dive modal
│   ├── SourceCitationModal.js# Bottom sheet source passage quote modal
│   ├── SegmentedControl.js # Filter pill switcher
│   ├── FilterChips.js      # Severity and range filter pills
│   ├── SkeletonLoader.js   # Shimmering skeleton loaders for KPI cards and charts
│   └── SystemBanners.js    # Stale telemetry & offline notification banners
└── screens/
    ├── OverviewScreen.js
    ├── ForecastScreen.js
    ├── AnomaliesScreen.js
    └── AssistantScreen.js
```
