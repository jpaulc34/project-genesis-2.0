"""API tests for auth routes."""

import pytest

from app.core.config import settings


@pytest.mark.asyncio
async def test_login_success(client, admin_token: str):
    assert admin_token
    assert len(admin_token.split(".")) == 3


@pytest.mark.asyncio
async def test_login_invalid_credentials(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": "wrong-password"},
    )
    assert r.status_code == 401
    assert "Invalid credentials" in r.json().get("detail", "")


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "any"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_logout(client, admin_headers: dict):
    r = await client.post("/api/v1/auth/logout", headers=admin_headers)
    assert r.status_code == 200
    assert r.json().get("ok") is True


@pytest.mark.asyncio
async def test_login_returns_refresh_token(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data


@pytest.mark.asyncio
async def test_refresh_token(client):
    """Login, then exchange refresh_token for new access_token and refresh_token (rotation)."""
    login_r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert login_r.status_code == 200
    refresh_token = login_r.json().get("refresh_token")
    if not refresh_token:
        pytest.skip("Redis unavailable; refresh tokens not stored")
    r = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert r.status_code == 200, r.text
    data = r.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["access_token"] != login_r.json()["access_token"]
