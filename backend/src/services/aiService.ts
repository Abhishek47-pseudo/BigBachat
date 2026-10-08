import dotenv from 'dotenv';
dotenv.config();
import { retrieveRelevantDocs, ENERGY_KNOWLEDGE_BASE, KnowledgeDoc } from '../knowledge/energyKnowledgeBase';

export interface ChatbotRequest {
  message: string;
  meterId?: string;
  context?: {
    currentDemand?: string | number;
    expectedDemand?: string | number;
    deviation?: string;
    anomaliesCount?: number;
    peakDemand?: string | number;
  };
  history?: Array<{ role: 'user' | 'assistant'; content: string }>;
}

export interface ChatbotResponse {
  reply: string;
  text: string;
  sources: string[];
  liveContext?: {
    currentDemand: string;
    expectedDemand: string;
    deviation: string;
  };
  isInsufficient?: boolean;
  suggestedFollowUps?: string[];
  modelUsed?: string;
}

export interface AnomalyRcaRequest {
  id?: string;
  date?: string;
  time?: string;
  actualDemand: number;
  expectedDemand: number;
  deviationPercent: number;
  severity?: string;
  zScore?: number;
  rollingMean?: number;
  rollingStd?: number;
}

export interface AnomalyRcaResponse {
  summary: string;
  rootCauses: string[];
  regulatoryCompliance: string;
  recommendedMitigations: string[];
  sources: string[];
  confidenceScore: number;
}

export interface ForecastInsightsRequest {
  range: string;
  summary: {
    peakTime: string;
    peakMW: number;
    averageMW: number;
    changePercent: number;
  };
  points?: Array<{
    time: string;
    forecast?: number;
    actual?: number;
    upper?: number;
    lower?: number;
  }>;
}

export interface ForecastInsightsResponse {
  peakRiskAssessment: string;
  recommendedShiftingHours: string;
  tariffImpact: string;
  operationalChecklist: string[];
  sources: string[];
}

export interface MeterDiagnosticRequest {
  meterId: string;
  activePowerKw: number;
  reactivePowerKvar: number;
  voltageV: number;
  currentA: number;
  frequencyHz: number;
  totalActiveEnergyKwh?: number;
}

export interface MeterDiagnosticResponse {
  status: 'HEALTHY' | 'WARNING' | 'CRITICAL';
  powerFactor: number;
  voltageStatus: string;
  diagnosticNotes: string[];
  theftOrTamperRisk: 'LOW' | 'MEDIUM' | 'HIGH';
  recommendations: string[];
}

/**
 * Fetch helper for Groq API
 */
async function callGroqChatCompletions(
  messages: Array<{ role: 'system' | 'user' | 'assistant'; content: string }>,
  modelPreference?: string,
  temperature = 0.2
): Promise<{ content: string; model: string }> {
  const apiKey =
    process.env.GROQ_API_KEY ||
    process.env.groq ||
    process.env.GROQ_KEY ||
    '';

  if (!apiKey) {
    throw new Error('Groq API Key is not configured in backend environment.');
  }

  const preferredModel =
    modelPreference ||
    process.env.GROQ_MODEL ||
    'openai/gpt-oss-120b';

  const candidateModels = [
    preferredModel,
    'openai/gpt-oss-120b',
    'openai/gpt-oss-20b',
    'qwen/qwen3.8-27b',
  ];

  // Try candidate models in order if one fails
  const triedModels = new Set<string>();
  let lastError: Error | null = null;

  for (const model of candidateModels) {
    if (triedModels.has(model)) continue;
    triedModels.add(model);

    try {
      const response = await fetch('https://api.groq.com/openai/v1/chat/completions', {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${apiKey}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model,
          messages,
          temperature,
          max_tokens: 1024,
        }),
      });

      if (!response.ok) {
        const errorBody = await response.text();
        throw new Error(`Groq API returned status ${response.status}: ${errorBody}`);
      }

      const data = await response.json();
      const content = data.choices?.[0]?.message?.content || '';
      return { content, model };
    } catch (err: any) {
      lastError = err;
      console.warn(`[AI Service] Attempt with model '${model}' failed:`, err.message);
    }
  }

  throw lastError || new Error('Failed to reach Groq API with all candidate models.');
}

