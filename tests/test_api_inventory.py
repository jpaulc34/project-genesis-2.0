"""API tests for inventory routes."""

import pytest


@pytest.mark.asyncio
async def test_list_inventory_requires_auth(client):
    r = await client.get("/api/v1/inventory")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_inventory(client, admin_headers: dict):
    r = await client.get("/api/v1/inventory", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert "total" in data
