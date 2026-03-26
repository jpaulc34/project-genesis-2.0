"""API tests for dashboard routes."""

import pytest


@pytest.mark.asyncio
async def test_dashboard_summary_requires_auth(client):
    r = await client.get("/api/v1/dashboard/summary")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_dashboard_summary(client, admin_headers: dict):
    r = await client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "total_products" in data
    assert "total_orders" in data
    assert "low_stock_count" in data


@pytest.mark.asyncio
async def test_dashboard_low_stock_requires_auth(client):
    r = await client.get("/api/v1/dashboard/low-stock")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_dashboard_low_stock(client, admin_headers: dict):
    r = await client.get("/api/v1/dashboard/low-stock", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    assert isinstance(data["items"], list)