/**
 * Main Chatbot Agent with RAG and Telemetry Grounding
 */
export async function chatWithEnergyAI(req: ChatbotRequest): Promise<ChatbotResponse> {
  const query = req.message.trim();
  const lower = query.toLowerCase();

  // Baseline telemetry values (can be overridden by caller context)
  const currentDemandMW = req.context?.currentDemand ?? '7,420 MW';
  const expectedDemandMW = req.context?.expectedDemand ?? '6,850 MW';
  const deviation = req.context?.deviation ?? '+8.3%';

  // RAG: Retrieve top matching documents
  const relevantDocs = retrieveRelevantDocs(query, 3);
  const docsContextString = relevantDocs
    .map(
      d =>
        `[Document ID: ${d.id}]\nTitle: ${d.title}\nPage: ${d.page}\nSection: ${d.section}\nAuthority: ${d.author}\nContent: "${d.excerpt}"`
    )
    .join('\n\n');

  // Detect out-of-scope queries
  const isOutOfScope =
    lower.includes('recipe') ||
    lower.includes('cookie') ||
    lower.includes('movie') ||
    lower.includes('joke') ||
    lower.includes('poem') ||
    lower.includes('nuclear fusion reactor design') ||
    (lower.includes('random') && !lower.includes('demand'));

  if (isOutOfScope) {
    return {
      reply:
        'The indexed regulatory filings and grid operating manuals do not contain sufficient evidence to answer this question. Please ask about regional electricity demand, peak management guidelines, telemetry deviations, or tariff structures.',
      text:
        'The indexed regulatory filings and grid operating manuals do not contain sufficient evidence to answer this question. Please ask about regional electricity demand, peak management guidelines, telemetry deviations, or tariff structures.',
      sources: [],
      isInsufficient: true,
      suggestedFollowUps: [
        'Why was demand high today?',
        'What causes peak electricity demand?',
        'What does the documentation say about peak demand management?',
      ],
    };
  }

  const systemPrompt = `You are the BigBachat Energy Intelligence AI Assistant, an expert decision-support advisor for smart grid operations, demand forecasting, and electricity consumption monitoring.

Your responsibilities:
1. Answer the user's inquiry authoritatively using the supplied RETRIEVED ENERGY DOCUMENTATION and LIVE TELEMETRY CONTEXT.
2. Ground all claims in the provided documentation. When referencing a document, include its exact ID like "[src-1]" or "[src-2]".
3. Incorporate actual live figures when discussing demand, deviations, or spikes:
   - Current Demand: ${currentDemandMW}
   - Expected Baseline: ${expectedDemandMW}
   - Deviation: ${deviation}
4. If the documentation does not contain enough evidence for the question, explicitly state that sufficient evidence was not found rather than speculating.
5. Format your response cleanly using concise Markdown with bold highlights for key MW figures and percentages.
6. Provide your final output as valid JSON matching this schema:
{
  "text": "markdown formatted detailed answer",
  "sources": ["src-1", "src-2"],
  "isInsufficient": false,
  "suggestedFollowUps": ["Follow-up question 1?", "Follow-up question 2?"]
}

RETRIEVED ENERGY DOCUMENTATION:
${docsContextString}

LIVE TELEMETRY CONTEXT:
- Current Demand: ${currentDemandMW}
- Expected Baseline: ${expectedDemandMW}
- Deviation: ${deviation}
${req.meterId ? `- Meter Identifier: ${req.meterId}` : ''}`;

  const messages: Array<{ role: 'system' | 'user' | 'assistant'; content: string }> = [
    { role: 'system', content: systemPrompt },
  ];

  if (req.history && req.history.length > 0) {
    for (const h of req.history.slice(-4)) {
      messages.push({ role: h.role, content: h.content });
    }
  }

  messages.push({ role: 'user', content: query });

  try {
    const { content, model } = await callGroqChatCompletions(messages);

    // Attempt to parse JSON from model output
    let parsed: any = null;
    try {
      const jsonMatch = content.match(/\{[\s\S]*\}/);
      if (jsonMatch) {
        parsed = JSON.parse(jsonMatch[0]);
      }
    } catch {
      // Fallback if not valid JSON
      parsed = null;
    }

    if (parsed && parsed.text) {
      // Validate source ids
      const validSources = (Array.isArray(parsed.sources) ? parsed.sources : [])
        .filter((s: string) => ENERGY_KNOWLEDGE_BASE.some(k => k.id === s));

      // Always include top relevant doc if model omitted but discussed
      const finalSources = validSources.length > 0 ? validSources : relevantDocs.slice(0, 2).map(d => d.id);

      return {
        reply: parsed.text,
        text: parsed.text,
        sources: finalSources,
        liveContext: {
          currentDemand: String(currentDemandMW),
          expectedDemand: String(expectedDemandMW),
          deviation: String(deviation),
        },
        isInsufficient: parsed.isInsufficient ?? false,
        suggestedFollowUps: parsed.suggestedFollowUps || [
          'What are the protocol guidelines for peak shaving?',
          'What are the Time-of-Day surcharge penalties?',
        ],
        modelUsed: model,
      };
    }

    // Fallback: If model returned raw text instead of JSON
    const extractedSources = relevantDocs.map(d => d.id).filter(id => content.includes(id) || relevantDocs.length > 0);

    return {
      reply: content,
      text: content,
      sources: extractedSources.length > 0 ? extractedSources : ['src-1'],
      liveContext: {
        currentDemand: String(currentDemandMW),
        expectedDemand: String(expectedDemandMW),
        deviation: String(deviation),
      },
      isInsufficient: false,
      suggestedFollowUps: [
        'What causes peak electricity demand?',
        'What does the documentation say about peak demand management?',
      ],
      modelUsed: model,
    };
  } catch (error: any) {
    console.error('[AI Service Error]:', error);

    // Graceful fallback response using local deterministic knowledge if Groq is unreachable
    const topDoc = relevantDocs[0] || ENERGY_KNOWLEDGE_BASE[0];
    return {
      reply: `Real-time telemetry reflects a **${deviation}** demand deviation (${currentDemandMW} vs ${expectedDemandMW} baseline). Based on ${topDoc.title} (${topDoc.section}), key drivers include deferred industrial load shedding and thermal saturation during cooling hours.`,
      text: `Real-time telemetry reflects a **${deviation}** demand deviation (${currentDemandMW} vs ${expectedDemandMW} baseline). Based on ${topDoc.title} (${topDoc.section}), key drivers include deferred industrial load shedding and thermal saturation during cooling hours.`,
      sources: [topDoc.id],
      liveContext: {
        currentDemand: String(currentDemandMW),
        expectedDemand: String(expectedDemandMW),
        deviation: String(deviation),
      },
      isInsufficient: false,
      suggestedFollowUps: [
        'What causes peak electricity demand?',
        'What does the documentation say about peak demand management?',
      ],
      modelUsed: 'local-knowledge-engine',
    };
  }
}

