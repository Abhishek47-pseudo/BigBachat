import os
import re
import json
from typing import List, Dict, Any, Optional
from dotenv import load_dotenv

load_dotenv()

# Knowledge Base Documents
ENERGY_KNOWLEDGE_BASE: List[Dict[str, Any]] = [
    {
        "id": "src-1",
        "title": "Energy Report 2025",
        "page": 17,
        "section": "Section 4.2: Urban Heat Island & Industrial Load Shifts",
        "excerpt": "Industrial load shedding protocols were deferred between 14:00 and 16:00 during scheduled heatwave contingencies, inducing an unmodeled +500 to +600 MW surge across commercial sub-feeders. Cooling equipment thermal saturation compounded the ramp gradient by 12% across Northern zones.",
        "keywords": ["heat", "heatwave", "cooling", "air conditioning", "ac", "hvac", "temperature", "industrial", "load shift", "surge", "14:00", "16:00", "high demand", "yesterday", "today", "why", "spike", "thermal"],
        "publishedDate": "January 2025",
        "author": "State Electricity Regulatory Commission",
        "docType": "Official Annual Operations Audit",
    },
    {
        "id": "src-2",
        "title": "Grid Operations Guideline",
        "page": 4,
        "section": "Section 2.4: Peak Shaving & Spinning Reserve Protocols",
        "excerpt": "When system demand exceeds 105% of the day-ahead forecasted baseline, peaker units 3 and 4 at the Western Substation automatically switch to primary ramp status within 15 minutes. Dispatchers must initiate demand-response incentives for eligible industrial subscribers.",
        "keywords": ["peak", "peak demand", "spinning reserve", "guideline", "protocols", "management", "peaker", "reserve", "105%", "ramp", "demand response", "incentives", "substation", "mitigate"],
        "publishedDate": "November 2024",
        "author": "National Load Despatch Centre (NLDC)",
        "docType": "Standard Operating Procedures",
    },
    {
        "id": "src-3",
        "title": "Tariff Schedule FY25",
        "page": 29,
        "section": "Clause 7.1: Time-of-Day (ToD) Surcharge Matrix",
        "excerpt": "High-tension commercial consumers are subjected to dynamic peak-hour surcharges (+25% base rate) between 18:00 and 22:00 to disincentivize non-essential load. Compliance audits monitor deviations beyond contractual maximum demand thresholds.",
        "keywords": ["tariff", "tod", "time of day", "surcharge", "cost", "rate", "pricing", "commercial", "bill", "evening", "18:00", "22:00", "off-peak", "saving", "penalty"],
        "publishedDate": "March 2025",
        "author": "Electricity Distribution Company",
        "docType": "Regulatory Tariff Filing",
    },
    {
        "id": "src-4",
        "title": "Smart Meter Telemetry & Power Quality Code",
        "page": 12,
        "section": "Section 5.3: Voltage Sag/Swell & Power Factor Compliance",
        "excerpt": "Grid nominal single-phase voltage is 230V ± 6% (safe operational band 216.2V to 243.8V). Operational power factor must remain above 0.90 lag; falling below 0.85 incurs utility reactive penalty surcharges. Persistent 0 kWh with active bus voltage indicates potential phase tampering, meter bypass, or localized circuit isolation.",
        "keywords": ["voltage", "power factor", "current", "reactive power", "kvar", "pf", "sag", "swell", "quality", "theft", "tamper", "bypass", "outage", "offline", "meter", "safe"],
        "publishedDate": "February 2025",
        "author": "Central Electricity Authority (CEA)",
        "docType": "Technical Code & Compliance Manual",
    },
    {
        "id": "src-5",
        "title": "Renewable Integration & BESS Dispatch Framework",
        "page": 38,
        "section": "Section 3.1: Evening Ramp Smoothing & BESS Dispatch",
        "excerpt": "Rapid solar photovoltaic generation drop-off between 17:30 and 19:30 (duck curve transition) creates steep net-load ramps up to 450 MW/hour. Utility-scale Battery Energy Storage Systems (BESS) must discharge at a minimum 0.8C rate during this ramp window to maintain grid frequency at 50.00 Hz (±0.05 Hz) and suppress frequency excursions.",
        "keywords": ["renewable", "solar", "bess", "battery", "duck curve", "frequency", "50hz", "50 hz", "ramp", "storage", "smoothing", "green", "sustainability"],
        "publishedDate": "December 2024",
        "author": "Grid Controller of India (POSOCO)",
        "docType": "Grid Integration Study",
    },
]


from services.vector_store import VectorStoreService

