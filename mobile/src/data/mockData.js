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

// Mock data for BigBachat Energy Intelligence
export const KPI_DATA = {
  currentDemand: 7420, // MW
  expectedDemand: 6850, // MW
  deviationPercent: 8.3, // %
  peakDemandToday: 8110, // MW
  peakDemandTime: '19:00',
  anomaliesToday: 2,
  lastUpdated: `Updated at ${_mockNow.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`,
  status: 'live', // 'live' | 'stale' | 'offline'
};

// 24-hour actual vs expected demand series for Overview sparkline
export const SPARKLINE_24H = [
  { hour: _fmtHr(_curHr - 12), actual: 5200, expected: 5150 },
  { hour: _fmtHr(_curHr - 10), actual: 4950, expected: 4900 },
  { hour: _fmtHr(_curHr - 8), actual: 4800, expected: 4820 },
  { hour: _fmtHr(_curHr - 6), actual: 5400, expected: 5350 },
  { hour: _fmtHr(_curHr - 4), actual: 6300, expected: 6200 },
  { hour: _fmtHr(_curHr - 2), actual: 6720, expected: 6580 },
  { hour: _fmtHr(_curHr), actual: 7420, expected: 6850, isAnomaly: true, isNow: true },
  { hour: _fmtHr(_curHr + 2), actual: 7650, expected: 7100 },
  { hour: _fmtHr(_curHr + 4), actual: 8020, expected: 7480 },
  { hour: _fmtHr(_curHr + 6), actual: 8110, expected: 7550, isAnomaly: true },
  { hour: _fmtHr(_curHr + 8), actual: 7890, expected: 7400 },
  { hour: _fmtHr(_curHr + 10), actual: 6850, expected: 6700 },
];

