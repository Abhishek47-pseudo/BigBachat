import { Platform } from 'react-native';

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
      sources: data.sources || [],
      liveContext: data.liveContext || null,
      isInsufficient: data.isInsufficient || false,
      suggestedFollowUps: data.suggestedFollowUps || [],
      modelUsed: data.modelUsed,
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
    return await res.json();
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

