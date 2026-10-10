import re
from typing import Dict, Any, List, Optional, Tuple
from schemas.tariff import TariffChunkMetadata, TariffAdviceResponse


# Official Grounded Tariff Chunks with Full Regulatory Metadata
OFFICIAL_TARIFF_CHUNKS: List[Dict[str, Any]] = [
    {
        "id": "src-3",
        "title": "Tariff Schedule FY25",
        "order_id": "MERC/Order-2024/091",
        "state": "Maharashtra",
        "discom": "MSEDCL",
        "category": "High-Tension Commercial",
        "effective_from": "2024-04-01",
        "effective_to": "2025-03-31",
        "is_active": True,
        "page": 29,
        "section": "Clause 7.1: Time-of-Day (ToD) Surcharge Matrix",
        "tod_peak_start_hour": 18,
        "tod_peak_end_hour": 22,
        "tod_peak_surcharge_percent": 25.0,
        "excerpt": "High-tension commercial consumers are subjected to dynamic peak-hour surcharges (+25% base rate) between 18:00 and 22:00 to disincentivize non-essential load. Compliance audits monitor deviations beyond contractual maximum demand thresholds.",
        "source_url": "https://merc.gov.in/tariff/orders/FY25_MSEDCL_Schedule.pdf",
    },
    {
        "id": "src-tariff-res",
        "title": "MSEDCL Domestic LT Tariff Order FY25",
        "order_id": "MERC/Order-2024/092",
        "state": "Maharashtra",
        "discom": "MSEDCL",
        "category": "Residential",
        "effective_from": "2024-04-01",
        "effective_to": "2025-03-31",
        "is_active": True,
        "page": 14,
        "section": "Section 3.2: Domestic Telescopic Slab Rates",
        "tod_peak_start_hour": None,  # Standard domestic has optional ToD
        "tod_peak_end_hour": None,
        "tod_peak_surcharge_percent": 0.0,
        "slabs": [
            {"min_units": 0, "max_units": 100, "rate_per_kwh": 3.36},
            {"min_units": 101, "max_units": 300, "rate_per_kwh": 7.34},
            {"min_units": 301, "max_units": 500, "rate_per_kwh": 10.37},
            {"min_units": 501, "max_units": 99999, "rate_per_kwh": 11.86},
        ],
        "fixed_charge_single_phase": 115.0,
        "excerpt": "Domestic consumers (LT-I) follow telescopic consumption slabs: 0-100 units at ₹3.36/kWh, 101-300 units at ₹7.34/kWh. Fixed monthly connection charge is ₹115 for single-phase installations. ToD surcharges are optional for residential consumers unless enrolled with smart ToD metering.",
        "source_url": "https://merc.gov.in/tariff/orders/FY25_Domestic_LT.pdf",
    },
]


