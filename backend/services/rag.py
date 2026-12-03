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
from services.knowledge_registry import KnowledgeRegistry


def _doc_to_retrieval_dict(doc_obj: Any, score: float = 0.0) -> Dict[str, Any]:
    return {
        "id": doc_obj.doc_id,
        "chunk_id": f"{doc_obj.doc_id}-v{doc_obj.version}",
        "title": doc_obj.title,
        "page": doc_obj.page,
        "section": doc_obj.section,
        "excerpt": doc_obj.excerpt,
        "author": doc_obj.author,
        "docType": doc_obj.doc_type,
        "version": doc_obj.version,
        "effective_from": doc_obj.effective_from,
        "status": doc_obj.status.value,
        "similarity": round(score, 4),
        "score": round(score, 4),
    }


_STOPWORDS = {
    "what", "is", "the", "for", "in", "on", "of", "to", "and", "or", "are",
    "was", "were", "how", "why", "when", "where", "does", "did", "can", "will",
    "with", "from", "that", "this", "about", "there", "their", "your", "have",
    "has", "had", "into", "between", "after", "before", "under", "over",
}


def lexical_retrieve_docs(
    query: str, limit: int = 3, active_only: bool = True
) -> List[Dict[str, Any]]:
    """Lexical BM25-inspired retrieval over KnowledgeRegistry documents."""
    registry = KnowledgeRegistry.get_instance()
    docs = (
        registry.get_active_documents()
        if active_only
        else registry.list_documents(include_inactive=True)
    )
    tokens = [
        t for t in re.findall(r"[a-z0-9]+", query.lower())
        if len(t) > 1 and t not in _STOPWORDS
    ]
    if not tokens:
        return [_doc_to_retrieval_dict(d, 0.0) for d in docs[:limit]]

    scored: List[tuple[float, Any]] = []
    for doc in docs:
        score = 0.0
        lower_q = query.lower()
        for kw in doc.keywords:
            if kw in lower_q:
                score += 3.5
        haystack = f"{doc.title} {doc.section} {doc.excerpt}".lower()
        hay_tokens = set(re.findall(r"[a-z0-9]+", haystack))
        for tok in tokens:
            if tok in hay_tokens:
                score += 1.5
            elif tok in haystack:
                score += 0.75
        if score > 0:
            scored.append((score, doc))

    scored.sort(key=lambda item: item[0], reverse=True)
    return [_doc_to_retrieval_dict(doc, sc) for sc, doc in scored[:limit]]


