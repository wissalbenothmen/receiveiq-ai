from __future__ import annotations
import math
import pytest
from datetime import datetime, timezone, timedelta
from app.services.cold_chain_service import calculate_mkt, check_temperature_excursions, check_dwell_time


def test_mkt_constant_temp():
    readings = [{"temp_c": 5.0} for _ in range(10)]
    mkt = calculate_mkt(readings)
    assert mkt is not None
    # MKT of constant temperature equals that temperature
    assert abs(mkt - 5.0) < 0.01


def test_mkt_empty_readings():
    assert calculate_mkt([]) is None


def test_mkt_no_temp_key():
    assert calculate_mkt([{"time": "2026-01-01"}]) is None


def test_excursion_detected_above_max():
    readings = [
        {"timestamp": "2026-01-01T00:00", "temp_c": 4.0},
        {"timestamp": "2026-01-01T01:00", "temp_c": 9.0},  # excursion
        {"timestamp": "2026-01-01T02:00", "temp_c": 5.0},
    ]
    result = check_temperature_excursions(readings, required_min_c=2.0, required_max_c=8.0)
    assert result["excursion_detected"] == "true"
    assert len(result["excursion_details"]) == 1
    assert result["excursion_details"][0]["violation"] == "above_max"


def test_excursion_detected_below_min():
    readings = [{"timestamp": "t", "temp_c": -5.0}]
    result = check_temperature_excursions(readings, required_min_c=2.0, required_max_c=8.0)
    assert result["excursion_detected"] == "true"
    assert result["excursion_details"][0]["violation"] == "below_min"


def test_no_excursion():
    readings = [{"timestamp": "t", "temp_c": 5.0}, {"timestamp": "t2", "temp_c": 6.0}]
    result = check_temperature_excursions(readings, required_min_c=2.0, required_max_c=8.0)
    assert result["excursion_detected"] == "false"
    assert result["min_temp_c"] == pytest.approx(5.0)
    assert result["max_temp_c"] == pytest.approx(6.0)


def test_dwell_within_limit():
    arrived = datetime.now(timezone.utc) - timedelta(minutes=60)
    result = check_dwell_time(arrived, None, max_dwell_minutes=120)
    assert result["dwell_exceeded"] == "false"
    assert 55 <= result["dwell_minutes"] <= 65


def test_dwell_exceeded():
    arrived = datetime.now(timezone.utc) - timedelta(minutes=180)
    result = check_dwell_time(arrived, None, max_dwell_minutes=120)
    assert result["dwell_exceeded"] == "true"
    assert result["dwell_minutes"] > 120