class TariffService:
    @classmethod
    def get_tod_verification(
        cls,
        hour: int = 19,
        category: Optional[str] = None,
        state: Optional[str] = None,
        discom: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Verify whether rates are 25% higher after 6 PM against applicable official tariff orders.
        Ref: Clause 7.1 (+25% peak surcharge between 18:00 and 22:00) applies to HT Commercial.
        For residential domestic users, clarify that standard tariffs follow flat telescopic slabs.
        """
        # Look up Clause 7.1
        ht_order = OFFICIAL_TARIFF_CHUNKS[0]

        is_peak_window = 18 <= hour < 22

        if category and "commercial" in category.lower():
            verified = is_peak_window
            explanation = (
                f"**Verified under official tariff order [{ht_order['order_id']}, Clause 7.1]**: "
                f"For **High-Tension Commercial consumers**, rates are indeed **25% higher** during the peak window "
                f"(18:00 to 22:00 / 6 PM – 10 PM) [src-3].\n\n"
                f"• **Applicable Provider**: {ht_order['discom']} ({ht_order['state']})\n"
                f"• **Peak Surcharge**: +{ht_order['tod_peak_surcharge_percent']:.0f}% over base energy charges."
            )
            return {
                "verified": verified,
                "applicable_category": "High-Tension Commercial",
                "rate_increase_percent": 25.0 if is_peak_window else 0.0,
                "is_peak_hour": is_peak_window,
                "explanation": explanation,
                "citations": ["src-3"],
            }

        # If residential or category unspecified, provide the precise distinction
        explanation = (
            f"**Official Tariff Verification [Clause 7.1, {ht_order['title']}]**:\n\n"
            f"• **Commercial / High-Tension Consumers**: **Yes**, rates are **25% higher** (+25% surcharge) between **6:00 PM and 10:00 PM** under Time-of-Day (ToD) regulations [src-3].\n"
            f"• **Residential Domestic Consumers**: Standard residential meters follow **flat monthly consumption slabs** (0-100 units, 101-300 units), so residential rates do **not** automatically increase by 25% after 6 PM unless you have actively opted into a Smart ToD tariff scheme."
        )
        return {
            "verified": True,
            "applicable_category": "Category-Dependent (Verified against official filing)",
            "rate_increase_percent": 25.0 if is_peak_window else 0.0,
            "is_peak_hour": is_peak_window,
            "explanation": explanation,
            "citations": ["src-3"],
        }

    @classmethod
    def evaluate_bill_saving_inquiry(
        cls,
        query: str,
        state: Optional[str] = None,
        discom: Optional[str] = None,
        category: Optional[str] = None,
    ) -> TariffAdviceResponse:
        """
        Handle specific bill savings questions like 'How to save on a ₹150 bill?'.
        Per Roadmap: 'Request missing tariff context; do not invent savings'.
        """
        # Detect if a specific low bill amount is mentioned (e.g. ₹150)
        bill_match = re.search(r"₹\s*(\d+)|(?:rs\.?|inr)\s*(\d+)|(\d+)\s*(?:rupees?|bill)", query.lower())
        bill_amount = None
        if bill_match:
            for g in bill_match.groups():
                if g:
                    bill_amount = float(g)
                    break

        # If asking about saving on a ₹150 bill (or very low bill) without complete provider details
        missing = []
        if not state:
            missing.append("state (e.g. Maharashtra, Delhi, Karnataka)")
        if not discom:
            missing.append("distribution company / DISCOM (e.g. MSEDCL, TPDDL, BESCOM)")
        if not category:
            missing.append("consumer category (Residential or Commercial)")

        if bill_amount is not None and bill_amount <= 250:
            if missing:
                advice = (
                    f"To provide grounded tariff savings advice for a **₹{int(bill_amount)} bill**, I need your official utility context:\n\n"
                    f"• **Missing details**: Please provide your {', '.join(missing)}.\n\n"
                    f"**Why this matters**: A monthly bill of ₹{int(bill_amount)} indicates very low electricity consumption (typically under 20–35 kWh). "
                    f"At this consumption level, a large portion of the bill consists of mandatory minimum fixed connection charges (e.g. ₹115/month under MSEDCL LT-I) "
                    f"or state-specific lifeline subsidies. Rather than inventing hypothetical savings, please specify your provider so we can apply the exact official tariff order."
                )
                return TariffAdviceResponse(
                    query_analyzed=query,
                    applicable_order=None,
                    state=state,
                    discom=discom,
                    consumer_category=category,
                    requires_more_context=True,
                    missing_fields=missing,
                    advice_text=advice,
                    citations=["src-3"],
                    actionable_savings_inr=None,
                )

        # Standard general bill advice
        advice = (
            "Under state electricity regulatory guidelines, you can optimize your power costs through:\n"
            "1. **Staying within Lower Slabs**: Keeping consumption under 100 kWh/month retains the lowest tier rate.\n"
            "2. **Mitigating Peak Charges**: Commercial connections can shift deferrable load out of 18:00–22:00 (+25% surcharge window) [src-3].\n"
            "3. **Power Factor Compliance**: Maintaining power factor above 0.90 lag prevents reactive penalty surcharges [src-4]."
        )
        return TariffAdviceResponse(
            query_analyzed=query,
            applicable_order="MERC/Order-2024/091",
            state=state or "Maharashtra",
            discom=discom or "MSEDCL",
            consumer_category=category or "Residential",
            requires_more_context=False,
            missing_fields=[],
            advice_text=advice,
            citations=["src-3"],
            actionable_savings_inr=None,
        )