def dense_retrieve_docs(
    query: str, limit: int = 3, active_only: bool = True
) -> List[Dict[str, Any]]:
    """Dense semantic retrieval using FAISS IndexFlatIP + KnowledgeRegistry filter."""
    registry = KnowledgeRegistry.get_instance()
    active_ids = (
        {d.doc_id for d in registry.get_active_documents()}
        if active_only
        else None
    )
    vector_service = VectorStoreService.get_instance()
    results = vector_service.search(query, limit=max(limit * 2, 6))
    formatted: List[Dict[str, Any]] = []
    seen_ids = set()
    for r in results:
        doc_id = r.get("parent_doc_id", r.get("id", "src-doc"))
        if active_ids is not None and doc_id not in active_ids:
            continue
        if doc_id in seen_ids:
            continue
        seen_ids.add(doc_id)
        formatted.append({
            "id": doc_id,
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
        if len(formatted) >= limit:
            break
    return formatted


def hybrid_retrieve_docs(
    query: str, limit: int = 3, active_only: bool = True
) -> List[Dict[str, Any]]:
    """Hybrid Reciprocal Rank Fusion (RRF) combining dense and lexical retrieval."""
    lex_results = lexical_retrieve_docs(query, limit=limit * 2, active_only=active_only)
    try:
        dense_results = dense_retrieve_docs(query, limit=limit * 2, active_only=active_only)
    except Exception:
        dense_results = []

    rrf_scores: Dict[str, float] = {}
    doc_map: Dict[str, Dict[str, Any]] = {}
    k = 60.0

    for rank, item in enumerate(dense_results, start=1):
        did = item["id"]
        rrf_scores[did] = rrf_scores.get(did, 0.0) + 1.0 / (k + rank)
        doc_map[did] = item

    for rank, item in enumerate(lex_results, start=1):
        did = item["id"]
        rrf_scores[did] = rrf_scores.get(did, 0.0) + 1.2 / (k + rank)
        if did not in doc_map:
            doc_map[did] = item

    ranked = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    fused: List[Dict[str, Any]] = []
    for did, score in ranked[:limit]:
        entry = dict(doc_map[did])
        entry["score"] = round(score, 6)
        fused.append(entry)
    return fused


def retrieve_relevant_docs(
    query: str, limit: int = 3, mode: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieve active regulatory documents using configured mode (hybrid/dense/lexical)."""
    selected_mode = (mode or os.getenv("RAG_RETRIEVAL_MODE", "hybrid")).lower()
    if selected_mode == "lexical":
        return lexical_retrieve_docs(query, limit=limit, active_only=True)
    if selected_mode == "dense":
        try:
            res = dense_retrieve_docs(query, limit=limit, active_only=True)
            if res:
                return res
        except Exception as e:
            print(f"[RAG] Vector store retrieval notice: {e}, falling back to lexical.")
        return lexical_retrieve_docs(query, limit=limit, active_only=True)

    # Default: hybrid RRF
    results = hybrid_retrieve_docs(query, limit=limit, active_only=True)
    if results:
        return results
    return lexical_retrieve_docs(query, limit=limit, active_only=True)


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


def _format_structured_chat_markdown(parsed: Any) -> str:
    """Deterministically render structured RAG output into clean, scannable chat Markdown."""
    from services.llm_client import normalize_markdown_for_chat

    sections: List[str] = []
    summary = (getattr(parsed, "summary", "") or "").strip()
    if summary:
        sections.append(summary)

    key_points = [k.strip() for k in (getattr(parsed, "keyPoints", None) or []) if k and k.strip()]
    if key_points:
        bullets = "\n".join(f"• {k.lstrip('•-* ').strip()}" for k in key_points)
        sections.append(f"### ⚡ Key Insights\n{bullets}")

    tips = [t.strip() for t in (getattr(parsed, "actionableTips", None) or []) if t and t.strip()]
    if tips:
        numbered = "\n".join(f"{idx}. {t.lstrip('0123456789.) ').strip()}" for idx, t in enumerate(tips, 1))
        sections.append(f"### 💰 Smart Savings & Action Steps\n{numbered}")

    eco_note = (getattr(parsed, "ecoSavingsNote", "") or "").strip()
    if eco_note:
        sections.append(f"### 🌱 Eco & Cost Impact\n{eco_note}")

    if not sections:
        return ""
    return normalize_markdown_for_chat("\n\n".join(sections))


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
            peak_mw = summary.get("peakMW")
            avg_mw = summary.get("averageMW")
            chg_pct = summary.get("changePercent")
            if peak_mw and avg_mw:
                current_demand = f"{peak_mw:,} MW"
                expected_demand = f"{avg_mw:,} MW"
                deviation = f"+{chg_pct}%" if chg_pct >= 0 else f"{chg_pct}%"
            else:
                current_demand = "6,862 MW"
                expected_demand = "4,713 MW"
                deviation = "+8.6%"
        except Exception:
            try:
                from database import SessionLocal, InstantaneousReading
                db = SessionLocal()
                last_r = db.query(InstantaneousReading).order_by(InstantaneousReading.timestamp.desc()).first()
                if last_r:
                    current_demand = f"{last_r.active_power_kw:.2f} kW"
                    expected_demand = "2.10 kW"
                    dev_val = round(((last_r.active_power_kw - 2.1) / 2.1) * 100, 1)
                    deviation = f"+{dev_val}%" if dev_val >= 0 else f"{dev_val}%"
                else:
                    current_demand = "6,862 MW"
                    expected_demand = "4,713 MW"
                    deviation = "+8.6%"
                db.close()
            except Exception:
                current_demand = "6,862 MW"
                expected_demand = "4,713 MW"
                deviation = "+8.6%"
    else:
        current_demand = context.get("currentDemand", "6,862 MW")
        expected_demand = context.get("expectedDemand", "4,713 MW")
        deviation = context.get("deviation", "+8.6%")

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
            "reply": "I am your BigBachat Energy & Savings Assistant! I focus on helping you cut electricity bills, spot power surges, avoid peak surcharges, and use clean, sustainable energy. Please ask about your electricity usage, bill reduction tips, or green energy hours.",
            "text": "I am your BigBachat Energy & Savings Assistant! I focus on helping you cut electricity bills, spot power surges, avoid peak surcharges, and use clean, sustainable energy. Please ask about your electricity usage, bill reduction tips, or green energy hours.",
            "sources": [],
            "isInsufficient": True,
            "suggestedFollowUps": [
                "How can I lower my electricity bill tonight?",
                "When is the cleanest and cheapest time to run heavy appliances?",
                "Why did electricity use surge today, and how does it affect costs?",
            ],
            "liveContext": {
                "currentDemand": str(current_demand),
                "expectedDemand": str(expected_demand),
                "deviation": str(deviation),
            },
        }

    system_prompt = f"""You are the BigBachat Smart Energy & Savings AI Assistant.
Your mission is to empower everyday people (families, households, and small business owners) to understand their electricity usage, cut their power bills (BigBachat economics), and protect our planet through clean energy habits (sustainability).

CORE COMMUNICATION PRINCIPLES:
1. EVERYDAY LANGUAGE: Avoid cold academic and electrical engineering jargon. Translate concepts into plain, relatable terms:
   - Instead of "spinning reserve peaker dispatch", explain that "dirty, expensive backup generators have to start up when everyone uses power at once."
   - Instead of "Time-of-Day ToD tariff penalty", explain that "electricity rates are up to 25% more expensive during evening peak rush hours (6 PM - 10 PM)."
   - When citing MW numbers ({current_demand}), explain what they mean in terms of community demand.
2. PROMOTE ECONOMICS & SAVINGS (BigBachat):
   - Highlight practical ways to save real money on monthly electricity bills.
   - Explain how shifting discretionary appliances (washing machines, dishwashers, water pumps, EV chargers) to cheaper morning or late-night off-peak slots saves money.
3. PROMOTE SUSTAINABILITY & CLEAN PLANET:
   - Emphasize how saving power during peak hours reduces carbon footprint, prevents fossil-fuel peaker plants from running, and maximizes clean solar and battery power.
   - Mention easy green habits like setting air conditioners to 24°C.
4. GROUNDED CITATIONS:
   - Ground all factual points in the supplied RETRIEVED ENERGY DOCUMENTATION using bracketed IDs like "[src-1]", "[src-2]", or "[src-3]".
   - If documents don't have enough information, set "isInsufficient": true and explain clearly in friendly language.
5. STRICT STRUCTURED JSON OUTPUT:
   - You MUST return ONLY a valid JSON object matching this exact schema (no markdown fences, no extra text outside JSON):
{{
  "summary": "1-2 concise, friendly sentences directly answering the user's question.",
  "keyPoints": [
    "**Key point title**: Concise grounded fact citing [src-1].",
    "**Second point**: Another grounded insight citing [src-2]."
  ],
  "actionableTips": [
    "Practical money-saving step the user can take today.",
    "Second eco-friendly or load-shifting habit."
  ],
  "ecoSavingsNote": "1 short sentence highlighting the bill savings (💰) and environmental benefit (🌱).",
  "sources": ["src-1", "src-2"],
  "isInsufficient": false,
  "suggestedFollowUps": ["Follow-up question 1?", "Follow-up question 2?"]
}}

RETRIEVED ENERGY DOCUMENTATION:
{docs_text}

LIVE TELEMETRY CONTEXT:
- Current Power Draw: {current_demand}
- Normal Eco-Target: {expected_demand}
- Surge vs Target: {deviation}
{f'- Meter ID: {meter_id}' if meter_id else ''}"""

    messages = [{"role": "system", "content": system_prompt}]
    if history:
        for h in history[-4:]:
            messages.append({"role": h.get("role", "user"), "content": h.get("content", "")})
    messages.append({"role": "user", "content": query})

    preferred_model = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
    candidate_models = [preferred_model, "openai/gpt-oss-120b", "openai/gpt-oss-20b", "qwen/qwen3.8-27b"]

    try:
        from pydantic import BaseModel, Field
        from services.llm_client import (
            ResilientLLMClient,
            extract_json_payload,
            normalize_markdown_for_chat,
        )

        class _ChatRAGLLMOutput(BaseModel):
            summary: str = ""
            keyPoints: List[str] = Field(default_factory=list)
            actionableTips: List[str] = Field(default_factory=list)
            ecoSavingsNote: str = ""
            text: str = ""
            sources: List[str] = Field(default_factory=list)
            isInsufficient: bool = False
            suggestedFollowUps: List[str] = Field(default_factory=list)

        llm_client = ResilientLLMClient(client_factory=get_groq_client)
        llm_res = llm_client.complete(
            messages=messages,
            models=candidate_models,
            temperature=0.2,
            max_tokens=1024,
            response_format={"type": "json_object"},
        )
        if llm_res.is_fallback:
            raise RuntimeError(llm_res.error or "All Groq model attempts failed.")

        content = llm_res.content
        used_model = llm_res.model_used

        parsed_dict = extract_json_payload(content)
        if parsed_dict is not None:
            structured = _ChatRAGLLMOutput.model_validate(parsed_dict)
            formatted_text = _format_structured_chat_markdown(structured)
            if not formatted_text and structured.text:
                formatted_text = normalize_markdown_for_chat(structured.text)

            if formatted_text:
                valid_sources = [
                    s for s in structured.sources
                    if any(d["id"] == s for d in ENERGY_KNOWLEDGE_BASE)
                ]
                if not valid_sources and relevant_docs and not structured.isInsufficient:
                    valid_sources = [relevant_docs[0]["id"]]

                follow_ups = [f.strip() for f in structured.suggestedFollowUps if f and f.strip()][:3]
                if not follow_ups:
                    follow_ups = [
                        "What causes peak electricity demand?",
                        "How can I lower my electricity bill tonight?",
                    ]

                return {
                    "reply": formatted_text,
                    "text": formatted_text,
                    "sources": valid_sources,
                    "isInsufficient": structured.isInsufficient,
                    "suggestedFollowUps": follow_ups,
                    "structuredSections": {
                        "summary": structured.summary.strip(),
                        "keyPoints": [k.strip() for k in structured.keyPoints if k and k.strip()],
                        "actionableTips": [t.strip() for t in structured.actionableTips if t and t.strip()],
                        "ecoSavingsNote": structured.ecoSavingsNote.strip(),
                    },
                    "liveContext": {
                        "currentDemand": str(current_demand),
                        "expectedDemand": str(expected_demand),
                        "deviation": str(deviation),
                    },
                    "modelUsed": used_model,
                }

        # If model returned broken JSON starting with '{', do not leak raw JSON to chat
        if content.lstrip().startswith("{"):
            raise RuntimeError("LLM returned malformed JSON object.")

        # Raw prose fallback: normalize into clean chat Markdown
        cleaned_prose = normalize_markdown_for_chat(content)
        valid_sources = [d["id"] for d in relevant_docs if d["id"] in cleaned_prose]
        if not valid_sources and relevant_docs:
            valid_sources = [relevant_docs[0]["id"]]

        return {
            "reply": cleaned_prose,
            "text": cleaned_prose,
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
        top_doc = relevant_docs[0] if relevant_docs else None
        q_tokens = [
            t for t in re.findall(r"[a-z0-9]+", query.lower())
            if len(t) >= 3 and t not in _STOPWORDS
        ]
        if top_doc and q_tokens:
            doc_blob = f"{top_doc.get('title', '')} {top_doc.get('section', '')} {top_doc.get('excerpt', '')}".lower()
            matched_tokens = sum(1 for t in q_tokens if t in doc_blob)
            match_ratio = matched_tokens / len(q_tokens)
        else:
            matched_tokens = 0
            match_ratio = 0.0

        if not top_doc or (matched_tokens < 2 and match_ratio < 0.35):
            refusal_msg = (
                "I do not have sufficient verified evidence in the BigBachat regulatory "
                "knowledge base to answer this question reliably."
            )
            return {
                "reply": refusal_msg,
                "text": refusal_msg,
                "sources": [],
                "isInsufficient": True,
                "suggestedFollowUps": [
                    "What causes peak electricity demand?",
                    "What are the smart meter voltage and power factor limits?",
                ],
                "liveContext": {
                    "currentDemand": str(current_demand),
                    "expectedDemand": str(expected_demand),
                    "deviation": str(deviation),
                },
                "modelUsed": "local-fallback",
            }

        grounded_reply = (
            f"### ⚡ Verified Knowledge Base Summary\n"
            f"Based on **{top_doc['title']}** ({top_doc['section']}) [{top_doc['id']}]:\n\n"
            f"• **Key Finding**: {top_doc['excerpt']}\n"
            f"• **Live Telemetry Context**: {current_demand} vs baseline {expected_demand} ({deviation})."
        )
        return {
            "reply": grounded_reply,
            "text": grounded_reply,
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
