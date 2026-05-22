from __future__ import annotations
import math
from datetime import datetime, timezone
from typing import Any

# MKT constants (pharmaceutical standard)
ACTIVATION_ENERGY = 83144.0   # J/mol
GAS_CONSTANT = 8.314          # J/mol/K


def celsius_to_kelvin(c: float) -> float:
    return c + 273.15


def calculate_mkt(readings: list[dict[str, Any]]) -> float | None:
    """
    Mean Kinetic Temperature calculation per ASTM E1112.
    readings: list of {"temp_c": float} dicts
    Returns MKT in Celsius.
    """
    temps = [r.get("temp_c") for r in readings if r.get("temp_c") is not None]
    if not temps:
        return None
    n = len(temps)
    try:
        sum_exp = sum(math.exp(-ACTIVATION_ENERGY / (GAS_CONSTANT * celsius_to_kelvin(t))) for t in temps)
        mkt_k = -ACTIVATION_ENERGY / (GAS_CONSTANT * math.log(sum_exp / n))
        return round(mkt_k - 273.15, 2)
    except (ValueError, ZeroDivisionError, OverflowError):
        return None


def check_temperature_excursions(
    readings: list[dict[str, Any]],
    required_min_c: float,
    required_max_c: float,
) -> dict[str, Any]:
    """
    Check each reading against GDP compliance range.
    Returns: excursion_detected, excursion_details list, min_temp_c, max_temp_c.
    """
    excursions = []
    temps = []
    for r in readings:
        t = r.get("temp_c")
        if t is None:
            continue
        temps.append(t)
        if t < required_min_c or t > required_max_c:
            excursions.append({
                "timestamp": r.get("timestamp"),
                "temp_c": t,
                "violation": "below_min" if t < required_min_c else "above_max",
                "delta": round(t - required_min_c if t < required_min_c else t - required_max_c, 2),
            })

    return {
        "excursion_detected": "true" if excursions else "false",
        "excursion_details": excursions,
        "min_temp_c": min(temps) if temps else None,
        "max_temp_c": max(temps) if temps else None,
        "mean_kinetic_temp_c": calculate_mkt(readings),
    }


def check_dwell_time(arrived_at: datetime, unloaded_at: datetime | None, max_dwell_minutes: int) -> dict[str, Any]:
    """Check if shipment exceeded maximum dwell time from arrival to unload."""
    if unloaded_at is None:
        end = datetime.now(timezone.utc)
    else:
        end = unloaded_at if unloaded_at.tzinfo else unloaded_at.replace(tzinfo=timezone.utc)

    start = arrived_at if arrived_at.tzinfo else arrived_at.replace(tzinfo=timezone.utc)
    dwell_minutes = (end - start).total_seconds() / 60

    return {
        "dwell_minutes": round(dwell_minutes, 1),
        "dwell_exceeded": "true" if dwell_minutes > max_dwell_minutes else "false",
        "max_dwell_minutes": max_dwell_minutes,
    }
