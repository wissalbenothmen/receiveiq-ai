from __future__ import annotations
"""
Discrepancy Detection Service — FR-14 through FR-20.
Cross-references packing list quantities against PO lines,
detects over/under-shipments and substitutions using GPT-4.1 Mini.
"""
import logging
from typing import Any
from app.config import get_settings
from app.models.discrepancy import DiscrepancySeverity, DiscrepancyType

logger = logging.getLogger(__name__)
settings = get_settings()


def _classify_severity(variance_pct: float) -> DiscrepancySeverity:
    """FR-16: Critical >20%, Major 5-20%, Minor <5%."""
    abs_var = abs(variance_pct)
    if abs_var > 20:
        return DiscrepancySeverity.CRITICAL
    if abs_var >= 5:
        return DiscrepancySeverity.MAJOR
    return DiscrepancySeverity.MINOR


def detect_quantity_discrepancies(
    po_lines: list[dict], received_lines: list[dict]
) -> list[dict]:
    """
    Cross-reference received quantities vs PO quantities (FR-14, FR-15).
    Returns list of discrepancy dicts.
    """
    po_map = {ln["sku"]: ln for ln in po_lines}
    discrepancies = []

    for item in received_lines:
        sku = item["sku"]
        received_qty = float(item.get("received_quantity", 0))

        if sku not in po_map:
            # SKU substitution or unknown item
            discrepancies.append({
                "sku": sku,
                "discrepancy_type": DiscrepancyType.SKU_SUBSTITUTION,
                "severity": DiscrepancySeverity.CRITICAL,
                "expected_quantity": 0,
                "received_quantity": received_qty,
                "variance_pct": 100.0,
                "description": f"SKU '{sku}' not found in purchase order — possible substitution",
            })
            continue

        po_line = po_map[sku]
        expected_qty = float(po_line.get("ordered_quantity", 0))
        if expected_qty == 0:
            continue

        variance_pct = ((received_qty - expected_qty) / expected_qty) * 100
        if abs(variance_pct) < 0.01:
            continue

        d_type = (
            DiscrepancyType.OVER_SHIPMENT if variance_pct > 0 else DiscrepancyType.UNDER_SHIPMENT
        )
        discrepancies.append({
            "sku": sku,
            "discrepancy_type": d_type,
            "severity": _classify_severity(variance_pct),
            "expected_quantity": expected_qty,
            "received_quantity": received_qty,
            "variance_pct": round(variance_pct, 2),
            "description": (
                f"SKU '{sku}': expected {expected_qty}, received {received_qty} "
                f"({variance_pct:+.1f}%)"
            ),
        })

    return discrepancies


async def ai_analyze_discrepancies(
    discrepancies: list[dict],
    context: dict[str, Any],
) -> list[dict]:
    """
    Use GPT-4.1 Mini to enrich discrepancy analysis with natural language
    explanations and recommendations. FR-15, FR-19.
    """
    if not settings.OPENAI_API_KEY or not discrepancies:
        for d in discrepancies:
            d["ai_detection_confidence"] = 0.90
            d["ai_recommendation"] = "Route to procurement team for vendor dispute resolution."
        return discrepancies

    try:
        import openai

        client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        prompt = (
            "You are a warehouse receiving intelligence system. "
            "Analyze the following shipment discrepancies and provide:\n"
            "1. Likely root cause\n"
            "2. Recommended action\n"
            "3. Confidence score (0-1)\n\n"
            f"PO context: {context}\n\n"
            f"Discrepancies:\n{discrepancies}\n\n"
            "Return JSON array with fields: sku, root_cause, recommendation, confidence."
        )
        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            max_tokens=1000,
        )
        import json
        analysis = json.loads(response.choices[0].message.content)
        analysis_map = {item["sku"]: item for item in analysis.get("discrepancies", [])}
        for d in discrepancies:
            ai = analysis_map.get(d["sku"], {})
            d["ai_root_cause"] = ai.get("root_cause", "")
            d["ai_recommendation"] = ai.get("recommendation", "")
            d["ai_detection_confidence"] = ai.get("confidence", 0.85)
        return discrepancies
    except Exception as exc:
        logger.error("AI discrepancy analysis failed: %s", exc)
        for d in discrepancies:
            d["ai_detection_confidence"] = 0.85
        return discrepancies
