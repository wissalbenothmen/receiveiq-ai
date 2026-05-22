from __future__ import annotations
import pytest
from app.services.discrepancy_engine import classify_discrepancy, summarize_shipment_discrepancies


def test_no_discrepancy():
    result = classify_discrepancy(100.0, 100.0, "SKU-001", "SKU-001")
    assert result["discrepancy_type"] == "none"
    assert result["discrepancy_severity"] == "none"
    assert result["variance_qty"] == 0.0
    assert result["variance_pct"] == 0.0


def test_minor_under_shipment():
    result = classify_discrepancy(100.0, 97.0, "SKU-001", "SKU-001")
    assert result["discrepancy_type"] == "under_shipment"
    assert result["discrepancy_severity"] == "minor"
    assert result["variance_pct"] == pytest.approx(3.0)


def test_major_under_shipment():
    result = classify_discrepancy(100.0, 88.0, "SKU-001", "SKU-001")
    assert result["discrepancy_type"] == "under_shipment"
    assert result["discrepancy_severity"] == "major"
    assert result["variance_pct"] == pytest.approx(12.0)


def test_critical_over_shipment():
    result = classify_discrepancy(100.0, 125.0, "SKU-001", "SKU-001")
    assert result["discrepancy_type"] == "over_shipment"
    assert result["discrepancy_severity"] == "critical"
    assert result["variance_pct"] == pytest.approx(25.0)


def test_wrong_sku():
    result = classify_discrepancy(100.0, 100.0, "SKU-001", "SKU-999")
    assert result["discrepancy_type"] == "wrong_sku"
    assert result["discrepancy_severity"] == "critical"


def test_zero_ordered_qty_no_crash():
    result = classify_discrepancy(0.0, 10.0, "SKU-001", "SKU-001")
    assert result["variance_pct"] == 0.0


def test_summary_all_clear():
    lines = [{"discrepancy_type": "none", "discrepancy_severity": "none"} for _ in range(5)]
    summary = summarize_shipment_discrepancies(lines)
    assert summary["discrepancy_count"] == 0
    assert summary["overall_result"] == "ACCEPTED"


def test_summary_with_critical():
    lines = [
        {"discrepancy_type": "none", "discrepancy_severity": "none"},
        {"discrepancy_type": "wrong_sku", "discrepancy_severity": "critical"},
    ]
    summary = summarize_shipment_discrepancies(lines)
    assert summary["discrepancy_count"] == 1
    assert summary["overall_result"] == "REJECTED"


def test_summary_with_major():
    lines = [
        {"discrepancy_type": "under_shipment", "discrepancy_severity": "major"},
        {"discrepancy_type": "none", "discrepancy_severity": "none"},
    ]
    summary = summarize_shipment_discrepancies(lines)
    assert summary["overall_result"] == "ACCEPTED_WITH_RESERVE"
