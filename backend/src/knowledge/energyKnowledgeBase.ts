export interface KnowledgeDoc {
  id: string;
  title: string;
  page: number;
  section: string;
  excerpt: string;
  keywords: string[];
  publishedDate: string;
  author: string;
  docType: string;
}

export const ENERGY_KNOWLEDGE_BASE: KnowledgeDoc[] = [
  {
    id: 'src-1',
    title: 'Energy Report 2025',
    page: 17,
    section: 'Section 4.2: Urban Heat Island & Industrial Load Shifts',
    excerpt:
      'Industrial load shedding protocols were deferred between 14:00 and 16:00 during scheduled heatwave contingencies, inducing an unmodeled +500 to +600 MW surge across commercial sub-feeders. Cooling equipment thermal saturation compounded the ramp gradient by 12% across Northern zones.',
    keywords: [
      'heat',
      'heatwave',
      'cooling',
      'air conditioning',
      'ac',
      'hvac',
      'temperature',
      'industrial',
      'load shift',
      'surge',
      '14:00',
      '16:00',
      'high demand',
      'yesterday',
      'today',
      'why',
      'spike',
      'thermal'
    ],
    publishedDate: 'January 2025',
    author: 'State Electricity Regulatory Commission',
    docType: 'Official Annual Operations Audit',
  },
  {
    id: 'src-2',
    title: 'Grid Operations Guideline',
    page: 4,
    section: 'Section 2.4: Peak Shaving & Spinning Reserve Protocols',
    excerpt:
      'When system demand exceeds 105% of the day-ahead forecasted baseline, peaker units 3 and 4 at the Western Substation automatically switch to primary ramp status within 15 minutes. Dispatchers must initiate demand-response incentives for eligible industrial subscribers.',
    keywords: [
      'peak',
      'peak demand',
      'spinning reserve',
      'guideline',
      'protocols',
      'management',
      'peaker',
      'reserve',
      '105%',
      'ramp',
      'demand response',
      'incentives',
      'substation',
      'mitigate'
    ],
    publishedDate: 'November 2024',
    author: 'National Load Despatch Centre (NLDC)',
    docType: 'Standard Operating Procedures',
  },
  {
    id: 'src-3',
    title: 'Tariff Schedule FY25',
    page: 29,
    section: 'Clause 7.1: Time-of-Day (ToD) Surcharge Matrix',
    excerpt:
      'High-tension commercial consumers are subjected to dynamic peak-hour surcharges (+25% base rate) between 18:00 and 22:00 to disincentivize non-essential load. Compliance audits monitor deviations beyond contractual maximum demand thresholds.',
    keywords: [
      'tariff',
      'tod',
      'time of day',
      'surcharge',
      'cost',
      'rate',
      'pricing',
      'commercial',
      'bill',
      'evening',
      '18:00',
      '22:00',
      'off-peak',
      'saving',
      'penalty'
    ],
    publishedDate: 'March 2025',
    author: 'Electricity Distribution Company',
    docType: 'Regulatory Tariff Filing',
  },
  {
    id: 'src-4',
    title: 'Smart Meter Telemetry & Power Quality Code',
    page: 12,
    section: 'Section 5.3: Voltage Sag/Swell & Power Factor Compliance',
    excerpt:
      'Grid nominal single-phase voltage is 230V ± 6% (safe operational band 216.2V to 243.8V). Operational power factor must remain above 0.90 lag; falling below 0.85 incurs utility reactive penalty surcharges. Persistent 0 kWh with active bus voltage indicates potential phase tampering, meter bypass, or localized circuit isolation.',
    keywords: [
      'voltage',
      'power factor',
      'current',
      'reactive power',
      'kvar',
      'pf',
      'sag',
      'swell',
      'quality',
      'theft',
      'tamper',
      'bypass',
      'outage',
      'offline',
      'meter',
      'safe'
    ],
    publishedDate: 'February 2025',
    author: 'Central Electricity Authority (CEA)',
    docType: 'Technical Code & Compliance Manual',
  },
  {
    id: 'src-5',
    title: 'Renewable Integration & BESS Dispatch Framework',
    page: 38,
    section: 'Section 3.1: Evening Ramp Smoothing & BESS Dispatch',
    excerpt:
      'Rapid solar photovoltaic generation drop-off between 17:30 and 19:30 (duck curve transition) creates steep net-load ramps up to 450 MW/hour. Utility-scale Battery Energy Storage Systems (BESS) must discharge at a minimum 0.8C rate during this ramp window to maintain grid frequency at 50.00 Hz (±0.05 Hz) and suppress frequency excursions.',
    keywords: [
      'renewable',
      'solar',
      'bess',
      'battery',
      'duck curve',
      'frequency',
      '50hz',
      '50 hz',
      'ramp',
      'storage',
      'smoothing',
      'green',
      'sustainability'
    ],
    publishedDate: 'December 2024',
    author: 'Grid Controller of India (POSOCO)',
    docType: 'Grid Integration Study',
  },
];

/**
 * Retrieve the most relevant knowledge documents given a query string.
 */
export function retrieveRelevantDocs(query: string, limit = 3): KnowledgeDoc[] {
  const normalized = query.toLowerCase();
  const scored = ENERGY_KNOWLEDGE_BASE.map(doc => {
    let score = 0;
    // Check keyword occurrences
    for (const kw of doc.keywords) {
      if (normalized.includes(kw)) {
        score += 3;
      }
    }
    // Check title and section words
    const titleWords = `${doc.title} ${doc.section}`.toLowerCase().split(/\s+/);
    for (const word of titleWords) {
      if (word.length > 3 && normalized.includes(word)) {
        score += 2;
      }
    }
    return { doc, score };
  });

  // Sort descending by score
  scored.sort((a, b) => b.score - a.score);

  // Return non-zero matches, or top docs if general query
  const relevant = scored.filter(s => s.score > 0).map(s => s.doc);
  if (relevant.length > 0) {
    return relevant.slice(0, limit);
  }

  // Fallback: if query is broad, return top 2 primary docs
  return ENERGY_KNOWLEDGE_BASE.slice(0, 2);
}
