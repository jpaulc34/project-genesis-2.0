"""API tests for products routes."""

import uuid

import pytest


@pytest.mark.asyncio
async def test_list_products_requires_auth(client):
    r = await client.get("/api/v1/products")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_products(client, admin_headers: dict):
    r = await client.get("/api/v1/products", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert "total" in data
    assert "page" in data


@pytest.mark.asyncio
async def test_list_products_advanced_search_params(client, admin_headers: dict):
    r = await client.get(
        "/api/v1/products",
        headers=admin_headers,
        params={"q": "brake", "min_price": 5.0, "max_price": 100.0, "in_stock": "true", "category_id": 1},
    )
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_create_product(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    r = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"API-TEST-{suffix}",
            "sku": f"AT{suffix}",
            "name": "API Test Product",
            "price": 29.99,
            "cost": 14.99,
            "category_ids": [],
            "initial_stocks": 20,
            "low_stock_threshold": 5,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["product_code"] == f"API-TEST-{suffix}"
    assert data["name"] == "API Test Product"
    assert "variants" in data
    assert len(data["variants"]) >= 1


@pytest.mark.asyncio
async def test_get_product(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    cr = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"API-GET-{suffix}",
            "sku": f"AG{suffix}",
            "name": "Get Test",
            "price": 10.0,
            "cost": 5.0,
            "category_ids": [],
        },
    )
    product_id = cr.json()["id"]

    r = await client.get(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["id"] == product_id


@pytest.mark.asyncio
async def test_get_product_not_found(client, admin_headers: dict):
    r = await client.get("/api/v1/products/99999", headers=admin_headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_update_product(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    cr = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"API-UPD-{suffix}",
            "sku": f"AU{suffix}",
            "name": "Update Test",
            "price": 10.0,
            "cost": 5.0,
            "category_ids": [],
        },
    )
    product_id = cr.json()["id"]

    r = await client.put(
        f"/api/v1/products/{product_id}",
        headers=admin_headers,
        json={"name": "Updated Name"},
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Name"
    # Product price is range string (e.g. "29-29") from variant prices
    assert isinstance(r.json()["price"], str) and "-" in r.json()["price"]


@pytest.mark.asyncio
async def test_delete_product(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    cr = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"API-DEL-{suffix}",
            "sku": f"AD{suffix}",
            "name": "Delete Test",
            "price": 10.0,
            "cost": 5.0,
            "category_ids": [],
        },
    )
    product_id = cr.json()["id"]

    r = await client.delete(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert r.status_code == 200

    get_r = await client.get(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert get_r.status_code == 404
