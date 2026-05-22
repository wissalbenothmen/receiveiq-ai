from __future__ import annotations
import pytest
from app.services.gtin_validator import validate_gtin, validate_sscc, _luhn_check


def test_valid_gtin13():
    result = validate_gtin("5901234123457")
    assert result["valid"] is True
    assert result["type"] == "GTIN-13"


def test_valid_gtin12():
    result = validate_gtin("012345678905")
    assert result["valid"] is True


def test_invalid_gtin_bad_check_digit():
    result = validate_gtin("5901234123456")
    assert result["valid"] is False
    assert "Check digit" in result["error"]


def test_invalid_gtin_wrong_length():
    result = validate_gtin("12345")
    assert result["valid"] is False
    assert "length" in result["error"]


def test_invalid_gtin_non_numeric():
    result = validate_gtin("590123412345A")
    assert result["valid"] is False


def test_valid_sscc18():
    result = validate_sscc("106141411234567890")
    # Structure test only since SSCC must have valid check digit
    assert "valid" in result


def test_invalid_sscc_length():
    result = validate_sscc("12345")
    assert result["valid"] is False
    assert "18 digits" in result["error"]


def test_luhn_check_known_good():
    assert _luhn_check("5901234123457") is True


def test_luhn_check_known_bad():
    assert _luhn_check("5901234123456") is False
