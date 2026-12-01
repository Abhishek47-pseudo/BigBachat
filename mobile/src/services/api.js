import { Platform } from 'react-native';
import { toKwh } from '../utils/units';

// Default backend URL:
// 1. Process environment override (EXPO_PUBLIC_API_URL)
// 2. On Web (production / reverse-proxy): '/api'
// 3. On Android Emulator: 'http://10.0.2.2:3000/api'
// 4. On iOS Simulator / Desktop: 'http://localhost:3000/api'
export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_URL ||
  (Platform.OS === 'web'
    ? '/api'
    : Platform.OS === 'android'
    ? 'http://10.0.2.2:3000/api'
    : 'http://localhost:3000/api');

/**
 * Send chat message to Groq-powered FastAPI backend
 */
export async function sendChatMessage(message, options = {}) {
  const { meterId, context, history } = options;
  try {
    const res = await fetch(`${API_BASE_URL}/chat`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        message,
        meterId,
        context,
        history,
      }),
    });

    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`Server returned ${res.status}: ${errText}`);
    }

    const data = await res.json();
    return {
      text: data.text || data.reply,
      reply: data.reply || data.text,
      intent: data.intent || 'general',
      sources: data.sources || [],
      citations: data.citations || [],
      telemetry: data.telemetry || null,
      liveContext: data.liveContext || null,
      isInsufficient: data.isInsufficient || false,
      requiresContext: data.requiresContext || false,
      missingContextFields: data.missingContextFields || [],
      suggestedFollowUps: data.suggestedFollowUps || [],
      modelUsed: data.modelUsed,
      requestId: data.requestId,
    };
  } catch (err) {
    console.warn('[API] sendChatMessage failed, falling back to local reasoning:', err);
    throw err;
  }
}

/**
 * Request AI Root Cause Analysis (RCA) on an anomaly
 */
export async function explainAnomalyWithAI(anomalyData) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/explain-anomaly`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(anomalyData),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] explainAnomaly failed:', err);
    throw err;
  }
}

/**
 * Request predictive AI insights on demand forecast
 */
export async function getForecastInsightsAI(range = '24h', summary = null) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/forecast-insights`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ range, summary }),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getForecastInsightsAI failed:', err);
    throw err;
  }
}

/**
 * Request smart meter power quality and tamper diagnostic
 */
export async function getMeterDiagnostic(meterId) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/meter-diagnostic/${meterId}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({}),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getMeterDiagnostic failed:', err);
    throw err;
  }
}

/**
 * Check AI engine health and active Groq model
 */
export async function getAIHealth() {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/health`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    return { status: 'OFFLINE', groqConfigured: false };
  }
}

/**
 * Fetch dynamic demand forecast from XGBoost engine
 */
export async function getDemandForecast(range = '24h') {
  try {
    const res = await fetch(`${API_BASE_URL}/demand/forecast?range=${range}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    const data = await res.json();
    if (data?.summary) {
      data.summary = {
        ...data.summary,
        peakKwh: toKwh(data.summary.peakKwh ?? data.summary.peakMW, 'auto'),
        averageKwh: toKwh(data.summary.averageKwh ?? data.summary.averageMW, 'auto'),
        peakMW: toKwh(data.summary.peakMW ?? data.summary.peakKwh, 'auto'),
        averageMW: toKwh(data.summary.averageMW ?? data.summary.averageKwh, 'auto'),
      };
    }
    if (Array.isArray(data?.points)) {
      data.points = data.points.map(pt => ({
        ...pt,
        actual: pt.actual !== undefined ? toKwh(pt.actual, 'auto') : undefined,
        expected: pt.expected !== undefined ? toKwh(pt.expected, 'auto') : undefined,
        forecast: pt.forecast !== undefined ? toKwh(pt.forecast, 'auto') : undefined,
        upper: pt.upper !== undefined ? toKwh(pt.upper, 'auto') : undefined,
        lower: pt.lower !== undefined ? toKwh(pt.lower, 'auto') : undefined,
      }));
    }
    return data;
  } catch (err) {
    console.warn('[API] getDemandForecast failed:', err);
    throw err;
  }
}

