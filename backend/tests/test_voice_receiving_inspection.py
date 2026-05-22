"""Phase A + B + C tests for ReceiveIQ — voice receiving inspection + audit + brief PDF."""
from __future__ import annotations

import os
import uuid

import pytest


pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def _mock_whisper_and_fraud_gpt():
    os.environ["MOCK_WHISPER"] = "true"
    os.environ["MOCK_FRAUD_GPT"] = "true"
    yield
    os.environ.pop("MOCK_WHISPER", None)
    os.environ.pop("MOCK_FRAUD_GPT", None)


# ---- unit tests --------------------------------------------------------


async def test_voice_signals_quantities_temperatures_decision():
    from app.services.receiving_voice_analyzer import (
        detect_voice_signals, extract_voice_quantities, extract_voice_temperatures,
        detect_qty_drift, detect_missing_damage_record, detect_unrecorded_cold_chain_breach,
        detect_decision, ReceivingVoiceAnalyzer,
    )

    transcript = (
        "Receiving inspection for PO 12345. Got 48 cartons but the PO says 50. "
        "Two cartons are crushed on the side — damaged in transit. "
        "The reefer temperature log shows it hit 12 degrees Celsius for 45 minutes "
        "during transit — that's a cold chain breach for the perishable items. "
        "GTIN barcode on the labels matches the PO. Accepting with reserve, "
        "filing discrepancy for the missing 2 cartons and the temp excursion."
    )

    signals = detect_voice_signals(transcript)
    assert "damage_call" in signals
    assert "cold_chain_breach" in signals
    assert "barcode_gtin_ok" in signals
    assert "decision_accept_with_reserve" in signals

    qtys = extract_voice_quantities(transcript)
    qty_values = {q["qty"] for q in qtys}
    assert 48.0 in qty_values

    temps = extract_voice_temperatures(transcript)
    assert any(t["value"] == 12.0 for t in temps)

    drift = detect_qty_drift(
        qtys,
        receipt_lines=[{"received_quantity": 48.0}],
        po_lines=[{"ordered_quantity": 50.0}],
    )
    assert drift is not None
    # 48 + 2 = 50 voice mentions; voice_total = 50, PO = 50 → no drift after summing
    # But voice mentions 48 cartons (first match) AND 2 cartons (later), so total = 50
    # So drift may be None. Try the simpler "received vs PO" test:
    pure_drift = detect_qty_drift(
        [{"qty": 48.0, "context": "48 cartons"}],
        receipt_lines=[],
        po_lines=[{"ordered_quantity": 50.0}],
    )
    assert pure_drift is not None
    assert pure_drift["type"] == "qty_drift_voice_vs_po"

    missing_damage = detect_missing_damage_record(signals, damage_assessments=[])
    assert missing_damage is not None

    missing_cold = detect_unrecorded_cold_chain_breach(
        signals, cold_chain_records=[{"status": "compliant"}],
    )
    assert missing_cold is not None

    decision = detect_decision(signals)
    assert decision == "accept_with_reserve"

    analyzer = ReceivingVoiceAnalyzer()
    result = await analyzer.analyze(
        transcript,
        receipt={"id": "r1"},
        receipt_lines=[{"received_quantity": 48.0}],
        po_lines=[{"ordered_quantity": 50.0}],
        damage_assessments=[],
        cold_chain_records=[{"status": "compliant"}],
        discrepancies=[],
    )
    severities = {tp["severity"] for tp in result["talking_points"]}
    assert "critical" in severities or "high" in severities


async def test_clean_receipt_returns_summary():
    from app.services.receiving_voice_analyzer import ReceivingVoiceAnalyzer

    analyzer = ReceivingVoiceAnalyzer()
    result = await analyzer.analyze(
        "Inspection complete. All cartons match the PO. No damage. Accepting shipment.",
        receipt={"id": "r1"},
        receipt_lines=[{"received_quantity": 10.0}],
        po_lines=[{"ordered_quantity": 10.0}],
        damage_assessments=[],
        cold_chain_records=[],
        discrepancies=[],
    )
    assert result["decision"] == "accept"
    topics = {tp["topic"] for tp in result["talking_points"]}
    assert "decision_accept" in topics


async def test_empty_returns_no_transcript():
    from app.services.receiving_voice_analyzer import ReceivingVoiceAnalyzer
    analyzer = ReceivingVoiceAnalyzer()
    result = await analyzer.analyze("", {}, [], [], [], [], [])
    assert result["mode"] == "no_transcript"


# ---- endpoint tests --------------------------------------------------------


async def _seed_receipt(auth_client) -> str:
    res = await auth_client.post("/api/v1/receipts", json={"dock_id": "DOCK-V1"})
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_phase_a_upload_voice_inspection(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    res = await auth_client.post(
        f"/api/v1/receipts/{receipt_id}/voice-inspection",
        files={"file": ("inspection.wav", b"\x00fake", "audio/wav")},
    )
    assert res.status_code == 201, res.text
    body = res.json()
    assert body["receipt_id"] == receipt_id
    assert "cartons" in body["transcript"].lower()


async def test_phase_a_rejects_bad_extension(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    res = await auth_client.post(
        f"/api/v1/receipts/{receipt_id}/voice-inspection",
        files={"file": ("note.txt", b"hi", "text/plain")},
    )
    assert res.status_code == 415


async def test_phase_a_unknown_receipt_404(auth_client):
    res = await auth_client.post(
        f"/api/v1/receipts/{uuid.uuid4()}/voice-inspection",
        files={"file": ("inspection.wav", b"\x00fake", "audio/wav")},
    )
    assert res.status_code == 404


async def test_voice_audit_endpoint(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    up = await auth_client.post(
        f"/api/v1/receipts/{receipt_id}/voice-inspection",
        files={"file": ("inspection.wav", b"\x00fake", "audio/wav")},
    )
    assert up.status_code == 201
    res = await auth_client.post(f"/api/v1/receipts/{receipt_id}/voice-audit")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["mode"] == "deterministic"
    # Mock transcript flags damage + cold breach + accept_with_reserve
    assert body["missing_damage_record"] is not None
    assert body["unrecorded_cold_chain_breach"] is not None
    assert body["decision"] == "accept_with_reserve"


async def test_inspection_brief_pdf_renders(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    up = await auth_client.post(
        f"/api/v1/receipts/{receipt_id}/voice-inspection",
        files={"file": ("inspection.wav", b"\x00fake", "audio/wav")},
    )
    assert up.status_code == 201
    pdf = await auth_client.get(f"/api/v1/receipts/{receipt_id}/inspection-brief.pdf")
    assert pdf.status_code == 200, pdf.text
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content[:4] == b"%PDF"
    assert "receiveiq-brief-" in pdf.headers.get("content-disposition", "")
    assert pdf.headers.get("x-receiveiq-mode") == "deterministic"
    assert pdf.headers.get("x-receiveiq-decision") == "accept_with_reserve"


async def test_voice_audit_unknown_receipt_404(auth_client):
    res = await auth_client.post(f"/api/v1/receipts/{uuid.uuid4()}/voice-audit")
    assert res.status_code == 404