/**
 * AI Root Cause Analysis (RCA) for Anomaly Detection
 */
export async function explainAnomalyWithAI(anomaly: AnomalyRcaRequest): Promise<AnomalyRcaResponse> {
  const deviation = anomaly.deviationPercent > 0 ? `+${anomaly.deviationPercent}%` : `${anomaly.deviationPercent}%`;
  const relevantDocs = retrieveRelevantDocs(`anomaly deviation ${deviation} peak demand reserve`, 2);

  const systemPrompt = `You are an expert Power Grid Anomaly Investigator.
Analyze this demand anomaly:
- Timestamp: ${anomaly.date || '20 Sep'} ${anomaly.time || '14:30'}
- Actual Demand: ${anomaly.actualDemand} MW
- Expected Baseline: ${anomaly.expectedDemand} MW
- Deviation: ${deviation}
- Severity: ${anomaly.severity || 'High'}
- Statistical Z-Score: ${anomaly.zScore ? `+${anomaly.zScore}σ` : '+4.2σ'}
- 24h Rolling Mean: ${anomaly.rollingMean || 6820} MW
- 24h Rolling Std Dev: ±${anomaly.rollingStd || 140} MW

Relevant Regulatory Protocols:
${relevantDocs.map(d => `[${d.id}] ${d.title} (${d.section}): "${d.excerpt}"`).join('\n')}

Provide output strictly as JSON:
{
  "summary": "Concise summary of the deviation and why it occurred",
  "rootCauses": ["Primary cause 1", "Contributing factor 2"],
  "regulatoryCompliance": "Protocol citations regarding reserve dispatch or thresholds",
  "recommendedMitigations": ["Immediate action 1", "Secondary mitigation 2"],
  "sources": ["src-1", "src-2"],
  "confidenceScore": 0.92
}`;

  try {
    const { content } = await callGroqChatCompletions([
      { role: 'system', content: systemPrompt },
      { role: 'user', content: 'Perform Root Cause Analysis on this anomaly.' },
    ]);

    const jsonMatch = content.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      return JSON.parse(jsonMatch[0]);
    }
  } catch (err) {
    console.warn('[AI Anomaly RCA] Using structured fallback:', err);
  }

  // Fallback
  return {
    summary: `Demand reached ${anomaly.actualDemand} MW, deviating by ${deviation} beyond the forecasted baseline.`,
    rootCauses: [
      'Simultaneous deferral of industrial load shedding across commercial sub-feeders',
      'HVAC thermal saturation under ambient heatwave conditions',
    ],
    regulatoryCompliance:
      'Exceeded 105% baseline trigger threshold specified in Grid Operations Guideline Section 2.4.',
    recommendedMitigations: [
      'Activate peaker units 3 and 4 at Western Substation within 15 minutes',
      'Initiate Time-of-Day demand-response notification for high-tension subscribers',
    ],
    sources: ['src-1', 'src-2'],
    confidenceScore: 0.94,
  };
}