def retrieve_relevant_docs(query: str, limit: int = 3) -> List[Dict[str, Any]]:
    """
    Step 5.3 Deliverable:
    Dense semantic retrieval using FAISS IndexFlatIP (cosine similarity)
    and SentenceTransformers (all-MiniLM-L6-v2), with fallback to keyword scoring.
    """
    try:
        vector_service = VectorStoreService.get_instance()
        results = vector_service.search(query, limit=limit)
        if results:
            formatted = []
            for r in results:
                formatted.append({
                    "id": r.get("parent_doc_id", r.get("id", "src-doc")),
                    "chunk_id": r.get("id"),
                    "title": r.get("title", "Energy Regulation"),
                    "page": r.get("page", 1),
                    "section": r.get("section", "General"),
                    "excerpt": r.get("text", r.get("excerpt", "")),
                    "author": r.get("author", "Central Regulatory Authority"),
                    "docType": r.get("docType", "Technical Code"),
                    "similarity": r.get("similarity", 0.0),
                    "score": r.get("score", 0.0),
                })
            return formatted
    except Exception as e:
        print(f"[RAG] Vector store retrieval notice: {e}, falling back to keyword matcher.")

    # Fallback keyword scorer across static knowledge base
    normalized = query.lower()
    scored = []
    for doc in ENERGY_KNOWLEDGE_BASE:
        score = 0
        for kw in doc.get("keywords", []):
            if kw in normalized:
                score += 3
        title_words = f"{doc.get('title', '')} {doc.get('section', '')}".lower().split()
        for word in title_words:
            if len(word) > 3 and word in normalized:
                score += 2
        scored.append((score, doc))

    scored.sort(key=lambda x: x[0], reverse=True)
    matches = [doc for score, doc in scored if score > 0]
    if matches:
        return matches[:limit]
    return [doc for _, doc in scored[:2]]


def get_rag_health_status() -> Dict[str, Any]:
    """Inspect status of FAISS Vector Store, Embeddings, and Groq LLM integration."""
    try:
        vs_stats = VectorStoreService.get_instance().get_stats()
    except Exception as e:
        vs_stats = {"status": "ERROR", "error": str(e)}

    groq_configured = bool(
        os.getenv("GROQ_API_KEY")
        or os.getenv("groq")
        or os.getenv("GROQ_KEY")
    )

    return {
        "status": "OPERATIONAL" if vs_stats.get("status") == "READY" else "DEGRADED",
        "vector_store": vs_stats,
        "llm_engine": {
            "provider": "Groq",
            "model": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
            "api_key_configured": groq_configured,
        },
        "regulatory_documents_indexed": len(ENERGY_KNOWLEDGE_BASE),
    }


def get_groq_client():
    """Initialize Groq client with API key from environment."""
    api_key = (
        os.getenv("GROQ_API_KEY")
        or os.getenv("groq")
        or os.getenv("GROQ_KEY")
    )
    if not api_key:
        raise ValueError("GROQ_API_KEY is not set in environment.")

    import groq
    return groq.Groq(api_key=api_key)


