// Helper to get time relative to now for realistic mock previews
const _mockNow = new Date();
const _curHr = _mockNow.getHours();
const _fmtHr = (h) => `${String((h + 24) % 24).padStart(2, '0')}:00`;
const _fmtAlertTime = (minsAgo) => {
  const d = new Date(_mockNow.getTime() - minsAgo * 60000);
  return `${d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })} Today`;
};
const _fmtDateOffset = (days) => {
  const d = new Date(_mockNow.getTime() + days * 86400000);
  return d.toLocaleDateString([], { day: 'numeric', month: 'short' });
};

// Mock data for BigBachat Energy Intelligence (standardized in kWh)
export const KPI_DATA = {
  currentDemand: 7.42, // kWh
  expectedDemand: 6.85, // kWh
  deviationPercent: 8.3, // %
  peakDemandToday: 8.11, // kWh
  peakDemandTime: '19:00',
  anomaliesToday: 2,
  lastUpdated: `Updated at ${_mockNow.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`,
  status: 'live', // 'live' | 'stale' | 'offline'
};

// 24-hour actual vs expected demand series for Overview sparkline (kWh)
export const SPARKLINE_24H = [
  { hour: _fmtHr(_curHr - 12), actual: 5.20, expected: 5.15 },
  { hour: _fmtHr(_curHr - 10), actual: 4.95, expected: 4.90 },
  { hour: _fmtHr(_curHr - 8), actual: 4.80, expected: 4.82 },
  { hour: _fmtHr(_curHr - 6), actual: 5.40, expected: 5.35 },
  { hour: _fmtHr(_curHr - 4), actual: 6.30, expected: 6.20 },
  { hour: _fmtHr(_curHr - 2), actual: 6.72, expected: 6.58 },
  { hour: _fmtHr(_curHr), actual: 7.42, expected: 6.85, isAnomaly: true, isNow: true },
  { hour: _fmtHr(_curHr + 2), actual: 7.65, expected: 7.10 },
  { hour: _fmtHr(_curHr + 4), actual: 8.02, expected: 7.48 },
  { hour: _fmtHr(_curHr + 6), actual: 8.11, expected: 7.55, isAnomaly: true },
  { hour: _fmtHr(_curHr + 8), actual: 7.89, expected: 7.40 },
  { hour: _fmtHr(_curHr + 10), actual: 6.85, expected: 6.70 },
];

export function getSparkline24H() {
  const now = new Date();
  const curH = now.getHours();
  return [
    { hour: _fmtHr(curH - 12), actual: 5.20, expected: 5.15 },
    { hour: _fmtHr(curH - 10), actual: 4.95, expected: 4.90 },
    { hour: _fmtHr(curH - 8), actual: 4.80, expected: 4.82 },
    { hour: _fmtHr(curH - 6), actual: 5.40, expected: 5.35 },
    { hour: _fmtHr(curH - 4), actual: 6.30, expected: 6.20 },
    { hour: _fmtHr(curH - 2), actual: 6.72, expected: 6.58 },
    { hour: _fmtHr(curH), actual: 7.42, expected: 6.85, isAnomaly: true, isNow: true },
    { hour: _fmtHr(curH + 2), actual: 7.65, expected: 7.10 },
    { hour: _fmtHr(curH + 4), actual: 8.02, expected: 7.48 },
    { hour: _fmtHr(curH + 6), actual: 8.11, expected: 7.55, isAnomaly: true },
    { hour: _fmtHr(curH + 8), actual: 7.89, expected: 7.40 },
    { hour: _fmtHr(curH + 10), actual: 6.85, expected: 6.70 },
  ];
}

// Recent alerts for Overview screen (everyday language promoting economics & sustainability)
export const RECENT_ALERTS = [
  {
    id: 'alt-1',
    time: _fmtAlertTime(12),
    date: 'Today',
    description: '⚠️ High Power Surge (+8.3%): Power use spiked above normal, raising bill costs and straining the green energy supply',
    severity: 'High',
    anomalyId: 'anom-1',
  },
  {
    id: 'alt-2',
    time: _fmtAlertTime(35),
    date: 'Today',
    description: '⚡ Expensive Peak Rush (+0.56 kWh): Evening power use rose sharply. Shifting heavy appliances now protects your budget and cuts grid emissions',
    severity: 'High',
    anomalyId: 'anom-2',
  },
  {
    id: 'alt-3',
    time: 'Yesterday 15:15',
    date: 'Yesterday',
    description: '🌡️ AC Cooling Jump (+4.0%): Afternoon heat caused higher AC power draw. Setting thermostats to 24°C saves money and stays comfortable',
    severity: 'Medium',
    anomalyId: 'anom-3',
  },
];

