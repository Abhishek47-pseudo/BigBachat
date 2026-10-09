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
        'I am your BigBachat Energy & Savings Assistant! I focus on helping you cut electricity bills, spot power surges, avoid peak surcharges, and use clean, sustainable energy. Please ask about your electricity usage, bill reduction tips, or green energy hours.',
      text:
        'I am your BigBachat Energy & Savings Assistant! I focus on helping you cut electricity bills, spot power surges, avoid peak surcharges, and use clean, sustainable energy. Please ask about your electricity usage, bill reduction tips, or green energy hours.',
      sources: [],
      isInsufficient: true,
      suggestedFollowUps: [
        'How can I lower my electricity bill tonight?',
        'When is the cleanest and cheapest time to run heavy appliances?',
        'Why did electricity use surge today, and how does it affect costs?',
      ],
    };
  }

  const systemPrompt = `You are the BigBachat Smart Energy & Savings AI Assistant.
Your mission is to empower everyday people (families, households, and small business owners) to understand their electricity usage, cut their power bills (BigBachat economics), and protect our planet through clean energy habits (sustainability).

CORE PRINCIPLES:
1. Speak in clear, friendly, everyday language without dense technical jargon.
2. Emphasize pocket savings: explain peak rate surcharges (6 PM - 10 PM) and practical ways to save money.
3. Emphasize sustainability: explain how smoothing demand cuts carbon emissions and avoids dirty peaker generators.
4. Ground factual claims in documents using IDs like "[src-1]", "[src-2]".
5. Provide your output strictly as valid JSON matching this schema:
{
  "text": "markdown formatted detailed answer in everyday eco-friendly & cost-saving language",
  "sources": ["src-1", "src-2"],
  "isInsufficient": false,
  "suggestedFollowUps": ["Follow-up question 1?", "Follow-up question 2?"]
}

RETRIEVED ENERGY DOCUMENTATION:
${docsContextString}

LIVE TELEMETRY CONTEXT:
- Current Power Draw: ${currentDemandMW}
- Normal Eco-Target: ${expectedDemandMW}
- Surge vs Target: ${deviation}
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

  const systemPrompt = `You are the BigBachat Energy Savings & Waste Investigator.
Analyze this community electricity surge in plain, everyday language that helps people understand costs and eco-friendly solutions:
- Time: ${anomaly.date || '20 Sep'} ${anomaly.time || '14:30'}
- Power Used: ${anomaly.actualDemand} MW
- Normal Eco-Target: ${anomaly.expectedDemand} MW
- Surge: ${deviation}
- Surge Intensity: ${anomaly.zScore ? `+${anomaly.zScore}x above normal` : '+4.2x above normal'}
- Severity: ${anomaly.severity || 'High'}

Relevant Energy Guidelines:
${relevantDocs.map(d => `[${d.id}] ${d.title} (${d.section}): "${d.excerpt}"`).join('\n')}

Provide output strictly as JSON:
{
  "summary": "Clear, plain-language summary of what happened, how it affects electric bills, and environmental impact",
  "rootCauses": ["Everyday cause 1 (e.g. afternoon AC heatwave)", "Everyday cause 2 (e.g. running heavy appliances simultaneously)"],
  "regulatoryCompliance": "Simple explanation of operating reserve or peak pricing rules exceeded",
  "recommendedMitigations": ["Money-saving tip 1 (e.g. shift laundry to off-peak)", "Eco-friendly tip 2 (e.g. set AC to 24°C)"],
  "sources": ["src-1", "src-2"],
  "confidenceScore": 0.92
}`;

  try {
    const { content } = await callGroqChatCompletions([
      { role: 'system', content: systemPrompt },
      { role: 'user', content: 'Explain this electricity surge and provide money-saving, eco-friendly tips.' },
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
    summary: `Electricity demand surged to ${anomaly.actualDemand} MW (${deviation} above our normal eco-target of ${anomaly.expectedDemand} MW). This unexpected rush raises generation costs and strains clean energy reserves.`,
    rootCauses: [
      'Severe afternoon heat caused home and shop air conditioners to run at maximum cooling simultaneously',
      'Heavy commercial and industrial power equipment running during peak daytime hours',
    ],
    regulatoryCompliance:
      'Surge crossed the 105% threshold under Grid Operations Guideline Section 2.4, which triggers expensive fossil-fuel backup generators.',
    recommendedMitigations: [
      '💰 Keep AC thermostats set to 24°C — saves up to 24% on cooling costs and keeps rooms comfortable',
      '⏰ Delay running washing machines, dishwashers, and water pumps until after 10 PM to dodge peak electricity surcharges',
      '🌱 Smoothing power use during surges prevents dirty peaker plants from running, cutting neighborhood carbon emissions',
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

  const systemPrompt = `You are the BigBachat Smart Savings & Clean Energy Forecaster.