export function getSparkline24H() {
  const now = new Date();
  const curH = now.getHours();
  return [
    { hour: _fmtHr(curH - 12), actual: 5200, expected: 5150 },
    { hour: _fmtHr(curH - 10), actual: 4950, expected: 4900 },
    { hour: _fmtHr(curH - 8), actual: 4800, expected: 4820 },
    { hour: _fmtHr(curH - 6), actual: 5400, expected: 5350 },
    { hour: _fmtHr(curH - 4), actual: 6300, expected: 6200 },
    { hour: _fmtHr(curH - 2), actual: 6720, expected: 6580 },
    { hour: _fmtHr(curH), actual: 7420, expected: 6850, isAnomaly: true, isNow: true },
    { hour: _fmtHr(curH + 2), actual: 7650, expected: 7100 },
    { hour: _fmtHr(curH + 4), actual: 8020, expected: 7480 },
    { hour: _fmtHr(curH + 6), actual: 8110, expected: 7550, isAnomaly: true },
    { hour: _fmtHr(curH + 8), actual: 7890, expected: 7400 },
    { hour: _fmtHr(curH + 10), actual: 6850, expected: 6700 },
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
    description: '⚡ Expensive Peak Rush (+560 MW): Evening power use rose sharply. Shifting heavy appliances now protects your budget and cuts grid emissions',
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

// Forecast datasets
export const FORECAST_DATA = {
  '24h': {
    summary: {
      peakTime: _fmtHr(_curHr + 8),
      peakMW: 8450,
      averageMW: 7120,
      changePercent: 3.4,
    },
    points: [
      // Historical segment leading to NOW
      { time: _fmtHr(_curHr - 6), actual: 6300, expected: 6200, isHistory: true },
      { time: _fmtHr(_curHr - 4), actual: 6720, expected: 6580, isHistory: true },
      { time: _fmtHr(_curHr - 2), actual: 6980, expected: 6750, isHistory: true },
      { time: _fmtHr(_curHr), actual: 7420, expected: 6850, isHistory: true, isNow: true },
      // Forecast segment
      { time: _fmtHr(_curHr + 2), forecast: 7480, upper: 7720, lower: 7240 },
      { time: _fmtHr(_curHr + 4), forecast: 7950, upper: 8250, lower: 7650 },
      { time: _fmtHr(_curHr + 6), forecast: 8380, upper: 8710, lower: 8050 },
      { time: _fmtHr(_curHr + 8), forecast: 8450, upper: 8820, lower: 8080 }, // peak
      { time: _fmtHr(_curHr + 10), forecast: 7920, upper: 8280, lower: 7560 },
      { time: _fmtHr(_curHr + 12), forecast: 6540, upper: 6890, lower: 6190 },
      { time: _fmtHr(_curHr + 14), forecast: 5320, upper: 5650, lower: 4990 },
      { time: _fmtHr(_curHr + 16), forecast: 4950, upper: 5260, lower: 4640 },
      { time: _fmtHr(_curHr + 18), forecast: 5620, upper: 5980, lower: 5260 },
      { time: _fmtHr(_curHr + 20), forecast: 6780, upper: 7180, lower: 6380 },
      { time: _fmtHr(_curHr + 22), forecast: 7190, upper: 7610, lower: 6770 },
      { time: _fmtHr(_curHr + 24), forecast: 7350, upper: 7800, lower: 6900 },
    ],
  },
  '48h': {
    summary: {
      peakTime: 'Tomorrow 20:30',
      peakMW: 8590,
      averageMW: 7080,
      changePercent: 4.1,
    },
    points: [
      { time: `Day 1 ${_fmtHr(_curHr)}`, actual: 7420, expected: 6850, isHistory: true, isNow: true },
      { time: 'Day 1 20:00', forecast: 8380, upper: 8720, lower: 8040 },
      { time: 'Day 2 02:00', forecast: 5300, upper: 5690, lower: 4910 },
      { time: 'Day 2 08:00', forecast: 6750, upper: 7210, lower: 6290 },
      { time: 'Day 2 14:00', forecast: 7320, upper: 7850, lower: 6790 },
      { time: 'Day 2 20:30', forecast: 8590, upper: 9150, lower: 8030 },
      { time: 'Day 3 02:00', forecast: 5280, upper: 5820, lower: 4740 },
      { time: 'Day 3 08:00', forecast: 6810, upper: 7430, lower: 6190 },
      { time: 'Day 3 14:00', forecast: 7250, upper: 7920, lower: 6580 },
    ],
  },
  '7d': {
    summary: {
      peakTime: `${_fmtDateOffset(3)} 19:30`,
      peakMW: 8750,
      averageMW: 6990,
      changePercent: 2.8,
    },
    points: [
      { time: `${_fmtDateOffset(0)}`, actual: 7420, expected: 6850, isHistory: true, isNow: true },
      { time: _fmtDateOffset(1), forecast: 7600, upper: 8100, lower: 7100 },
      { time: _fmtDateOffset(2), forecast: 7820, upper: 8400, lower: 7240 },
      { time: _fmtDateOffset(3), forecast: 8250, upper: 8900, lower: 7600 },
      { time: _fmtDateOffset(4), forecast: 7910, upper: 8600, lower: 7220 },
      { time: _fmtDateOffset(5), forecast: 7420, upper: 8150, lower: 6690 },
      { time: _fmtDateOffset(6), forecast: 6980, upper: 7780, lower: 6180 },
      { time: _fmtDateOffset(7), forecast: 7250, upper: 8120, lower: 6380 },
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

// Anomaly items (energy spikes & waste events)
export const ANOMALIES_LIST = [
  {
    id: 'anom-1',
    date: '20 Sep',
    time: '14:30',
    fullTimestamp: '20 Sep 2026, 14:30',
    actualDemand: 7420,
    expectedDemand: 6850,
    deviationPercent: 8.3,
    severity: 'High',
    score: 0.88,
    reviewed: false,
    dayOfWeek: 'Sunday',
    rollingMean: 6820,
    rollingStd: 140,
    zScore: 4.28,
    trend: [6650, 6720, 6800, 6850, 7420, 7350, 7200],
    expectedTrend: [6620, 6680, 6750, 6850, 6880, 6920, 6950],
    explanationQuery: 'Why did power use spike today at 14:30, and how can we save money on our electricity bill?',
  },
  {
    id: 'anom-2',
    date: '20 Sep',
    time: '18:45',
    fullTimestamp: '20 Sep 2026, 18:45',
    actualDemand: 8110,
    expectedDemand: 7550,
    deviationPercent: 7.4,
    severity: 'High',
    score: 0.82,
    reviewed: false,
    dayOfWeek: 'Sunday',
    rollingMean: 7490,
    rollingStd: 150,
    zScore: 4.13,
    trend: [7200, 7380, 7550, 7700, 8110, 7980, 7820],
    expectedTrend: [7180, 7320, 7450, 7550, 7600, 7640, 7600],
    explanationQuery: 'Explain the expensive evening power surge at 18:45 and what simple eco-habits lower costs.',
  },
  {
    id: 'anom-3',
    date: '19 Sep',
    time: '15:15',
    fullTimestamp: '19 Sep 2026, 15:15',
    actualDemand: 7050,
    expectedDemand: 6780,
    deviationPercent: 4.0,
    severity: 'Medium',
    score: 0.54,
    reviewed: true,
    dayOfWeek: 'Saturday',
    rollingMean: 6750,
    rollingStd: 130,
    zScore: 2.31,
    trend: [6500, 6620, 6700, 6780, 7050, 6980, 6850],
    expectedTrend: [6490, 6600, 6690, 6780, 6820, 6800, 6760],
    explanationQuery: 'What caused the power jump on 19 Sep, and what simple steps can save energy?',
  },
  {
    id: 'anom-4',
    date: '19 Sep',
    time: '11:00',
    fullTimestamp: '19 Sep 2026, 11:00',
    actualDemand: 6810,
    expectedDemand: 6750,
    deviationPercent: 0.9,
    severity: 'Low',
    score: 0.12,
    reviewed: true,
    dayOfWeek: 'Saturday',
    rollingMean: 6740,
    rollingStd: 120,
    zScore: 0.58,
    trend: [6520, 6610, 6700, 6750, 6810, 6780, 6740],
    expectedTrend: [6510, 6600, 6690, 6750, 6770, 6760, 6730],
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
      'Today at 14:30, community power use surged to **7,420 MW** — that is **+8.3% (+570 MW)** above our normal eco-target.\n\n' +
      '**🔍 Why did this happen?**\n' +
      'Unusually hot weather caused air conditioners across homes and shops to run at maximum power simultaneously, causing a heavy surge in energy draw.\n\n' +
      '**💰 How to cut your electricity bill (BigBachat Tips):**\n' +
      '• **Avoid Peak Hours (6 PM – 10 PM):** Electricity rates are up to **25% higher** during the evening rush. Delay running your washing machine, water pump, or dishwasher until after 10 PM to protect your budget.\n' +
      '• **Optimal AC Setting (24°C):** Keeping cooling at 24°C instead of 18°C cuts AC power usage by nearly 24% while staying comfortably cool.\n\n' +
      '**🌱 Why this helps our planet:**\n' +
      'When power surges during peak hours, utilities are forced to turn on dirty, high-emission fossil fuel backup generators. By smoothing your power use, you directly reduce neighborhood carbon emissions!',
    timestamp: '14:32',
    liveContext: {
      currentDemand: '7,420 MW',
      expectedDemand: '6,850 MW',
      deviation: '+8.3%',
    },
    sources: ['src-1', 'src-2', 'src-3'],
  },
];