// Forecast datasets (kWh)
export const FORECAST_DATA = {
  '24h': {
    summary: {
      peakTime: _fmtHr(_curHr + 8),
      peakMW: 8.45,
      averageMW: 7.12,
      changePercent: 3.4,
    },
    points: [
      // Historical segment leading to NOW
      { time: _fmtHr(_curHr - 6), actual: 6.30, expected: 6.20, isHistory: true },
      { time: _fmtHr(_curHr - 4), actual: 6.72, expected: 6.58, isHistory: true },
      { time: _fmtHr(_curHr - 2), actual: 6.98, expected: 6.75, isHistory: true },
      { time: _fmtHr(_curHr), actual: 7.42, expected: 6.85, isHistory: true, isNow: true },
      // Forecast segment
      { time: _fmtHr(_curHr + 2), forecast: 7.48, upper: 7.72, lower: 7.24 },
      { time: _fmtHr(_curHr + 4), forecast: 7.95, upper: 8.25, lower: 7.65 },
      { time: _fmtHr(_curHr + 6), forecast: 8.38, upper: 8.71, lower: 8.05 },
      { time: _fmtHr(_curHr + 8), forecast: 8.45, upper: 8.82, lower: 8.08 }, // peak
      { time: _fmtHr(_curHr + 10), forecast: 7.92, upper: 8.28, lower: 7.56 },
      { time: _fmtHr(_curHr + 12), forecast: 6.54, upper: 6.89, lower: 6.19 },
      { time: _fmtHr(_curHr + 14), forecast: 5.32, upper: 5.65, lower: 4.99 },
      { time: _fmtHr(_curHr + 16), forecast: 4.95, upper: 5.26, lower: 4.64 },
      { time: _fmtHr(_curHr + 18), forecast: 5.62, upper: 5.98, lower: 5.26 },
      { time: _fmtHr(_curHr + 20), forecast: 6.78, upper: 7.18, lower: 6.38 },
      { time: _fmtHr(_curHr + 22), forecast: 7.19, upper: 7.61, lower: 6.77 },
      { time: _fmtHr(_curHr + 24), forecast: 7.35, upper: 7.80, lower: 6.90 },
    ],
  },
  '48h': {
    summary: {
      peakTime: 'Tomorrow 20:30',
      peakMW: 8.59,
      averageMW: 7.08,
      changePercent: 4.1,
    },
    points: [
      { time: `Day 1 ${_fmtHr(_curHr)}`, actual: 7.42, expected: 6.85, isHistory: true, isNow: true },
      { time: 'Day 1 20:00', forecast: 8.38, upper: 8.72, lower: 8.04 },
      { time: 'Day 2 02:00', forecast: 5.30, upper: 5.69, lower: 4.91 },
      { time: 'Day 2 08:00', forecast: 6.75, upper: 7.21, lower: 6.29 },
      { time: 'Day 2 14:00', forecast: 7.32, upper: 7.85, lower: 6.79 },
      { time: 'Day 2 20:30', forecast: 8.59, upper: 9.15, lower: 8.03 },
      { time: 'Day 3 02:00', forecast: 5.28, upper: 5.82, lower: 4.74 },
      { time: 'Day 3 08:00', forecast: 6.81, upper: 7.43, lower: 6.19 },
      { time: 'Day 3 14:00', forecast: 7.25, upper: 7.92, lower: 6.58 },
    ],
  },
  '7d': {
    summary: {
      peakTime: `${_fmtDateOffset(3)} 19:30`,
      peakMW: 8.75,
      averageMW: 6.99,
      changePercent: 2.8,
    },
    points: [
      { time: `${_fmtDateOffset(0)}`, actual: 7.42, expected: 6.85, isHistory: true, isNow: true },
      { time: _fmtDateOffset(1), forecast: 7.60, upper: 8.10, lower: 7.10 },
      { time: _fmtDateOffset(2), forecast: 7.82, upper: 8.40, lower: 7.24 },
      { time: _fmtDateOffset(3), forecast: 8.25, upper: 8.90, lower: 7.60 },
      { time: _fmtDateOffset(4), forecast: 7.91, upper: 8.60, lower: 7.22 },
      { time: _fmtDateOffset(5), forecast: 7.42, upper: 8.15, lower: 6.69 },
      { time: _fmtDateOffset(6), forecast: 6.98, upper: 7.78, lower: 6.18 },
      { time: _fmtDateOffset(7), forecast: 7.25, upper: 8.12, lower: 6.38 },
    ],
  },
};