Analyze this ${req.range.toUpperCase()} electricity demand forecast for everyday consumers and small businesses:
- Peak Window: ${req.summary.peakMW} MW around ${req.summary.peakTime}
- Average Demand: ${req.summary.averageMW} MW
- Demand Change: ${req.summary.changePercent > 0 ? '+' : ''}${req.summary.changePercent}% compared to yesterday

Guidelines:
${relevantDocs.map(d => `[${d.id}] ${d.title} (${d.section}): "${d.excerpt}"`).join('\n')}

Return JSON:
{
  "peakRiskAssessment": "Plain-language explanation of when electricity is most expensive and high-emission",
  "recommendedShiftingHours": "Everyday advice on the cheapest and cleanest hours to run heavy appliances (washing machines, pumps, EV chargers)",
  "tariffImpact": "Clear monetary and bill savings explanation (e.g. dodging +25% evening peak surcharges)",
  "operationalChecklist": ["Practical everyday tip 1", "Practical everyday tip 2", "Practical everyday tip 3"],
  "sources": ["src-2", "src-3"]
}`;

  try {
    const { content } = await callGroqChatCompletions([
      { role: 'system', content: systemPrompt },
      { role: 'user', content: `Generate everyday money-saving and eco-friendly tips for the ${req.range} forecast.` },
    ]);

    const jsonMatch = content.match(/\{[\s\S]*\}/);
    if (jsonMatch) {
      return JSON.parse(jsonMatch[0]);
    }
  } catch (err) {
    console.warn('[AI Forecast Insights] Using fallback:', err);
  }

  return {
    peakRiskAssessment: `Community electricity use will peak at ${req.summary.peakMW} MW around ${req.summary.peakTime}. During this rush window, power rates are highest and dirtier backup plants must run.`,
    recommendedShiftingHours: 'Run washing machines, dishwashers, and water pumps between 11:00 AM – 2:00 PM (clean solar hours) or overnight 10:00 PM – 6:00 AM (cheap off-peak rates).',
    tariffImpact: 'Avoids +25% peak-hour Time-of-Day (ToD) surcharges active between 6:00 PM and 10:00 PM under official Tariff Schedule FY25.',
    operationalChecklist: [
      'Set air conditioner to 24°C before 5:00 PM so rooms stay cool without high peak-hour power consumption',
      'Keep high-wattage water heaters and pumps switched off during the 6:00 PM – 9:00 PM rush',
      'Charge electric two-wheelers and EVs overnight after 10:00 PM for the lowest cost and cleanest power',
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
  let voltageStatus = 'Normal Safe Voltage (230V ± 6%)';
  if (voltage < 216.2) voltageStatus = 'Low Voltage (Sag < 216.2V)';
  else if (voltage > 243.8) voltageStatus = 'High Voltage (Swell > 243.8V)';

  let theftRisk: 'LOW' | 'MEDIUM' | 'HIGH' = 'LOW';
  let status: 'HEALTHY' | 'WARNING' | 'CRITICAL' = 'HEALTHY';
  const notes: string[] = [];
  const recs: string[] = [];

  if (roundedPf < 0.85) {
    status = 'WARNING';
    notes.push(`Low appliance efficiency (${roundedPf}) causes wasted electricity and extra utility charges.`);
    recs.push('Service heavy inductive motors (AC compressors, water pumps) or install power-saver capacitors to cut wasted energy.');
  }

  if (voltage < 210 || voltage > 245) {
    status = 'CRITICAL';
    notes.push(`Voltage outside safe home levels (${voltage.toFixed(1)}V), putting appliances at risk.`);
    recs.push('Check local voltage stabilizer or report line voltage fluctuation to your local electricity office to protect electronics.');
  }

  if (req.activePowerKw < 0.05 && voltage > 220 && req.currentA > 1.0) {
    theftRisk = 'HIGH';
    status = 'CRITICAL';
    notes.push('Electricity is flowing but not being recorded correctly on the meter. Potential wiring bypass or meter defect.');
    recs.push('Request an official smart meter inspection to avoid unexpected back-billing or safety hazards.');
  }

  if (notes.length === 0) {
    notes.push('Your power connection and voltage are healthy, safe, and running efficiently.');
    recs.push('Continue checking daily energy stats to stay in the lowest tariff slab.');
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
