"""API tests for orders routes."""

import uuid

import pytest


@pytest.mark.asyncio
async def test_list_orders_requires_auth(client):
    r = await client.get("/api/v1/orders")
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_list_orders(client, admin_headers: dict):
    r = await client.get("/api/v1/orders", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "results" in data
    assert isinstance(data["results"], list)
    assert "total" in data
    assert data["page"] >= 1


@pytest.mark.asyncio
async def test_create_order(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    pr = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"ORD-P-{suffix}",
            "sku": f"OP{suffix}",
            "name": "Order Product",
            "price": 25.0,
            "cost": 12.0,
            "initial_stocks": 10,
        },
    )
    product_id = pr.json()["id"]
    variant_id = pr.json()["variants"][0]["id"]

    r = await client.post(
        "/api/v1/orders",
        headers=admin_headers,
        json={
            "order_no": f"ORD-API-{suffix}",
            "items": [
                {
                    "product_id": product_id,
                    "variant_id": variant_id,
                    "name": "Order Product",
                    "quantity": 2,
                    "unit_price": 25.0,
                }
            ],
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["order_no"] == f"ORD-API-{suffix}"
    assert data["subtotal"] == 50.0
    assert len(data["items"]) == 1


@pytest.mark.asyncio
async def test_update_order_status(client, admin_headers: dict):
    suffix = uuid.uuid4().hex[:6]
    pr = await client.post(
        "/api/v1/products",
        headers=admin_headers,
        json={
            "product_code": f"ORD-P2-{suffix}",
            "sku": f"OP2{suffix}",
            "name": "Order Product 2",
            "price": 10.0,
            "cost": 5.0,
            "initial_stocks": 10,
        },
    )
    product_id = pr.json()["id"]
    variant_id = pr.json()["variants"][0]["id"]

    cr = await client.post(
        "/api/v1/orders",
        headers=admin_headers,
        json={
            "order_no": f"ORD-API2-{suffix}",
            "items": [
                {
                    "product_id": product_id,
                    "variant_id": variant_id,
                    "name": "Item",
                    "quantity": 1,
                    "unit_price": 10.0,
                }
            ],
        },
    )
    order_id = cr.json()["id"]

    r = await client.put(
        f"/api/v1/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "COMPLETED"},
    )
    assert r.status_code == 200
    assert r.json()["status"] == "COMPLETED"
    assert r.json()["completed_at"] is not None
