from __future__ import annotations
import pytest
import uuid
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_register_and_login(client: AsyncClient):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "newclerk@example.com",
        "password": "secure123",
        "full_name": "New Clerk",
        "role": "clerk",
    })
    assert resp.status_code == 201
    assert resp.json()["email"] == "newclerk@example.com"

    login_resp = await client.post("/api/v1/auth/login",
        data={"username": "newclerk@example.com", "password": "secure123"})
    assert login_resp.status_code == 200
    assert "access_token" in login_resp.json()


@pytest.mark.asyncio
async def test_me_endpoint(client: AsyncClient, clerk_token: str):
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {clerk_token}"})
    assert resp.status_code == 200
    assert resp.json()["role"] == "clerk"


@pytest.mark.asyncio
async def test_create_shipment(client: AsyncClient, clerk_token: str):
    resp = await client.post("/api/v1/shipments", json={
        "dock_id": str(uuid.uuid4()),
        "vendor_id": str(uuid.uuid4()),
        "carrier_name": "FedEx Freight",
        "bol_number": "BOL-2026-001",
    }, headers={"Authorization": f"Bearer {clerk_token}"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["shipment_number"].startswith("RCV-")
    assert data["status"] == "scheduled"
    return data


@pytest.mark.asyncio
async def test_list_shipments(client: AsyncClient, clerk_token: str):
    resp = await client.get("/api/v1/shipments", headers={"Authorization": f"Bearer {clerk_token}"})
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_shipment_not_found(client: AsyncClient, clerk_token: str):
    resp = await client.get(f"/api/v1/shipments/{uuid.uuid4()}",
                            headers={"Authorization": f"Bearer {clerk_token}"})
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_unauthenticated(client: AsyncClient):
    resp = await client.get("/api/v1/shipments")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_analytics_dashboard(client: AsyncClient, clerk_token: str):
    resp = await client.get("/api/v1/analytics/dashboard",
                            headers={"Authorization": f"Bearer {clerk_token}"})
    assert resp.status_code == 200
    data = resp.json()
    assert "total_receipts" in data
    assert "discrepancy_rate_pct" in data
    assert "critical_discrepancies" in data
    assert "cold_chain_excursions" in data
    assert "receipts_by_status" in data
    assert "generated_at" in data


@pytest.mark.asyncio
async def test_create_vendor(client: AsyncClient, manager_token: str):
    resp = await client.post("/api/v1/vendors", json={
        "vendor_code": "VND-TEST-001",
        "name": "Test Supplier Inc",
        "contact_email": "supplier@test.com",
    }, headers={"Authorization": f"Bearer {manager_token}"})
    assert resp.status_code == 201
    assert resp.json()["vendor_code"] == "VND-TEST-001"


@pytest.mark.asyncio
async def test_duplicate_vendor_code(client: AsyncClient, manager_token: str):
    await client.post("/api/v1/vendors", json={
        "vendor_code": "VND-DUP-001", "name": "Supplier A"},
        headers={"Authorization": f"Bearer {manager_token}"})
    resp = await client.post("/api/v1/vendors", json={
        "vendor_code": "VND-DUP-001", "name": "Supplier B"},
        headers={"Authorization": f"Bearer {manager_token}"})
    assert resp.status_code == 409
