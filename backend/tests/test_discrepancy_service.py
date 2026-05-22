from __future__ import annotations
import pytest
from app.services.discrepancy_service import detect_quantity_discrepancies, _classify_severity
from app.models.discrepancy import DiscrepancySeverity, DiscrepancyType


def test_classify_severity():
    assert _classify_severity(25) == DiscrepancySeverity.CRITICAL
    assert _classify_severity(-22) == DiscrepancySeverity.CRITICAL
    assert _classify_severity(10) == DiscrepancySeverity.MAJOR
    assert _classify_severity(-8) == DiscrepancySeverity.MAJOR
    assert _classify_severity(2) == DiscrepancySeverity.MINOR
    assert _classify_severity(0.01) == DiscrepancySeverity.MINOR


def test_no_discrepancy_when_quantities_match():
    po = [{"sku": "SKU-A", "ordered_quantity": 100}]
    recv = [{"sku": "SKU-A", "received_quantity": 100}]
    result = detect_quantity_discrepancies(po, recv)
    assert result == []


def test_detect_over_shipment():
    po = [{"sku": "SKU-B", "ordered_quantity": 100}]
    recv = [{"sku": "SKU-B", "received_quantity": 130}]
    result = detect_quantity_discrepancies(po, recv)
    assert len(result) == 1
    assert result[0]["discrepancy_type"] == DiscrepancyType.OVER_SHIPMENT
    assert result[0]["variance_pct"] == 30.0
    assert result[0]["severity"] == DiscrepancySeverity.CRITICAL


def test_detect_under_shipment():
    po = [{"sku": "SKU-C", "ordered_quantity": 200}]
    recv = [{"sku": "SKU-C", "received_quantity": 185}]
    result = detect_quantity_discrepancies(po, recv)
    assert len(result) == 1
    assert result[0]["discrepancy_type"] == DiscrepancyType.UNDER_SHIPMENT
    assert abs(result[0]["variance_pct"]) == 7.5
    assert result[0]["severity"] == DiscrepancySeverity.MAJOR


def test_detect_sku_substitution():
    po = [{"sku": "SKU-D", "ordered_quantity": 50}]
    recv = [{"sku": "SKU-UNKNOWN", "received_quantity": 50}]
    result = detect_quantity_discrepancies(po, recv)
    assert len(result) == 1
    assert result[0]["discrepancy_type"] == DiscrepancyType.SKU_SUBSTITUTION
    assert result[0]["severity"] == DiscrepancySeverity.CRITICAL


def test_multiple_lines():
    po = [
        {"sku": "A", "ordered_quantity": 100},
        {"sku": "B", "ordered_quantity": 50},
        {"sku": "C", "ordered_quantity": 200},
    ]
    recv = [
        {"sku": "A", "received_quantity": 100},   # exact
        {"sku": "B", "received_quantity": 55},    # over by 10%
        {"sku": "C", "received_quantity": 190},   # under by 5%
    ]
    result = detect_quantity_discrepancies(po, recv)
    assert len(result) == 2  # A is exact, B and C have issues
    skus = {d["sku"] for d in result}
    assert "B" in skus
    assert "C" in skus