/**
 * Fetch model evaluation benchmark metrics
 */
export async function getForecastingMetrics() {
  try {
    const res = await fetch(`${API_BASE_URL}/demand/metrics`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getForecastingMetrics failed:', err);
    throw err;
  }
}

/**
 * Fetch operational grid KPIs and model evaluation from backend
 */
export async function getGridMetrics() {
  try {
    const res = await fetch(`${API_BASE_URL}/metrics`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    const data = await res.json();
    return {
      ...data,
      currentDemand: toKwh(data.currentDemand, 'auto'),
      expectedDemand: toKwh(data.expectedDemand, 'auto'),
      peakDemandToday: toKwh(data.peakDemandToday, 'auto'),
    };
  } catch (err) {
    console.warn('[API] getGridMetrics failed:', err);
    throw err;
  }
}

/**
 * Fetch 24-hour historical demand sparkline points (normalized to kWh)
 */
export async function getDemandHistory() {
  try {
    const res = await fetch(`${API_BASE_URL}/demand/history`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    const data = await res.json();
    return (data.points || []).map(pt => ({
      ...pt,
      actual: toKwh(pt.actual, 'auto'),
      expected: toKwh(pt.expected, 'auto'),
    }));
  } catch (err) {
    console.warn('[API] getDemandHistory failed:', err);
    throw err;
  }
}

/**
 * Fetch detected anomalies with Z-scores and deviations (normalized to kWh)
 */
export async function getAnomalies(limit = 50) {
  try {
    const res = await fetch(`${API_BASE_URL}/anomalies?limit=${limit}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    const items = await res.json();
    if (!Array.isArray(items)) return items;
    return items.map(a => ({
      ...a,
      actualDemand: toKwh(a.actualDemand, 'auto'),
      expectedDemand: toKwh(a.expectedDemand, 'auto'),
      rollingMean: toKwh(a.rollingMean, 'auto'),
      rollingStd: toKwh(a.rollingStd, 'auto'),
      trend: Array.isArray(a.trend) ? a.trend.map(v => toKwh(v, 'auto')) : a.trend,
      expectedTrend: Array.isArray(a.expectedTrend) ? a.expectedTrend.map(v => toKwh(v, 'auto')) : a.expectedTrend,
    }));
  } catch (err) {
    console.warn('[API] getAnomalies failed:', err);
    throw err;
  }
}

/**
 * Fetch recent meter alerts
 */
export async function getAlerts() {
  try {
    const res = await fetch(`${API_BASE_URL}/alerts`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getAlerts failed:', err);
    throw err;
  }
}

/**
 * Fetch registered smart meters
 */
export async function getMeters() {
  try {
    const res = await fetch(`${API_BASE_URL}/meters`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getMeters failed:', err);
    throw err;
  }
}

/**
 * Fetch Multi-Agent Registry of active autonomous specialists
 */
export async function getAgentsRegistry() {
  try {
    const res = await fetch(`${API_BASE_URL}/agents/registry`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getAgentsRegistry failed:', err);
    return {
      status: 'LOCAL',
      total_agents: 4,
      agents: [
        { agent_id: 'agent_dispatcher', name: 'Grid Dispatcher', role: 'Operational Dispatch', icon: 'flash-outline' },
        { agent_id: 'agent_tamper', name: 'Revenue & Tamper Investigator', role: 'Meter Forensics', icon: 'shield-checkmark-outline' },
        { agent_id: 'agent_economist', name: 'Regulatory Economist', role: 'Tariff & DSM Compliance', icon: 'cash-outline' },
        { agent_id: 'agent_forecaster', name: 'Forecasting Analyst', role: 'Quantile ML Specialist', icon: 'trending-up-outline' },
      ],
    };
  }
}

/**
 * Send query to Multi-Agent Collaborative System
 */
export async function sendMultiAgentChatMessage(message, options = {}) {
  const { mode = 'auto', meterId, context, history } = options;
  try {
    const res = await fetch(`${API_BASE_URL}/agents/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, mode, meterId, context, history }),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] sendMultiAgentChatMessage failed:', err);
    throw err;
  }
}

/**
 * Request Multi-Agent Collaborative Root Cause Analysis on an anomaly
 */
export async function explainAnomalyWithMultiAgent(anomalyData) {
  try {
    const res = await fetch(`${API_BASE_URL}/agents/collaborative-rca`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(anomalyData),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] explainAnomalyWithMultiAgent failed:', err);
    throw err;
  }
}

/**
 * Request Multi-Agent Consensus Forecast Review
 */
export async function getForecastConsensusWithMultiAgent(forecastSummary) {
  try {
    const res = await fetch(`${API_BASE_URL}/agents/forecast-consensus`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(forecastSummary),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getForecastConsensusWithMultiAgent failed:', err);
    throw err;
  }
}

/**
 * Fetch Bachat Engine Live Bill Estimate & Tariff Slab Tracking (Module 1)
 */
export async function getBillingEstimate(meterId = 'MTR-001', budgetCap = 2500) {
  try {
    const res = await fetch(`${API_BASE_URL}/billing/estimate?meter_id=${meterId}&budget_cap=${budgetCap}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getBillingEstimate failed, using offline Bachat Engine fallback:', err);
    return {
      meterId,
      billingCycleDays: 30,
      daysElapsed: 19,
      daysRemaining: 11,
      mtdKwh: 142.5,
      dailyRunRateKwh: 7.5,
      mtdBill: 1184.5,
      projectedMonthKwh: 225.0,
      projectedMonthBill: 2012.0,
      previousMonthKwh: 285.0,
      previousMonthBill: 2432.0,
      billDeltaRs: -420.0,
      billDeltaPercent: -17.3,
      trendDirection: 'lower',
      trendStatement: 'Trending ₹420 lower than last month (-17.3%)',
      currentActiveSlab: 2,
      currentSlabName: 'Slab 2 (Standard Domestic)',
      currentRatePerKwh: 5.80,
      unitsRemainingInSlab: 75.0,
      nextSlabRate: 7.90,
      slabWarning: '75 kWh remaining in Slab 2 before rate increases to ₹7.90/unit',
      approachingSlab: false,
      slabsBreakdown: [
        {
          slabNumber: 1,
          label: 'Lifeline Subsidized',
          range: '0 – 100 kWh',
          ratePerKwh: 3.50,
          consumedKwh: 100.0,
          capacityKwh: 100.0,
          cost: 350.0,
          isFilled: true,
          percentFilled: 100.0,
        },
        {
          slabNumber: 2,
          label: 'Standard Domestic',
          range: '101 – 300 kWh',
          ratePerKwh: 5.80,
          consumedKwh: 125.0,
          capacityKwh: 200.0,
          cost: 725.0,
          isFilled: false,
          percentFilled: 62.5,
        },
        {
          slabNumber: 3,
          label: 'Peak Tier',
          range: '301+ kWh',
          ratePerKwh: 7.90,
          consumedKwh: 0.0,
          capacityKwh: null,
          cost: 0.0,
          isFilled: false,
          percentFilled: 0.0,
        },
      ],
      progressiveCostDetails: {
        energyCharges: 1075.0,
        fixedCharges: 110.0,
        fuelAdjustmentCharges: 85.5,
        electricityDuty: 59.25,
        totalBill: 2012.0,
      },
      todAnalysis: {
        peakWindow: '18:00 – 22:00',
        peakSurchargePercent: 25,
        estimatedPeakKwh: 60.8,
        projectedPeakSurchargeRs: 195.0,
        totalShiftingPotentialRs: 380.0,
        applianceRecommendations: [
          {
            id: 'washing_machine',
            name: 'Washing Machine',
            icon: 'water-outline',
            typical_kwh_per_cycle: 1.2,
            monthly_cycles: 20,
            monthly_saving_rs: 95.0,
            recommended_window: 'Solar Hours (11:00 - 15:00) or Late Night',
          },
          {
            id: 'water_heater',
            name: 'Geyser / Water Heater',
            icon: 'flame-outline',
            typical_kwh_per_cycle: 2.0,
            monthly_cycles: 30,
            monthly_saving_rs: 185.0,
            recommended_window: 'Off-Peak Morning (06:00 - 08:00) or Solar Noon',
          },
          {
            id: 'heavy_iron_dishwasher',
            name: 'Dishwasher & Ironing',
            icon: 'restaurant-outline',
            typical_kwh_per_cycle: 1.5,
            monthly_cycles: 25,
            monthly_saving_rs: 100.0,
            recommended_window: 'Off-Peak Night (>22:00) or Solar Hours',
          },
        ],
        summaryRecommendation: 'Shifting washing machine & water heater outside peak hours saves up to ₹380/month',
      },
      budgetCeiling: {
        budgetCapRs: budgetCap,
        projectedBillRs: 2012.0,
        percentOfBudget: Math.round((2012.0 / budgetCap) * 1000) / 10,
        status: 2012.0 > budgetCap * 1.10 ? 'CRITICAL' : 2012.0 > budgetCap ? 'WARNING' : 'ON_TRACK',
        alertMessage:
          2012.0 <= budgetCap
            ? `✅ Budget On-Track: Projected bill (₹2,012) is well within your ₹${budgetCap.toLocaleString()} monthly target.`
            : `⚠️ Over-Budget Alert: Projected bill (₹2,012) exceeds your ₹${budgetCap.toLocaleString()} budget!`,
        exceedsBy10Percent: 2012.0 > budgetCap * 1.10,
      },
    };
  }
}

/**
 * Simulate tariff adjustment and appliance load shifting (Module 1)
 */
export async function simulateBilling(payload) {
  try {
    const res = await fetch(`${API_BASE_URL}/billing/simulate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] simulateBilling fallback:', err);
    const savingsMap = {
      washing_machine: 95.0,
      water_heater: 185.0,
      heavy_iron_dishwasher: 100.0,
    };
    let applianceSavings = 0;
    (payload.shiftedApplianceIds || []).forEach(id => {
      if (savingsMap[id]) applianceSavings += savingsMap[id];
    });
    const origBill = 2012.0;
    const simBill = Math.max(0, origBill - applianceSavings);
    return {
      originalProjectedBill: origBill,
      simulatedBill: simBill,
      totalSavingsRs: applianceSavings,
      adjustedKwh: payload.currentProjectedKwh || 225.0,
      applianceSavingsRs: applianceSavings,
      budgetCapRs: payload.budgetCap || 2500.0,
      withinBudget: simBill <= (payload.budgetCap || 2500.0),
    };
  }
}

/**
 * Fetch Eco-Gamification & Carbon Offset Dashboard (Module 6)
 */
export async function getEcoGamificationDashboard(meterId = 'MTR-001') {
  try {
    const res = await fetch(`${API_BASE_URL}/gamification/dashboard?meter_id=${meterId}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getEcoGamificationDashboard fallback:', err);
    return {
      meterId,
      timestamp: new Date().toISOString(),
      userProfile: {
        currentStreakDays: 6,
        longestStreakDays: 14,
        totalEcoPoints: 1420,
        currentLevel: 3,
        levelTitle: 'Green Luminary',
        pointsInCurrentLevel: 420,
        nextLevelPoints: 500,
        levelProgressPercent: 84.0,
        unlockedBadgesCount: 4,
        totalBadgesCount: 6,
      },
      streakHistory: [
        { dayIndex: 0, dayName: 'Mon', date: '04 Oct', status: 'completed', co2SavedKg: 2.1, pointsEarned: 50 },
        { dayIndex: 1, dayName: 'Tue', date: '05 Oct', status: 'completed', co2SavedKg: 1.8, pointsEarned: 50 },
        { dayIndex: 2, dayName: 'Wed', date: '06 Oct', status: 'completed', co2SavedKg: 2.4, pointsEarned: 50 },
        { dayIndex: 3, dayName: 'Thu', date: '07 Oct', status: 'completed', co2SavedKg: 1.9, pointsEarned: 50 },
        { dayIndex: 4, dayName: 'Fri', date: '08 Oct', status: 'completed', co2SavedKg: 2.2, pointsEarned: 50 },
        { dayIndex: 5, dayName: 'Sat', date: '09 Oct', status: 'completed', co2SavedKg: 2.5, pointsEarned: 50 },
        { dayIndex: 6, dayName: 'Sun', date: '10 Oct', status: 'active', co2SavedKg: 1.2, pointsEarned: 20 },
      ],
      carbonMetrics: {
        gridEmissionFactorKgPerKwh: 0.82,
        gridAuthority: 'Central Electricity Authority (CEA) Baseline Database',
        consumedKwh: 215.0,
        baselineKwh: 262.5,
        unitsSavedKwh: 47.5,
        percentSaved: 18.1,
        co2EmittedKg: 176.3,
        co2AvoidedKg: 38.95,
        co2AvoidedTonnes: 0.039,
        treesEquivalent: 21.5,
        treesDisplayCount: 4,
        relatableStatement: 'Equivalent to planting 4 mature trees this month',
        evKmEquivalent: 332.5,
        smartphonesCharged: 4750,
        ledHoursEquivalent: 4750,
      },
      badges: [
        {
          id: 'peak_shifter',
          title: 'Peak Shifter',
          emoji: '🏅',
          tier: 'Gold',
          category: 'Load Shifting',
          description: 'Shifted heavy appliances (washing machine, geyser) outside 18:00–22:00 peak hours for 5 consecutive days.',
          criteria: '5 consecutive days without heavy load during peak hours',
          pointsReward: 250,
          unlocked: true,
          progress: 100.0,
          statusText: 'Streak Target Reached (6/5 days)!',
          unlockedAt: 'Yesterday at 20:30',
        },
        {
          id: 'green_champion',
          title: 'Green Champion',
          emoji: '🌟',
          tier: 'Platinum',
          category: 'Eco Budget',
          description: 'Kept monthly consumption below the neighborhood eco-target (< 200 kWh) for an entire billing cycle.',
          criteria: 'Monthly projected consumption < 200 kWh',
          pointsReward: 500,
          unlocked: false,
          progress: 85.0,
          statusText: '15.0 kWh above 200 kWh goal',
          unlockedAt: null,
        },
        {
          id: 'vampire_hunter',
          title: 'Vampire Hunter',
          emoji: '⚡',
          tier: 'Silver',
          category: 'Base Load',
          description: 'Eliminated standby power waste, reducing night-time (02:00–05:00) base load below 150 Watts.',
          criteria: 'Night idle standby load < 150W',
          pointsReward: 150,
          unlocked: true,
          progress: 100.0,
          statusText: 'Baseline 124W (Passed < 150W)',
          unlockedAt: '3 days ago',
        },
        {
          id: 'solar_synchronizer',
          title: 'Solar Synchronizer',
          emoji: '☀️',
          tier: 'Silver',
          category: 'Clean Energy',
          description: 'Synchronized major energy tasks during peak solar irradiation hours (11:00–15:00).',
          criteria: '30% or more daytime consumption concentrated during solar peak',
          pointsReward: 200,
          unlocked: true,
          progress: 100.0,
          statusText: '34% power synchronized with solar peak',
          unlockedAt: 'Last week',
        },
        {
          id: 'forest_guardian',
          title: 'Forest Guardian',
          emoji: '🌳',
          tier: 'Gold',
          category: 'Carbon Offset',
          description: 'Saved over 50 kg of greenhouse gas (CO2) emissions through sustainable energy efficiency.',
          criteria: 'Cumulative CO2 avoided >= 50 kg',
          pointsReward: 350,
          unlocked: true,
          progress: 100.0,
          statusText: '58.4 kg CO2 Avoided!',
          unlockedAt: '2 days ago',
        },
        {
          id: 'surge_resistor',
          title: 'Surge Resistor',
          emoji: '🛡️',
          tier: 'Bronze',
          category: 'Grid Reliability',
          description: 'Successfully curtailed power draw within 15 minutes of a neighborhood peak surge notification.',
          criteria: 'Response to grid surge alert',
          pointsReward: 100,
          unlocked: false,
          progress: 60.0,
          statusText: '1 of 2 surge alerts responded',
          unlockedAt: null,
        },
      ],
      neighborhood: {
        locality: 'Mathura West',
        sampleSize: 1240,
        userProjectedKwh: 215.0,
        neighborhoodAverageKwh: 262.5,
        ecoLeaderTop10Kwh: 175.0,
        differencePercent: 18.1,
        comparisonStatement: 'You used 18% less electricity than similar homes in Mathura West',
        percentileScore: 86,
        percentileBadge: 'Top 14% in Mathura West',
        performanceTier: 'Eco-Leader',
        tierColor: 'success',
        distribution: [
          { tier: 'Top 10% Leaders', kwh: 175.0, isUser: false },
          { tier: 'Your Home', kwh: 215.0, isUser: true },
          { tier: 'Area Average', kwh: 262.5, isUser: false },
          { tier: 'High Consumers (90%)', kwh: 354.0, isUser: false },
        ],
      },
      dailyQuest: {
        id: 'quest_peak_shave_today',
        title: 'Evening Peak Shave Challenge',
        description: 'Keep consumption below 2.0 kW during the evening peak rush (18:00–22:00).',
        rewardPoints: 75,
        rewardCo2Kg: 2.8,
        isCompleted: false,
        timeRemaining: '5h 15m remaining',
      },
      actionOptions: [
        { id: 'shifted_laundry', label: 'Shifted Laundry to Afternoon', icon: 'water-outline', points: 40, kwhSaved: 1.2, category: 'Appliance Scheduling' },
        { id: 'ac_thermostat_24', label: 'Maintained AC at 24°C+', icon: 'thermometer-outline', points: 50, kwhSaved: 2.5, category: 'Cooling Efficiency' },
        { id: 'unplugged_vampire', label: 'Unplugged Night Standby Devices', icon: 'power-outline', points: 35, kwhSaved: 0.8, category: 'Vampire Load' },
        { id: 'solar_water_heating', label: 'Used Solar Hours for Water Heater', icon: 'sunny-outline', points: 45, kwhSaved: 2.0, category: 'Solar Synergy' },
      ],
    };
  }
}

/**
 * Log an Eco Action to earn points and advance streaks (Module 6)
 */
export async function logEcoAction(meterId = 'MTR-001', actionId = 'shifted_laundry', customNote = null) {
  try {
    const res = await fetch(`${API_BASE_URL}/gamification/log-action`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ meterId, actionId, customNote }),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] logEcoAction fallback:', err);
    return {
      status: 'SUCCESS',
      meterId,
      actionId,
      actionLabel: 'Logged Eco Action',
      pointsAwarded: 40,
      co2SavedKg: 0.98,
      newTotalPoints: 1460,
      streakIncremented: true,
      congratulationsMessage: 'Great job! You earned +40 Eco-Points and prevented 0.98 kg of CO2 emissions.',
    };
  }
}

// ============================================================================
// Phase 23: Explainability, Trust-Centred Dashboard & Privacy-Aware Feedback
// ============================================================================

export async function getForecastExplainability(range = '24h', step = null) {
  try {
    const query = step ? `?range=${encodeURIComponent(range)}&step=${step}` : `?range=${encodeURIComponent(range)}`;
    const res = await fetch(`${API_BASE_URL}/explainability/forecast${query}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getForecastExplainability failed:', err);
    return null;
  }
}

export async function analyzeAnomalyDetail(anomalyPayload) {
  try {
    const res = await fetch(`${API_BASE_URL}/explainability/anomaly/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(anomalyPayload),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] analyzeAnomalyDetail failed:', err);
    return null;
  }
}

export async function getTrustDashboardStatus(meterId = 'MTR-001') {
  try {
    const res = await fetch(`${API_BASE_URL}/explainability/trust-status?meter_id=${encodeURIComponent(meterId)}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getTrustDashboardStatus failed:', err);
    return null;
  }
}

export async function getBillingChangeExplanation(meterId = 'MTR-001', budgetCap = 2500) {
  try {
    const res = await fetch(
      `${API_BASE_URL}/explainability/billing?meter_id=${encodeURIComponent(meterId)}&budget_cap=${budgetCap}`
    );
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getBillingChangeExplanation failed:', err);
    return null;
  }
}

export async function submitPrivacyFeedback({
  targetType,
  targetId,
  label,
  consentGranted = true,
  reasonCategory = null,
  comment = null,
  subjectRef = null,
}) {
  const res = await fetch(`${API_BASE_URL}/feedback`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      targetType,
      targetId,
      label,
      consentGranted,
      reasonCategory,
      comment,
      subjectRef,
    }),
  });
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(`Status ${res.status}: ${errText}`);
  }
  return await res.json();
}

