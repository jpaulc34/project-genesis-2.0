"""API tests for users routes."""

import uuid

import pytest


@pytest.mark.asyncio
async def test_list_users_requires_auth(client):
    r = await client.get("/api/v1/users")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_users_admin(client, admin_headers: dict):
    r = await client.get("/api/v1/users", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert "total" in data
    assert "page" in data
    assert "total_pages" in data
    assert len(data["results"]) >= 2  # Admin and Staff


@pytest.mark.asyncio
async def test_create_user(client, admin_headers: dict):
    email = f"newuser-{uuid.uuid4().hex[:8]}@test.com"
    r = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "New Test User",
            "email": email,
            "password": "securepass123",
            "role": "Staff",
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["email"] == email
    assert data["name"] == "New Test User"
    assert "password" not in data
    assert "password_hash" not in data


@pytest.mark.asyncio
async def test_create_user_duplicate_email(client, admin_headers: dict):
    email = f"dup-{uuid.uuid4().hex[:8]}@test.com"
    await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "First User",
            "email": email,
            "password": "pass",
            "role": "Staff",
        },
    )
    r = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "Second User",
            "email": email,
            "password": "pass",
            "role": "Staff",
        },
    )
    assert r.status_code == 409


@pytest.mark.asyncio
async def test_update_user(client, admin_headers: dict):
    email = f"toupdate-{uuid.uuid4().hex[:8]}@test.com"
    cr = await client.post(
        "/api/v1/users",
        headers=admin_headers,
        json={
            "name": "To Update",
            "email": email,
            "password": "pass",
            "role": "Staff",
        },
    )
    assert cr.status_code == 200
    user_id = cr.json()["id"]

    r = await client.put(
        f"/api/v1/users/{user_id}",
        headers=admin_headers,
        json={"name": "Updated Name"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Name"


@pytest.mark.asyncio
async def test_update_user_not_found(client, admin_headers: dict):
    r = await client.put(
        "/api/v1/users/99999",
        headers=admin_headers,
        json={"name": "X"},
    )
    assert r.status_code == 404
