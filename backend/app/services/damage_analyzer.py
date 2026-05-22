from __future__ import annotations
import base64, json
from typing import Any
from openai import AsyncOpenAI
from app.config import get_settings

settings = get_settings()
_client: AsyncOpenAI | None = None


def _get_client() -> AsyncOpenAI:
    global _client
    if _client is None:
        _client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
    return _client


def _severity_to_action(severity_score: float) -> str:
    if severity_score <= 30:
        return "accept"
    elif severity_score <= 70:
        return "accept_with_reserve"
    return "reject"


async def analyze_damage_photos(
    photo_urls: list[str],
    shipment_context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Use GPT-4.1 Mini to analyze damage photos.
    Returns: damage_type, severity_score (0-100), recommended_action, reasoning.
    """
    if not photo_urls and not shipment_context:
        return {
            "damage_type": "none",
            "severity_score": 0.0,
            "recommended_action": "accept",
            "gpt_reasoning": "No photos provided",
            "insurance_claim_eligible": "false",
        }

    system = """You are a warehouse quality inspector AI specializing in inbound damage assessment.

Analyze the shipment damage and return a JSON object:
{
  "damage_type": "none|crush|puncture|moisture|temperature|contamination|other",
  "severity_score": 0-100,
  "recommended_action": "accept|accept_with_reserve|reject",
  "gpt_reasoning": "Detailed assessment...",
  "insurance_claim_eligible": true/false,
  "affected_skus": ["SKU001", ...],
  "estimated_affected_qty": null or number
}

Severity scale:
- 0-30: Minor cosmetic damage → accept
- 31-70: Moderate damage, product integrity uncertain → accept_with_reserve
- 71-100: Severe damage, product unusable or safety risk → reject

Insurance eligibility: true if severity > 50 or damage type is crush/puncture/contamination."""

    messages: list[dict] = [{"role": "system", "content": system}]

    user_content: list[dict] = []
    if shipment_context:
        user_content.append({"type": "text", "text": f"Shipment context: {json.dumps(shipment_context)}"})

    if photo_urls:
        user_content.append({"type": "text", "text": f"Analyzing {len(photo_urls)} damage photo(s):"})
        for url in photo_urls[:5]:  # cap at 5 photos per GPT call
            if url.startswith("data:"):
                user_content.append({"type": "image_url", "image_url": {"url": url}})
            else:
                user_content.append({"type": "text", "text": f"[Photo URL: {url}]"})
    else:
        user_content.append({"type": "text", "text": "No photos available. Assess based on context only."})

    messages.append({"role": "user", "content": user_content})

    response = await _get_client().chat.completions.create(
        model=settings.OPENAI_MODEL,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.1,
        max_tokens=500,
    )
    data = json.loads(response.choices[0].message.content)
    # Normalize action based on severity
    score = float(data.get("severity_score", 0))
    data["recommended_action"] = _severity_to_action(score)
    data["insurance_claim_eligible"] = "true" if data.get("insurance_claim_eligible") else "false"
    return data