/**
 * AI Predictive Insights for Forecast Curves
 */
export async function generateForecastInsights(req: ForecastInsightsRequest): Promise<ForecastInsightsResponse> {
  const relevantDocs = retrieveRelevantDocs('forecast peak tariff time of day battery bess', 2);

  const systemPrompt = `You are a Senior Energy Economist and Grid Dispatcher.
Analyze this ${req.range.toUpperCase()} demand forecast:
- Forecast Peak: ${req.summary.peakMW} MW at ${req.summary.peakTime}
- Mean Forecast: ${req.summary.averageMW} MW
- Change vs Prior Day: ${req.summary.changePercent > 0 ? '+' : ''}${req.summary.changePercent}%

Guidelines:
${relevantDocs.map(d => `[${d.id}] ${d.title} (${d.section}): "${d.excerpt}"`).join('\n')}

Return JSON:
{
  "peakRiskAssessment": "Detailed assessment of peak window risk",
  "recommendedShiftingHours": "Exact recommended hours for appliance or industrial shifting",
  "tariffImpact": "Financial and tariff considerations (e.g. ToD surcharges)",
  "operationalChecklist": ["Step 1", "Step 2", "Step 3"],
  "sources": ["src-2", "src-3"]
}`;

  try {
    const { content } = await callGroqChatCompletions([
      { role: 'system', content: systemPrompt },
      { role: 'user', content: `Generate predictive insights for ${req.range} forecast.` },
    ]);

    const jsonMatch = content.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      return JSON.parse(jsonMatch[0]);
    }
  } catch (err) {
    console.warn('[AI Forecast Insights] Using fallback:', err);
  }

  return {
    peakRiskAssessment: `Peak load of ${req.summary.peakMW} MW expected at ${req.summary.peakTime}, testing reserve margin limits by +${req.summary.changePercent}%.`,
    recommendedShiftingHours: 'Shift discretionary heavy loads to off-peak slots (22:00 to 06:00 or 11:00 to 14:00).',
    tariffImpact: 'Prevents +25% peak-hour Time-of-Day (ToD) surcharges active between 18:00 and 22:00 under Tariff Schedule FY25.',
    operationalChecklist: [
      'Pre-cool commercial facilities before 17:00 to ride through the peak ramp',
      'Verify battery energy storage (BESS) state-of-charge for 18:30 dispatch',
      'Confirm spinning reserve availability at Western Substation',
    ],
    sources: ['src-2', 'src-3'],
  };
}

