from __future__ import annotations
from datetime import date, timedelta
from typing import Any
from app.config import get_settings

settings = get_settings()


def score_to_tier(score: float) -> str:
    if score >= 90:
        return "A"
    elif score >= 75:
        return "B"
    elif score >= 60:
        return "C"
    elif score >= 40:
        return "D"
    return "F"


def calculate_composite_score(
    on_time: bool,
    qty_accuracy: float,
    label_compliance: float,
    damage_rate: float,
) -> float:
    """
    Weighted composite vendor compliance score (0-100).
    Weights: on_time 40%, qty_accuracy 30%, label_compliance 20%, damage 10% (inverted)
    """
    s = settings
    on_time_score = 100.0 if on_time else 0.0
    damage_score = max(0.0, 100.0 - damage_rate)

    composite = (
        on_time_score * s.VENDOR_WEIGHT_ON_TIME
        + qty_accuracy * s.VENDOR_WEIGHT_QTY_ACCURACY
        + label_compliance * s.VENDOR_WEIGHT_LABEL_COMPLIANCE
        + damage_score * s.VENDOR_WEIGHT_DAMAGE_RATE
    )
    return round(min(100.0, max(0.0, composite)), 2)


def calculate_rolling_vendor_score(compliance_records: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Calculate 90-day rolling vendor compliance score from list of compliance records.
    Each record: {on_time_delivery, qty_accuracy_score, label_compliance_score, damage_rate}
    """
    if not compliance_records:
        return {"composite_score": 100.0, "tier": "A", "record_count": 0}

    n = len(compliance_records)
    on_time_count = sum(1 for r in compliance_records if r.get("on_time_delivery") in ("true", True))
    avg_qty = sum(r.get("qty_accuracy_score", 100.0) for r in compliance_records) / n
    avg_label = sum(r.get("label_compliance_score", 100.0) for r in compliance_records) / n
    avg_damage = sum(r.get("damage_rate", 0.0) for r in compliance_records) / n
    on_time_pct = (on_time_count / n) * 100

    composite = calculate_composite_score(
        on_time=on_time_pct >= 90,  # ≥90% on-time → counts as on-time
        qty_accuracy=avg_qty,
        label_compliance=avg_label,
        damage_rate=avg_damage,
    )
    # Override on_time score to use continuous %
    s = settings
    composite = round(
        on_time_pct * s.VENDOR_WEIGHT_ON_TIME
        + avg_qty * s.VENDOR_WEIGHT_QTY_ACCURACY
        + avg_label * s.VENDOR_WEIGHT_LABEL_COMPLIANCE
        + max(0.0, 100.0 - avg_damage) * s.VENDOR_WEIGHT_DAMAGE_RATE,
        2,
    )
    return {
        "composite_score": composite,
        "tier": score_to_tier(composite),
        "record_count": n,
        "on_time_pct": round(on_time_pct, 1),
        "avg_qty_accuracy": round(avg_qty, 1),
        "avg_label_compliance": round(avg_label, 1),
        "avg_damage_rate": round(avg_damage, 2),
    }