def query_energy_assistant(
    message: str,
    meter_id: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
    history: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """Execute grounded RAG query using Groq."""
    query = message.strip()
    lower = query.lower()

    # Dynamic Live Pipeline Binding: Auto-route newly trained model outputs into prompt context
    if not context or "currentDemand" not in context:
        try:
            from services.forecasting import get_forecast_dataset
            fc_data = get_forecast_dataset("24h")
            summary = fc_data.get("summary", {})
            peak_mw = summary.get("peakMW", 7420)
            avg_mw = summary.get("averageMW", 6850)
            chg_pct = summary.get("changePercent", 8.3)
            current_demand = f"{peak_mw:,} MW"
            expected_demand = f"{avg_mw:,} MW"
            deviation = f"+{chg_pct}%" if chg_pct >= 0 else f"{chg_pct}%"
        except Exception:
            current_demand = "7,420 MW"
            expected_demand = "6,850 MW"
            deviation = "+8.3%"
    else:
        current_demand = context.get("currentDemand", "7,420 MW")
        expected_demand = context.get("expectedDemand", "6,850 MW")
        deviation = context.get("deviation", "+8.3%")

    relevant_docs = retrieve_relevant_docs(query, limit=3)
    docs_text = "\n\n".join(
        [
            f"[Document ID: {d['id']}]\nTitle: {d['title']}\nPage: {d['page']}\nSection: {d['section']}\nAuthority: {d['author']}\nExcerpt: \"{d['excerpt']}\""
            for d in relevant_docs
        ]
    )

    # Check for out-of-scope query
    is_out_of_scope = any(
        kw in lower
        for kw in ["recipe", "cookie", "movie", "joke", "poem", "crypto", "bitcoin"]
    )
    if is_out_of_scope:
        return {
            "reply": "The indexed regulatory filings and grid operating manuals do not contain sufficient evidence to answer this question. Please ask about regional electricity demand, peak management guidelines, telemetry deviations, or tariff structures.",
            "text": "The indexed regulatory filings and grid operating manuals do not contain sufficient evidence to answer this question. Please ask about regional electricity demand, peak management guidelines, telemetry deviations, or tariff structures.",
            "sources": [],
            "isInsufficient": True,
            "suggestedFollowUps": [
                "Why was demand high today?",
                "What causes peak electricity demand?",
                "What does the documentation say about peak demand management?",
            ],
            "liveContext": {
                "currentDemand": str(current_demand),
                "expectedDemand": str(expected_demand),
                "deviation": str(deviation),
            },
        }

    system_prompt = f"""You are the BigBachat Energy Intelligence AI Assistant, an expert decision-support advisor for smart grid operations, demand forecasting, and electricity consumption monitoring.

Your responsibilities:
1. Answer the user's inquiry authoritatively using the supplied RETRIEVED ENERGY DOCUMENTATION and LIVE TELEMETRY CONTEXT.
2. Ground all claims in the provided documentation. When referencing a document, include its exact ID like "[src-1]" or "[src-2]".
3. Incorporate actual live figures when discussing demand, deviations, or spikes:
   - Current Demand: {current_demand}
   - Expected Baseline: {expected_demand}
   - Deviation: {deviation}
4. If the documentation does not contain enough evidence for the question, explicitly state that sufficient evidence was not found rather than speculating.
5. Format your response cleanly using concise Markdown with bold highlights for key MW figures and percentages.
6. Provide your final output as valid JSON matching this schema:
{{
  "text": "markdown formatted detailed answer",
  "sources": ["src-1", "src-2"],
  "isInsufficient": false,
  "suggestedFollowUps": ["Follow-up question 1?", "Follow-up question 2?"]
}}

RETRIEVED ENERGY DOCUMENTATION:
{docs_text}

LIVE TELEMETRY CONTEXT:
- Current Demand: {current_demand}
- Expected Baseline: {expected_demand}
- Deviation: {deviation}
{f'- Meter Identifier: {meter_id}' if meter_id else ''}"""

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        for h in history[-4:]:
            messages.append({"role": h.get("role", "user"), "content": h.get("content", "")})
    messages.append({"role": "user", "content": query})

    preferred_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    candidate_models = [preferred_model, "openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

    try:
        client = get_groq_client()
        content = None
        used_model = preferred_model

        for model in candidate_models:
            try:
                response = client.chat.completions.create(
                    model=model,
                    messages=messages,
                    temperature=0.2,
                    max_tokens=1024,
                )
                content = response.choices[0].message.content
                used_model = model
                break
            except Exception as e:
                print(f"[RAG] Model {model} failed: {e}")
                continue

        if not content:
            raise RuntimeError("All Groq model attempts failed.")

        # Parse JSON from content
        parsed = None
        match = re.search(r"\{[\s\S]*\}", content)
        if match:
            try:
                parsed = json.loads(match.group(0))
            except json.JSONDecodeError:
                pass

        if parsed and "text" in parsed:
            sources = parsed.get("sources", [])
            valid_sources = [s for s in sources if any(d["id"] == s for d in ENERGY_KNOWLEDGE_BASE)]
            if not valid_sources and relevant_docs:
                valid_sources = [relevant_docs[0]["id"]]

            return {
                "reply": parsed["text"],
                "text": parsed["text"],
                "sources": valid_sources,
                "isInsufficient": parsed.get("isInsufficient", False),
                "suggestedFollowUps": parsed.get("suggestedFollowUps", [
                    "What causes peak electricity demand?",
                    "What does the documentation say about peak demand management?",
                ]),
                "liveContext": {
                    "currentDemand": str(current_demand),
                    "expectedDemand": str(expected_demand),
                    "deviation": str(deviation),
                },
                "modelUsed": used_model,
            }

        # Raw string response fallback
        valid_sources = [d["id"] for d in relevant_docs if d["id"] in content]
        if not valid_sources and relevant_docs:
            valid_sources = [relevant_docs[0]["id"]]

        return {
            "reply": content,
            "text": content,
            "sources": valid_sources,
            "isInsufficient": False,
            "suggestedFollowUps": [
                "What causes peak electricity demand?",
                "What does the documentation say about peak demand management?",
            ],
            "liveContext": {
                "currentDemand": str(current_demand),
                "expectedDemand": str(expected_demand),
                "deviation": str(deviation),
            },
            "modelUsed": used_model,
        }

    except Exception as e:
        print(f"[RAG Error]: {e}")
        top_doc = relevant_docs[0] if relevant_docs else ENERGY_KNOWLEDGE_BASE[0]
        return {
            "reply": f"Real-time telemetry reflects a **{deviation}** demand deviation ({current_demand} vs {expected_demand} baseline). Based on {top_doc['title']} ({top_doc['section']}), primary factors include deferred industrial load shedding and thermal saturation during cooling hours.",
            "text": f"Real-time telemetry reflects a **{deviation}** demand deviation ({current_demand} vs {expected_demand} baseline). Based on {top_doc['title']} ({top_doc['section']}), primary factors include deferred industrial load shedding and thermal saturation during cooling hours.",
            "sources": [top_doc["id"]],
            "isInsufficient": False,
            "suggestedFollowUps": [
                "What causes peak electricity demand?",
                "What does the documentation say about peak demand management?",
            ],
            "liveContext": {
                "currentDemand": str(current_demand),
                "expectedDemand": str(expected_demand),
                "deviation": str(deviation),
            },
            "modelUsed": "local-fallback",
        }
