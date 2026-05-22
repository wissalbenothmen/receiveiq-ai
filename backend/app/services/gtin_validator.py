from __future__ import annotations


def _luhn_check(barcode: str) -> bool:
    """GS1 check digit validation using mod-10 algorithm."""
    if not barcode.isdigit():
        return False
    digits = [int(d) for d in barcode]
    check = digits.pop()
    # Multiply alternating digits by 3 (from right, starting at position before check digit)
    total = 0
    for i, d in enumerate(reversed(digits)):
        total += d * 3 if i % 2 == 0 else d
    computed = (10 - (total % 10)) % 10
    return computed == check


def validate_gtin(gtin: str) -> dict:
    """Validate GTIN-8, GTIN-12, GTIN-13, or GTIN-14."""
    cleaned = gtin.strip().lstrip("0" * max(0, len(gtin) - 14))
    padded = gtin.strip().zfill(14)

    valid_lengths = {8, 12, 13, 14}
    stripped = gtin.strip()
    if len(stripped) not in valid_lengths:
        return {"valid": False, "error": f"Invalid length {len(stripped)}, expected 8/12/13/14"}

    if _luhn_check(stripped):
        return {"valid": True, "gtin": stripped, "type": f"GTIN-{len(stripped)}"}
    return {"valid": False, "error": "Check digit mismatch", "gtin": stripped}


def validate_sscc(sscc: str) -> dict:
    """Validate SSCC-18 barcode."""
    stripped = sscc.strip()
    if len(stripped) != 18 or not stripped.isdigit():
        return {"valid": False, "error": "SSCC must be 18 digits"}
    if _luhn_check(stripped):
        return {"valid": True, "sscc": stripped}
    return {"valid": False, "error": "Check digit mismatch", "sscc": stripped}
