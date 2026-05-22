from __future__ import annotations
from datetime import datetime
from typing import Any

# Zone mapping: storage_type → location prefix
ZONE_MAP = {
    "cold": "COLD",
    "frozen": "FROZ",
    "hazmat": "HAZ",
    "ambient": "AMB",
}

# Simulated location pool by zone
LOCATION_POOL = {
    "COLD": ["COLD-A01", "COLD-A02", "COLD-B01", "COLD-B02"],
    "FROZ": ["FROZ-A01", "FROZ-A02"],
    "HAZ": ["HAZ-A01", "HAZ-B01"],
    "AMB": ["AMB-A01", "AMB-A02", "AMB-B01", "AMB-B02", "AMB-C01", "AMB-C02"],
}


def _assign_location(storage_type: str, zone_overrides: dict | None = None) -> tuple[str, str]:
    """Return (location_code, zone) for a given storage type."""
    zone_prefix = ZONE_MAP.get(storage_type, "AMB")
    pool = LOCATION_POOL.get(zone_prefix, LOCATION_POOL["AMB"])
    # In production this queries WMS for available slots; here we round-robin
    location = pool[0]
    return location, zone_prefix


def generate_putaway_instructions(
    receiving_lines: list[dict[str, Any]],
    open_outbound_skus: list[str] | None = None,
    cross_dock_window_hours: int = 4,
) -> list[dict[str, Any]]:
    """
    Generate putaway instructions applying FIFO/FEFO and cross-dock detection.
    receiving_lines: list of {sku, description, received_qty, uom, is_cold_chain, temp_min_c, temp_max_c, expiry_date, lot_number}
    open_outbound_skus: SKUs needed for outbound orders (cross-dock candidates)
    """
    instructions = []
    cross_dock_skus = set(open_outbound_skus or [])

    for line in receiving_lines:
        sku = line.get("sku", "")
        qty = line.get("received_qty", 0)
        if qty <= 0:
            continue

        is_cold = line.get("is_cold_chain") in ("true", True)
        temp_min = line.get("temp_min_c")
        temp_max = line.get("temp_max_c")

        if is_cold and temp_min is not None and temp_min < -10:
            storage_type = "frozen"
        elif is_cold:
            storage_type = "cold"
        else:
            storage_type = "ambient"

        is_cross_dock = sku.upper() in {s.upper() for s in cross_dock_skus}
        location_code, zone = _assign_location(storage_type)

        # Estimated cross-dock savings: $5 per unit (simplified)
        saving = round(qty * 5.0, 2) if is_cross_dock else None

        instructions.append({
            "sku": sku,
            "description": line.get("description", ""),
            "quantity": qty,
            "uom": line.get("uom", "EA"),
            "location_code": "XDOCK-STAGING" if is_cross_dock else location_code,
            "zone": "XDOCK" if is_cross_dock else zone,
            "storage_type": storage_type,
            "fifo_fefo_date": line.get("expiry_date"),
            "is_cross_dock": "true" if is_cross_dock else "false",
            "estimated_cost_saving": saving,
        })

    return instructions
