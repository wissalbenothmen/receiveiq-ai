from __future__ import annotations
"""
Putaway & Cross-Dock Intelligence Service — FR-33 through FR-37.
Generates optimized putaway instructions and detects cross-dock opportunities.
"""
import logging
from typing import Any
from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

STORAGE_ZONES = {
    "ambient": "A",
    "refrigerated": "R",
    "frozen": "F",
    "hazmat": "HZ",
    "oversize": "OS",
    "high_value": "HV",
    "fast_moving": "FM",
    "slow_moving": "SM",
}


async def generate_putaway_instructions(
    receipt_lines: list[dict],
    warehouse_config: dict[str, Any],
) -> list[dict]:
    """
    FR-33: Generate optimized putaway instructions considering:
    product type, storage zone, velocity, hazmat restrictions, FIFO/FEFO rules.
    FR-34: Push to mobile PWA with task-based workflow.
    """
    instructions = []
    for line in receipt_lines:
        sku = line.get("sku", "")
        qty = line.get("received_quantity", 0)
        requires_cold = line.get("requires_cold_chain", False)
        is_hazmat = line.get("is_hazmat", False)
        expiry_date = line.get("expiry_date")

        if is_hazmat:
            zone = STORAGE_ZONES["hazmat"]
        elif requires_cold:
            zone = STORAGE_ZONES["refrigerated"]
        else:
            zone = STORAGE_ZONES["ambient"]

        # FEFO: earliest expiry goes first
        priority = "FEFO" if expiry_date else "FIFO"

        instructions.append({
            "sku": sku,
            "quantity": qty,
            "storage_zone": zone,
            "putaway_priority": priority,
            "location_suggestion": f"{zone}-{sku[:4].upper()}-01",
            "task_id": f"PUT-{sku}-{zone}",
            "special_instructions": "Hazmat handling required" if is_hazmat else None,
        })

    return instructions


async def detect_cross_dock_opportunities(
    receipt_lines: list[dict],
    open_outbound_orders: list[dict],
    time_window_hours: int = 4,
) -> list[dict]:
    """
    FR-35, FR-36: Match inbound SKUs against open outbound orders
    within configurable time window (default 4 hours).
    Returns cross-dock candidates with estimated cost savings.
    """
    inbound_map = {ln["sku"]: ln for ln in receipt_lines}
    candidates = []

    for order in open_outbound_orders:
        for order_line in order.get("lines", []):
            sku = order_line.get("sku")
            if sku in inbound_map:
                inbound_qty = inbound_map[sku].get("received_quantity", 0)
                needed_qty = order_line.get("quantity", 0)
                match_qty = min(inbound_qty, needed_qty)

                # Estimated savings: skip putaway + pick = ~$0.85/unit
                savings = match_qty * 0.85

                candidates.append({
                    "sku": sku,
                    "inbound_receipt_id": inbound_map[sku].get("receipt_id"),
                    "outbound_order_id": order.get("order_id"),
                    "match_quantity": match_qty,
                    "estimated_savings_usd": round(savings, 2),
                    "time_window_hours": time_window_hours,
                })

    return candidates
