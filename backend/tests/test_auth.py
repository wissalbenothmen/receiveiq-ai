from __future__ import annotations
import pytest


@pytest.mark.asyncio
async def test_register_and_login(client):
    # Register
    res = await client.post("/api/v1/auth/register", json={
        "email": "clerk@warehouse.example.com",
        "password": "Secure123!",
        "full_name": "Dock Clerk",
        "role": "clerk",
    })
    assert res.status_code == 201
    data = res.json()
    assert data["email"] == "clerk@warehouse.example.com"
    assert data["role"] == "clerk"

    # Login
    login = await client.post(
        "/api/v1/auth/login",
        data={"username": "clerk@warehouse.example.com", "password": "Secure123!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert login.status_code == 200
    assert "access_token" in login.json()


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {"email": "dup@test.ai", "password": "Pass123!", "full_name": "Dup", "role": "clerk"}
    r1 = await client.post("/api/v1/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/auth/register", json=payload)
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/v1/auth/register", json={
        "email": "wrong@test.ai", "password": "Good123!", "full_name": "User", "role": "clerk"
    })
    res = await client.post(
        "/api/v1/auth/login",
        data={"username": "wrong@test.ai", "password": "BadPass!"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_get_me(auth_client):
    res = await auth_client.get("/api/v1/auth/me")
    assert res.status_code == 200
    data = res.json()
    assert "email" in data
    assert "role" in data


@pytest.mark.asyncio
async def test_health_endpoint(client):
    res = await client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"
    assert "ReceiveIQ" in res.json()["app"]
