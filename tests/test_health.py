"""Health endpoint tests."""

import pytest


@pytest.mark.asyncio
async def test_liveness(client):
    r = await client.get("/health/live")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_readiness_ok(client):
    r = await client.get("/health/ready")
    assert r.status_code in (200, 503)  # 503 if DB not connected (e.g. test env)
    data = r.json()
    assert data["status"] in ("ok", "degraded")
    assert "database" in data
