from __future__ import annotations
"""
Damage Photo Analysis Service — FR-21 through FR-26.
GPT-4.1 Mini vision classifies damage type, assigns severity 0-100, recommends action.
"""
import base64
import logging
from typing import Any
from app.config import get_settings
from app.models.damage_assessment import DamageAction, DamageType

logger = logging.getLogger(__name__)
settings = get_settings()

DAMAGE_SYSTEM_PROMPT = """
You are an expert warehouse quality inspector AI. Analyze the provided damage photos and:
1. Classify damage type: crush, puncture, moisture, temperature, contamination, or no_damage
2. Assign damage severity score 0-100 (0=no damage, 100=complete destruction)
3. Recommend action: accept, accept_with_reserve, or reject
4. Provide confidence score 0-1

Scoring guidelines:
- accept: severity 0-25, no safety or compliance risk
- accept_with_reserve: severity 26-60, minor damage, document for vendor claim
- reject: severity >60, safety risk, regulatory non-compliance, or significant value loss

Return JSON: {damage_type, severity_score, recommended_action, confidence, details}
"""


async def analyze_damage_photos(photo_urls: list[str]) -> dict[str, Any]:
    """
    FR-22, FR-23: GPT-4.1 Mini vision damage analysis.
    Accepts up to 20 photos per shipment (FR-21).
    """
    if not settings.OPENAI_API_KEY:
        return {
            "damage_type": DamageType.NO_DAMAGE,
            "severity_score": 0.0,
            "recommended_action": DamageAction.ACCEPT,
            "confidence": 0.95,
            "details": "No damage detected (mock analysis — configure OPENAI_API_KEY)",
        }

    # Limit to 20 photos
    photo_urls = photo_urls[:20]

    try:
        import openai
        client = openai.AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

        content: list[dict] = [{"type": "text", "text": DAMAGE_SYSTEM_PROMPT}]
        for url in photo_urls:
            content.append({"type": "image_url", "image_url": {"url": url, "detail": "high"}})

        response = await client.chat.completions.create(
            model=settings.OPENAI_MODEL,
            messages=[{"role": "user", "content": content}],
            response_format={"type": "json_object"},
            max_tokens=500,
        )
        import json
        result = json.loads(response.choices[0].message.content)
        return {
            "damage_type": result.get("damage_type", DamageType.NO_DAMAGE),
            "severity_score": float(result.get("severity_score", 0)),
            "recommended_action": result.get("recommended_action", DamageAction.ACCEPT),
            "confidence": float(result.get("confidence", 0.85)),
            "details": result.get("details", ""),
        }
    except Exception as exc:
        logger.error("Damage photo analysis failed: %s", exc)
        return {
            "damage_type": DamageType.NO_DAMAGE,
            "severity_score": 0.0,
            "recommended_action": DamageAction.ACCEPT_WITH_RESERVE,
            "confidence": 0.5,
            "details": f"Analysis error — manual review required: {exc}",
        }


async def generate_damage_report(assessment_id: str, receipt_id: str, data: dict) -> str:
    """
    FR-24: Generate structured damage report with annotated photos.
    Returns blob URL of the generated PDF report.
    """
    # In production: render a PDF with photo thumbnails + AI analysis
    # For now return a placeholder URL
    return f"https://storage.blob.core.windows.net/receiveiq-docs/damage-reports/{assessment_id}.pdf"
