from __future__ import annotations
from typing import Any
from app.config import get_settings

settings = get_settings()


def classify_discrepancy(
    ordered_qty: float,
    received_qty: float,
    ordered_sku: str,
    received_sku: str,
) -> dict[str, Any]:
    """
    Compare ordered vs received quantities/SKUs and return:
    - discrepancy_type: none/over_shipment/under_shipment/substitution/wrong_sku
    - discrepancy_severity: none/minor/major/critical
    - variance_qty, variance_pct
    """
    variance_qty = received_qty - ordered_qty
    variance_pct = abs(variance_qty / ordered_qty * 100) if ordered_qty > 0 else 0.0

    # SKU mismatch check
    if ordered_sku.strip().upper() != received_sku.strip().upper():
        return {
            "discrepancy_type": "wrong_sku",
            "discrepancy_severity": "critical",
            "variance_qty": variance_qty,
            "variance_pct": round(variance_pct, 2),
        }

    if variance_qty == 0:
        return {
            "discrepancy_type": "none",
            "discrepancy_severity": "none",
            "variance_qty": 0.0,
            "variance_pct": 0.0,
        }

    disc_type = "over_shipment" if variance_qty > 0 else "under_shipment"

    if variance_pct >= settings.DISCREPANCY_CRITICAL_PCT:
        severity = "critical"
    elif variance_pct >= settings.DISCREPANCY_MAJOR_PCT:
        severity = "major"
    else:
        severity = "minor"

    return {
        "discrepancy_type": disc_type,
        "discrepancy_severity": severity,
        "variance_qty": round(variance_qty, 3),
        "variance_pct": round(variance_pct, 2),
    }


def summarize_shipment_discrepancies(lines: list[dict[str, Any]]) -> dict[str, Any]:
    """Aggregate discrepancy summary across all receiving lines."""
    total = len(lines)
    by_severity = {"none": 0, "minor": 0, "major": 0, "critical": 0}
    by_type = {"none": 0, "over_shipment": 0, "under_shipment": 0, "substitution": 0, "wrong_sku": 0, "damaged": 0}

    for line in lines:
        sev = line.get("discrepancy_severity", "none")
        typ = line.get("discrepancy_type", "none")
        by_severity[sev] = by_severity.get(sev, 0) + 1
        by_type[typ] = by_type.get(typ, 0) + 1

    discrepancy_count = total - by_severity.get("none", 0)
    return {
        "total_lines": total,
        "discrepancy_count": discrepancy_count,
        "by_severity": by_severity,
        "by_type": by_type,
        "overall_result": _overall_result(by_severity),
    }


def _overall_result(by_severity: dict) -> str:
    if by_severity.get("critical", 0) > 0:
        return "REJECTED"
    if by_severity.get("major", 0) > 0:
        return "ACCEPTED_WITH_RESERVE"
    if by_severity.get("minor", 0) > 0:
        return "ACCEPTED_WITH_RESERVE"
    return "ACCEPTED"