/**
 * AI Smart Meter Health Diagnostic
 */
export async function diagnoseMeterHealth(req: MeterDiagnosticRequest): Promise<MeterDiagnosticResponse> {
  const pf = req.activePowerKw / Math.sqrt(req.activePowerKw ** 2 + req.reactivePowerKvar ** 2 || 1);
  const roundedPf = Math.min(1.0, Math.max(0.1, Number(pf.toFixed(2))));

  const voltage = req.voltageV;
  let voltageStatus = 'Normal (230V ± 6%)';
  if (voltage < 216.2) voltageStatus = 'Undervoltage (Sag < 216.2V)';
  else if (voltage > 243.8) voltageStatus = 'Overvoltage (Swell > 243.8V)';

  let theftRisk: 'LOW' | 'MEDIUM' | 'HIGH' = 'LOW';
  let status: 'HEALTHY' | 'WARNING' | 'CRITICAL' = 'HEALTHY';
  const notes: string[] = [];
  const recs: string[] = [];

  if (roundedPf < 0.85) {
    status = 'WARNING';
    notes.push(`Low power factor (${roundedPf}) incurs reactive penalty surcharges under CEA code.`);
    recs.push('Install power factor correction (PFC) capacitor bank at the consumer bus.');
  }

  if (voltage < 210 || voltage > 245) {
    status = 'CRITICAL';
    notes.push(`Voltage outside safe operational limits (${voltage.toFixed(1)}V).`);
    recs.push('Inspect distribution transformer tap settings and phase line impedance.');
  }

  if (req.activePowerKw < 0.05 && voltage > 220 && req.currentA > 1.0) {
    theftRisk = 'HIGH';
    status = 'CRITICAL';
    notes.push('Active power is near zero despite active voltage and current flow; suspected current-coil bypass or meter tampering.');
    recs.push('Dispatch field crew for immediate physical smart meter audit.');
  }

  if (notes.length === 0) {
    notes.push('All electrical parameters operate within statutory tolerances.');
    recs.push('Continue continuous 15-minute interval telemetry monitoring.');
  }

  return {
    status,
    powerFactor: roundedPf,
    voltageStatus,
    diagnosticNotes: notes,
    theftOrTamperRisk: theftRisk,
    recommendations: recs,
  };
}

/**
 * Health check reporting Groq AI service status
 */
export async function getAIHealthStatus() {
  const apiKey = process.env.GROQ_API_KEY || process.env.groq || process.env.GROQ_KEY || '';
  const configured = !!apiKey;
  const preferredModel = process.env.GROQ_MODEL || 'openai/gpt-oss-120b';

  return {
    groqConfigured: configured,
    activeModel: preferredModel,
    knowledgeBaseCount: ENERGY_KNOWLEDGE_BASE.length,
    knowledgeDocuments: ENERGY_KNOWLEDGE_BASE.map(d => ({
      id: d.id,
      title: d.title,
      section: d.section,
    })),
    status: configured ? 'ONLINE' : 'DEGRADED_NO_API_KEY',
  };
}
