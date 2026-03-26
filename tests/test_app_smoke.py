"""Smoke tests: API structure and auth flow."""

import pytest


@pytest.mark.asyncio
async def test_openapi_available(client):
    r = await client.get("/openapi.json")
    assert r.status_code == 200
    data = r.json()
    assert "openapi" in data
    assert data["info"]["title"] == "RJR Autoparts API"


@pytest.mark.asyncio
async def test_docs_available_in_dev(client):
    r = await client.get("/docs")
    assert r.status_code == 200


@pytest.mark.asyncio
async def test_api_requires_auth(client):
    r = await client.get("/api/v1/dashboard/summary")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_login_missing_credentials(client):
    r = await client.post("/api/v1/auth/login", json={})
    assert r.status_code == 422
