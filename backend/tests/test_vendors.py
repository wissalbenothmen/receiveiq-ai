from __future__ import annotations
import pytest


@pytest.mark.asyncio
async def test_create_vendor(auth_client):
    res = await auth_client.post("/api/v1/vendors", json={
        "name": "Acme Supplies Ltd",
        "vendor_code": "ACME-001",
        "contact_email": "vendor@acme.com",
    })
    assert res.status_code == 201
    data = res.json()
    assert data["name"] == "Acme Supplies Ltd"
    assert data["vendor_code"] == "ACME-001"


@pytest.mark.asyncio
async def test_create_vendor_duplicate_code(auth_client):
    payload = {"name": "Vendor A", "vendor_code": "DUP-001"}
    r1 = await auth_client.post("/api/v1/vendors", json=payload)
    assert r1.status_code == 201
    r2 = await auth_client.post("/api/v1/vendors", json=payload)
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_list_vendors(auth_client):
    await auth_client.post("/api/v1/vendors", json={"name": "Vendor List Test", "vendor_code": "LIST-001"})
    res = await auth_client.get("/api/v1/vendors")
    assert res.status_code == 200
    assert isinstance(res.json(), list)
    assert len(res.json()) >= 1


@pytest.mark.asyncio
async def test_get_vendor_by_id(auth_client):
    create = await auth_client.post("/api/v1/vendors", json={
        "name": "Get Test Vendor", "vendor_code": "GET-001"
    })
    vendor_id = create.json()["id"]
    get = await auth_client.get(f"/api/v1/vendors/{vendor_id}")
    assert get.status_code == 200
    assert get.json()["id"] == vendor_id


@pytest.mark.asyncio
async def test_vendor_scorecard(auth_client):
    create = await auth_client.post("/api/v1/vendors", json={
        "name": "Score Vendor", "vendor_code": "SCORE-001"
    })
    vendor_id = create.json()["id"]
    score = await auth_client.get(f"/api/v1/vendors/{vendor_id}/scorecard")
    assert score.status_code == 200
    data = score.json()
    assert "vendor_id" in data
    assert "total_shipments" in data
