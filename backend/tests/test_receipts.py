from __future__ import annotations
import pytest


@pytest.mark.asyncio
async def test_create_receipt(auth_client):
    res = await auth_client.post("/api/v1/receipts", json={"dock_id": "DOCK-01"})
    assert res.status_code == 201
    data = res.json()
    assert data["status"] == "pending"
    assert data["receipt_number"].startswith("RCV-")
    assert data["dock_id"] == "DOCK-01"


@pytest.mark.asyncio
async def test_list_receipts(auth_client):
    # Create a few receipts
    for i in range(3):
        await auth_client.post("/api/v1/receipts", json={"dock_id": f"DOCK-0{i}"})
    res = await auth_client.get("/api/v1/receipts")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
    assert len(res.json()) >= 3


@pytest.mark.asyncio
async def test_get_receipt_by_id(auth_client):
    create = await auth_client.post("/api/v1/receipts", json={})
    assert create.status_code == 201
    receipt_id = create.json()["id"]

    get = await auth_client.get(f"/api/v1/receipts/{receipt_id}")
    assert get.status_code == 200
    assert get.json()["id"] == receipt_id


@pytest.mark.asyncio
async def test_receipt_not_found(auth_client):
    res = await auth_client.get("/api/v1/receipts/00000000-0000-0000-0000-000000000000")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_update_receipt_status(auth_client):
    create = await auth_client.post("/api/v1/receipts", json={})
    rid = create.json()["id"]

    patch = await auth_client.patch(
        f"/api/v1/receipts/{rid}/status",
        params={"new_status": "ocr_complete"},
    )
    assert patch.status_code == 200
    assert patch.json()["status"] == "ocr_complete"
