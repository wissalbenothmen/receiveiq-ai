from __future__ import annotations
import pytest
from app.services.vendor_scorer import (
    calculate_composite_score, calculate_rolling_vendor_score, score_to_tier
)


def test_perfect_score():
    score = calculate_composite_score(True, 100.0, 100.0, 0.0)
    assert score == pytest.approx(100.0)


def test_late_delivery_reduces_score():
    score = calculate_composite_score(False, 100.0, 100.0, 0.0)
    # on_time=0 → -40 from max
    assert score == pytest.approx(60.0)


def test_high_damage_rate():
    score = calculate_composite_score(True, 100.0, 100.0, 50.0)
    # damage_score = 100-50=50, weight=0.10 → -5 from max
    assert score == pytest.approx(95.0)


def test_zero_score():
    score = calculate_composite_score(False, 0.0, 0.0, 100.0)
    assert score == pytest.approx(0.0)


def test_tier_a():
    assert score_to_tier(95.0) == "A"


def test_tier_b():
    assert score_to_tier(80.0) == "B"


def test_tier_c():
    assert score_to_tier(65.0) == "C"


def test_tier_d():
    assert score_to_tier(45.0) == "D"


def test_tier_f():
    assert score_to_tier(30.0) == "F"


def test_rolling_empty_records():
    result = calculate_rolling_vendor_score([])
    assert result["composite_score"] == 100.0
    assert result["tier"] == "A"


def test_rolling_multiple_records():
    records = [
        {"on_time_delivery": "true", "qty_accuracy_score": 95.0, "label_compliance_score": 90.0, "damage_rate": 2.0},
        {"on_time_delivery": "true", "qty_accuracy_score": 85.0, "label_compliance_score": 80.0, "damage_rate": 5.0},
        {"on_time_delivery": "false", "qty_accuracy_score": 70.0, "label_compliance_score": 75.0, "damage_rate": 8.0},
    ]
    result = calculate_rolling_vendor_score(records)
    assert 0 <= result["composite_score"] <= 100
    assert result["tier"] in ("A", "B", "C", "D", "F")
    assert result["record_count"] == 3