// Model metadata (user-friendly language)
export const MODEL_INFO = {
  name: 'BigBachat Smart Savings AI',
  type: 'Weather-Smart & Eco-Aware Demand Predictor',
  lastTrained: 'Today, 04:00 AM UTC',
  mae: '±1.6% Typical Margin',
  rmse: 'High Precision',
  mape: '97.9% Reliable',
  baselineComparison: '34.6% more accurate than basic estimates — helping you avoid peak surcharges',
};

// Anomaly items (energy spikes & waste events in kWh)
export const ANOMALIES_LIST = [
  {
    id: 'anom-1',
    date: '20 Sep',
    time: '14:30',
    fullTimestamp: '20 Sep 2026, 14:30',
    actualDemand: 7.42,
    expectedDemand: 6.85,
    deviationPercent: 8.3,
    severity: 'High',
    score: 0.88,
    reviewed: false,
    dayOfWeek: 'Sunday',
    rollingMean: 6.82,
    rollingStd: 0.14,
    zScore: 4.28,
    trend: [6.65, 6.72, 6.80, 6.85, 7.42, 7.35, 7.20],
    expectedTrend: [6.62, 6.68, 6.75, 6.85, 6.88, 6.92, 6.95],
    explanationQuery: 'Why did power use spike today at 14:30, and how can we save money on our electricity bill?',
  },
  {
    id: 'anom-2',
    date: '20 Sep',
    time: '18:45',
    fullTimestamp: '20 Sep 2026, 18:45',
    actualDemand: 8.11,
    expectedDemand: 7.55,
    deviationPercent: 7.4,
    severity: 'High',
    score: 0.82,
    reviewed: false,
    dayOfWeek: 'Sunday',
    rollingMean: 7.49,
    rollingStd: 0.15,
    zScore: 4.13,
    trend: [7.20, 7.38, 7.55, 7.70, 8.11, 7.98, 7.82],
    expectedTrend: [7.18, 7.32, 7.45, 7.55, 7.60, 7.64, 7.60],
    explanationQuery: 'Explain the expensive evening power surge at 18:45 and what simple eco-habits lower costs.',
  },
  {
    id: 'anom-3',
    date: '19 Sep',
    time: '15:15',
    fullTimestamp: '19 Sep 2026, 15:15',
    actualDemand: 7.05,
    expectedDemand: 6.78,
    deviationPercent: 4.0,
    severity: 'Medium',
    score: 0.54,
    reviewed: true,
    dayOfWeek: 'Saturday',
    rollingMean: 6.75,
    rollingStd: 0.13,
    zScore: 2.31,
    trend: [6.50, 6.62, 6.70, 6.78, 7.05, 6.98, 6.85],
    expectedTrend: [6.49, 6.60, 6.69, 6.78, 6.82, 6.80, 6.76],
    explanationQuery: 'What caused the power jump on 19 Sep, and what simple steps can save energy?',
  },
  {
    id: 'anom-4',
    date: '19 Sep',
    time: '11:00',
    fullTimestamp: '19 Sep 2026, 11:00',
    actualDemand: 6.81,
    expectedDemand: 6.75,
    deviationPercent: 0.9,
    severity: 'Low',
    score: 0.12,
    reviewed: true,
    dayOfWeek: 'Saturday',
    rollingMean: 6.74,
    rollingStd: 0.12,
    zScore: 0.58,
    trend: [6.52, 6.61, 6.70, 6.75, 6.81, 6.78, 6.74],
    expectedTrend: [6.51, 6.60, 6.69, 6.75, 6.77, 6.76, 6.73],
    explanationQuery: 'How steady and energy-efficient was power consumption on 19 Sep at 11:00?',
  },
];

