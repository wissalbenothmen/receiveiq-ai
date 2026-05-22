"""Phase E test for ReceiveIQ — voice-records list endpoint."""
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


async def _seed_receipt(auth_client) -> str:
    res = await auth_client.post("/api/v1/receipts", json={"dock_id": "DOCK-VR"})
    assert res.status_code == 201, res.text
    return res.json()["id"]


async def test_voice_records_returns_persisted_transcript(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    # Upload a voice inspection so a record exists
    up = await auth_client.post(
        f"/api/v1/receipts/{receipt_id}/voice-inspection",
        files={"file": ("inspection.wav", b"\x00fake", "audio/wav")},
    )
    assert up.status_code == 201, up.text

    res = await auth_client.get(f"/api/v1/receipts/{receipt_id}/voice-records")
    assert res.status_code == 200, res.text
    body = res.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    rec = body[0]
    assert rec["voice_transcript"]
    assert rec["transcript_status"] == "completed"
    assert rec["created_at"] is not None


async def test_voice_records_empty_when_no_inspection(auth_client):
    receipt_id = await _seed_receipt(auth_client)
    res = await auth_client.get(f"/api/v1/receipts/{receipt_id}/voice-records")
    assert res.status_code == 200
    assert res.json() == []


async def test_voice_records_unknown_receipt_404(auth_client):
    res = await auth_client.get(f"/api/v1/receipts/{uuid.uuid4()}/voice-records")
    assert res.status_code == 404