// ---------------------------------------------------------------------------
// Phase 24: External Integrations & Intelligent Notifications
// ---------------------------------------------------------------------------

export async function getIntegrationsHealth() {
  try {
    const res = await fetch(`${API_BASE_URL}/integrations/health`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getIntegrationsHealth failed:', err);
    return { overall_state: 'UNAVAILABLE', integrations: [] };
  }
}

export async function getOfficialTariffs(discom = null) {
  try {
    const qs = discom ? `?discom=${encodeURIComponent(discom)}` : '';
    const res = await fetch(`${API_BASE_URL}/integrations/tariffs${qs}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getOfficialTariffs failed:', err);
    return { count: 0, tariffs: [] };
  }
}

export async function getWeatherObservations(latitude = 27.4924, longitude = 77.6737, hours = 24) {
  try {
    const res = await fetch(
      `${API_BASE_URL}/integrations/weather?latitude=${latitude}&longitude=${longitude}&hours=${hours}`
    );
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getWeatherObservations failed:', err);
    return { status: 'UNAVAILABLE', observations: [] };
  }
}

export async function getNotifications(unreadOnly = false) {
  try {
    const res = await fetch(`${API_BASE_URL}/notifications?unread_only=${unreadOnly}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getNotifications failed:', err);
    return { count: 0, notifications: [] };
  }
}

export async function acknowledgeNotification(notificationId) {
  const res = await fetch(`${API_BASE_URL}/notifications/${encodeURIComponent(notificationId)}/acknowledge`, {
    method: 'POST',
  });
  if (!res.ok) throw new Error(`Status ${res.status}`);
  return await res.json();
}

export async function getNotificationPreferences() {
  try {
    const res = await fetch(`${API_BASE_URL}/notifications/preferences`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getNotificationPreferences failed:', err);
    return null;
  }
}

export async function updateNotificationPreferences(prefs) {
  const res = await fetch(`${API_BASE_URL}/notifications/preferences`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(prefs),
  });
  if (!res.ok) throw new Error(`Status ${res.status}`);
  return await res.json();
}

// ==============================================================================
// Phase 26: Personalised Energy Intelligence & Optimisation
// ==============================================================================

export async function getHouseholdProfile(householdId = 'HH-001') {
  try {
    const res = await fetch(`${API_BASE_URL}/personalisation/profile/${encodeURIComponent(householdId)}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getHouseholdProfile failed:', err);
    return null;
  }
}

export async function updateHouseholdProfile(payload) {
  const res = await fetch(`${API_BASE_URL}/personalisation/profile`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Status ${res.status}`);
  return await res.json();
}

export async function getApplianceDisaggregation(householdId = 'HH-001', hourly24hKwh = null) {
  try {
    const res = await fetch(`${API_BASE_URL}/personalisation/appliances/${encodeURIComponent(householdId)}/disaggregate`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ hourly_24h_kwh: hourly24hKwh }),
    });
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getApplianceDisaggregation failed:', err);
    return null;
  }
}

export async function getPersonalisedRecommendations(householdId = 'HH-001') {
  try {
    const res = await fetch(`${API_BASE_URL}/personalisation/recommendations/${encodeURIComponent(householdId)}`);
    if (!res.ok) throw new Error(`Status ${res.status}`);
    return await res.json();
  } catch (err) {
    console.warn('[API] getPersonalisedRecommendations failed:', err);
    return { household_id: householdId, count: 0, recommendations: [] };
  }
}

export async function simulateOptimisedSchedule(payload) {
  const res = await fetch(`${API_BASE_URL}/personalisation/optimise`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Status ${res.status}`);
  return await res.json();
}