// Document sources cited by Energy Assistant
export const DOCUMENT_SOURCES = {
  'src-1': {
    id: 'src-1',
    title: 'Energy Report 2025',
    page: 17,
    section: 'Section 4.2: Urban Heat Island & Industrial Load Shifts',
    excerpt:
      'Industrial load shedding protocols were deferred between 14:00 and 16:00 during scheduled heatwave contingencies, inducing an unmodeled +500 to +600 MW surge across commercial sub-feeders. Cooling equipment thermal saturation compounded the ramp gradient by 12% across Northern zones.',
    publishedDate: 'January 2025',
    author: 'State Electricity Regulatory Commission',
    docType: 'Official Annual Operations Audit',
  },
  'src-2': {
    id: 'src-2',
    title: 'Grid Operations Guideline',
    page: 4,
    section: 'Section 2.4: Peak Shaving & Spinning Reserve Protocols',
    excerpt:
      'When system demand exceeds 105% of the day-ahead forecasted baseline, peaker units 3 and 4 at the Western Substation automatically switch to primary ramp status within 15 minutes. Dispatchers must initiate demand-response incentives for eligible industrial subscribers.',
    publishedDate: 'November 2024',
    author: 'National Load Despatch Centre (NLDC)',
    docType: 'Standard Operating Procedures',
  },
  'src-3': {
    id: 'src-3',
    title: 'Tariff Schedule FY25',
    page: 29,
    section: 'Clause 7.1: Time-of-Day (ToD) Surcharge Matrix',
    excerpt:
      'High-tension commercial consumers are subjected to dynamic peak-hour surcharges (+25% base rate) between 18:00 and 22:00 to disincentivize non-essential load. Compliance audits monitor deviations beyond contractual maximum demand thresholds.',
    publishedDate: 'March 2025',
    author: 'Electricity Distribution Company',
    docType: 'Regulatory Tariff Filing',
  },
  'src-4': {
    id: 'src-4',
    title: 'Smart Meter Telemetry & Power Quality Code',
    page: 12,
    section: 'Section 5.3: Voltage Sag/Swell & Power Factor Compliance',
    excerpt:
      'Grid nominal single-phase voltage is 230V ± 6% (safe operational band 216.2V to 243.8V). Operational power factor must remain above 0.90 lag; falling below 0.85 incurs utility reactive penalty surcharges. Persistent 0 kWh with active bus voltage indicates potential phase tampering, meter bypass, or localized circuit isolation.',
    publishedDate: 'February 2025',
    author: 'Central Electricity Authority (CEA)',
    docType: 'Technical Code & Compliance Manual',
  },
  'src-5': {
    id: 'src-5',
    title: 'Renewable Integration & BESS Dispatch Framework',
    page: 38,
    section: 'Section 3.1: Evening Ramp Smoothing & BESS Dispatch',
    excerpt:
      'Rapid solar photovoltaic generation drop-off between 17:30 and 19:30 (duck curve transition) creates steep net-load ramps up to 450 MW/hour. Utility-scale Battery Energy Storage Systems (BESS) must discharge at a minimum 0.8C rate during this ramp window to maintain grid frequency at 50.00 Hz (±0.05 Hz) and suppress frequency excursions.',
    publishedDate: 'December 2024',
    author: 'Grid Controller of India (POSOCO)',
    docType: 'Grid Integration Study',
  },
};

// Initial chat conversation history (relatable everyday tone emphasizing BigBachat savings & sustainability)
export const INITIAL_CHAT_MESSAGES = [
  {
    id: 'msg-1',
    sender: 'user',
    text: 'Why was electricity demand so high today, and how can I save on my bill?',
    timestamp: '14:32',
  },
  {
    id: 'msg-2',
    sender: 'assistant',
    text:
      'Today at 14:30, household power use surged to **7.42 kWh** — that is **+8.3% (+0.57 kWh)** above our normal eco-target.\n\n' +
      '**🔍 Why did this happen?**\n' +
      'Unusually hot weather caused air conditioners across homes and shops to run at maximum power simultaneously, causing a heavy surge in energy draw.\n\n' +
      '**💰 How to cut your electricity bill (BigBachat Tips):**\n' +
      '• **Avoid Peak Hours (6 PM – 10 PM):** Electricity rates are up to **25% higher** during the evening rush. Delay running your washing machine, water pump, or dishwasher until after 10 PM to protect your budget.\n' +
      '• **Optimal AC Setting (24°C):** Keeping cooling at 24°C instead of 18°C cuts AC power usage by nearly 24% while staying comfortably cool.\n\n' +
      '**🌱 Why this helps our planet:**\n' +
      'When power surges during peak hours, utilities are forced to turn on dirty, high-emission fossil fuel backup generators. By smoothing your power use, you directly reduce neighborhood carbon emissions!',
    timestamp: '14:32',
    liveContext: {
      currentDemand: '7.42 kWh',
      expectedDemand: '6.85 kWh',
      deviation: '+8.3%',
    },
    sources: ['src-1', 'src-2', 'src-3'],
  },
];
