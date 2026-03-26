"""Tests for every API endpoint. Uses admin token for full access."""

import uuid

import pytest

from app.core.config import settings


# --- Health (public) ---


@pytest.mark.asyncio
async def test_health_live(client):
    r = await client.get("/health/live")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


@pytest.mark.asyncio
async def test_health_ready(client):
    r = await client.get("/health/ready")
    assert r.status_code in (200, 503)
    data = r.json()
    assert "status" in data
    assert "database" in data


# --- Auth ---


@pytest.mark.asyncio
async def test_auth_login_success(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": settings.ADMIN_EMAIL, "password": settings.ADMIN_PASSWORD},
    )
    assert r.status_code == 200
    assert "access_token" in r.json()


@pytest.mark.asyncio
async def test_auth_login_invalid_credentials(client):
    r = await client.post(
        "/api/v1/auth/login",
        json={"email": "bad@example.com", "password": "wrong"},
    )
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_auth_logout(client):
    r = await client.post("/api/v1/auth/logout")
    assert r.status_code == 200
    assert r.json().get("ok") is True


# --- Dashboard ---


@pytest.mark.asyncio
async def test_dashboard_summary(client, admin_headers: dict):
    r = await client.get("/api/v1/dashboard/summary", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "total_sales" in data
    assert "total_orders" in data


@pytest.mark.asyncio
async def test_dashboard_low_stock(client, admin_headers: dict):
    r = await client.get("/api/v1/dashboard/low-stock", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "items" in data


# --- Audit (Admin only) ---


@pytest.mark.asyncio
async def test_audit_list(client, admin_headers: dict):
    r = await client.get("/api/v1/audit", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data
    assert "page" in data


# --- Products ---


@pytest.mark.asyncio
async def test_products_list(client, admin_headers: dict):
    r = await client.get("/api/v1/products", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data


async def _create_product(client, admin_headers: dict):
    """Helper: create a product and return (product_id, variant_id)."""
    uid = uuid.uuid4().hex[:8]
    payload = {
        "product_code": f"PC-{uid}",
        "sku": f"SKU-{uid}",
        "name": f"Test Product {uid}",
        "price": 10.0,
        "cost": 5.0,
    }
    r = await client.post("/api/v1/products", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "id" in data
    variant_id = data["variants"][0]["id"] if data.get("variants") else None
    return data["id"], variant_id


@pytest.mark.asyncio
async def test_products_create(client, admin_headers: dict):
    product_id, variant_id = await _create_product(client, admin_headers)
    assert product_id
    assert variant_id


@pytest.mark.asyncio
async def test_products_get(client, admin_headers: dict):
    product_id, _ = await _create_product(client, admin_headers)
    r = await client.get(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == product_id


@pytest.mark.asyncio
async def test_products_get_404(client, admin_headers: dict):
    r = await client.get("/api/v1/products/999999", headers=admin_headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_products_update(client, admin_headers: dict):
    product_id, _ = await _create_product(client, admin_headers)
    r = await client.put(
        f"/api/v1/products/{product_id}",
        json={"name": "Updated Name", "sku": "NEW-SKU"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Updated Name"


async def _add_product_image(client, admin_headers: dict):
    """Helper: create product, add image, return (product_id, image_id)."""
    product_id, _ = await _create_product(client, admin_headers)
    r = await client.post(
        f"/api/v1/products/{product_id}/images",
        json={"url": "https://example.com/img.png", "sort_order": 0},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    return product_id, r.json()["id"]


@pytest.mark.asyncio
async def test_products_add_image(client, admin_headers: dict):
    product_id, image_id = await _add_product_image(client, admin_headers)
    assert product_id and image_id


@pytest.mark.asyncio
async def test_products_delete_image(client, admin_headers: dict):
    product_id, image_id = await _add_product_image(client, admin_headers)
    r = await client.delete(
        f"/api/v1/products/{product_id}/images/{image_id}",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json().get("ok") is True


async def _add_product_variant(client, admin_headers: dict):
    """Helper: create product, add variant, return (product_id, variant_id)."""
    product_id, _ = await _create_product(client, admin_headers)
    uid = uuid.uuid4().hex[:8]
    r = await client.post(
        f"/api/v1/products/{product_id}/variants",
        json={
            "variant_code": f"VC2-{uid}",
            "sku": f"VSKU2-{uid}",
            "name": f"Variant 2 {uid}",
            "price": 20.0,
        },
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    return product_id, r.json()["id"]


@pytest.mark.asyncio
async def test_products_add_variant(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    assert product_id and variant_id


@pytest.mark.asyncio
async def test_products_list_variants(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    r = await client.get(f"/api/v1/products/{product_id}/variants", headers=admin_headers)
    assert r.status_code == 200, r.text
    variants = r.json()
    assert isinstance(variants, list)
    assert variant_id in [v["id"] for v in variants]


@pytest.mark.asyncio
async def test_products_update_variant(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    uid = uuid.uuid4().hex[:8]
    r = await client.put(
        f"/api/v1/products/{product_id}/variants/{variant_id}",
        json={
            "variant_code": f"VC-UPD-{uid}",
            "sku": f"SKU-UPD-{uid}",
            "name": "Updated Variant",
            "price": 25.0,
        },
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["name"] == "Updated Variant"


@pytest.mark.asyncio
async def test_products_adjust_inventory(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    r = await client.post(
        f"/api/v1/products/{product_id}/variants/{variant_id}/inventory/adjust",
        json={"stocks_delta": 10, "reason": "test"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "stocks" in data


@pytest.mark.asyncio
async def test_products_patch_inventory(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    r = await client.patch(
        f"/api/v1/products/{product_id}/variants/{variant_id}/inventory",
        json={"low_stock_threshold": 15, "description": "test desc"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "low_stock_threshold" in data or "stocks" in data


@pytest.mark.asyncio
async def test_products_delete_variant(client, admin_headers: dict):
    product_id, variant_id = await _add_product_variant(client, admin_headers)
    r = await client.delete(
        f"/api/v1/products/{product_id}/variants/{variant_id}",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json().get("ok") is True


@pytest.mark.asyncio
async def test_products_delete(client, admin_headers: dict):
    product_id, _ = await _create_product(client, admin_headers)
    r = await client.delete(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json().get("ok") is True
    r2 = await client.get(f"/api/v1/products/{product_id}", headers=admin_headers)
    assert r2.status_code == 404


# --- Inventory ---


@pytest.mark.asyncio
async def test_inventory_list(client, admin_headers: dict):
    r = await client.get("/api/v1/inventory", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data


# --- Orders ---


async def _create_order(client, admin_headers: dict):
    """Helper: create order, return order_id."""
    uid = uuid.uuid4().hex[:8]
    payload = {"order_no": f"ORD-{uid}", "items": []}
    r = await client.post("/api/v1/orders", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.mark.asyncio
async def test_orders_list(client, admin_headers: dict):
    r = await client.get("/api/v1/orders", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


@pytest.mark.asyncio
async def test_orders_create(client, admin_headers: dict):
    order_id = await _create_order(client, admin_headers)
    assert order_id


@pytest.mark.asyncio
async def test_orders_get(client, admin_headers: dict):
    order_id = await _create_order(client, admin_headers)
    r = await client.get(f"/api/v1/orders/{order_id}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["id"] == order_id


@pytest.mark.asyncio
async def test_orders_get_404(client, admin_headers: dict):
    r = await client.get("/api/v1/orders/999999", headers=admin_headers)
    assert r.status_code == 404


@pytest.mark.asyncio
async def test_orders_update_status(client, admin_headers: dict):
    order_id = await _create_order(client, admin_headers)
    r = await client.put(
        f"/api/v1/orders/{order_id}/status",
        json={"status": "COMPLETED"},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "COMPLETED"


# --- POS ---


async def _create_pos_order(client, admin_headers: dict):
    """Helper: create POS order, return order_id."""
    uid = uuid.uuid4().hex[:8]
    payload = {"order_no": f"POS-{uid}", "items": []}
    r = await client.post("/api/v1/pos/orders", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.mark.asyncio
async def test_pos_create_order(client, admin_headers: dict):
    order_id = await _create_pos_order(client, admin_headers)
    assert order_id


async def _pos_add_item(client, admin_headers: dict):
    """Helper: create order, add item, return (order_id, item_id)."""
    order_id = await _create_pos_order(client, admin_headers)
    product_id, variant_id = await _create_product(client, admin_headers)
    r = await client.post(
        f"/api/v1/pos/orders/{order_id}/items",
        json={
            "product_id": product_id,
            "variant_id": variant_id,
            "name": "Test Item",
            "variant_label": "Size M",
            "quantity": 2,
            "unit_price": 15.0,
        },
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    items = r.json().get("items", [])
    assert len(items) >= 1
    return order_id, items[0]["id"]


@pytest.mark.asyncio
async def test_pos_add_item(client, admin_headers: dict):
    order_id, item_id = await _pos_add_item(client, admin_headers)
    assert order_id and item_id


@pytest.mark.asyncio
async def test_pos_update_item(client, admin_headers: dict):
    order_id, item_id = await _pos_add_item(client, admin_headers)
    r = await client.put(
        f"/api/v1/pos/orders/{order_id}/items/{item_id}",
        params={"quantity": 3, "unit_price": 20.0},
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_pos_delete_item(client, admin_headers: dict):
    order_id, item_id = await _pos_add_item(client, admin_headers)
    r = await client.delete(
        f"/api/v1/pos/orders/{order_id}/items/{item_id}",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_pos_checkout(client, admin_headers: dict):
    order_id = await _create_pos_order(client, admin_headers)
    r = await client.post(
        f"/api/v1/pos/orders/{order_id}/checkout",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_pos_payment(client, admin_headers: dict):
    order_id = await _create_pos_order(client, admin_headers)
    r = await client.post(
        f"/api/v1/pos/orders/{order_id}/payment",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    assert r.json().get("ok") is True
    assert r.json().get("order_id") == order_id


@pytest.mark.asyncio
async def test_pos_receipt(client, admin_headers: dict):
    order_id = await _create_pos_order(client, admin_headers)
    r = await client.get(
        f"/api/v1/pos/orders/{order_id}/receipt",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "order_no" in data
    assert "items" in data
    assert "total" in data


# --- Reports ---


@pytest.mark.asyncio
async def test_reports_sales(client, admin_headers: dict):
    r = await client.get("/api/v1/reports/sales", headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_reports_orders(client, admin_headers: dict):
    r = await client.get("/api/v1/reports/orders", headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_reports_products(client, admin_headers: dict):
    r = await client.get("/api/v1/reports/products", headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_reports_inventory(client, admin_headers: dict):
    r = await client.get("/api/v1/reports/inventory", headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.mark.asyncio
async def test_reports_analytics(client, admin_headers: dict):
    r = await client.get("/api/v1/reports/analytics", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "summary" in data
    assert "order_count" in data["summary"]
    assert "total_sales" in data["summary"]
    assert "total_profit" in data["summary"]
    assert "profit_margin_pct" in data["summary"]
    assert "average_order_value" in data["summary"]
    assert "granularity" in data
    assert data["granularity"] in ("daily", "monthly", "yearly")
    assert "previous_period" in data
    assert "daily" in data
    assert "time_series" in data
    assert "time_series_monthly" in data
    assert "top_products" in data
    assert "revenue_by_category" in data
    assert "orders_by_status" in data
    assert "low_stock_snapshot" in data
    assert "count" in data["low_stock_snapshot"]
    assert "items" in data["low_stock_snapshot"]


@pytest.mark.asyncio
async def test_reports_analytics_granularity(client, admin_headers: dict):
    r = await client.get(
        "/api/v1/reports/analytics?granularity=monthly&range=yearly",
        headers=admin_headers,
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["granularity"] == "monthly"
    for b in data.get("time_series", []):
        assert "period" in b
        assert "period_end" in b
        assert "order_count" in b
        assert "revenue" in b
        assert "profit" in b


# --- Users ---


@pytest.mark.asyncio
async def test_users_list(client, admin_headers: dict):
    r = await client.get("/api/v1/users", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data


async def _create_user(client, admin_headers: dict):
    """Helper: create user, return user_id."""
    uid = uuid.uuid4().hex[:8]
    payload = {
        "name": f"Test User {uid}",
        "email": f"testuser-{uid}@example.com",
        "password": "testpass123",
        "role": "Staff",
    }
    r = await client.post("/api/v1/users", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.mark.asyncio
async def test_users_create(client, admin_headers: dict):
    user_id = await _create_user(client, admin_headers)
    assert user_id


@pytest.mark.asyncio
async def test_users_update(client, admin_headers: dict):
    user_id = await _create_user(client, admin_headers)
    r = await client.put(
        f"/api/v1/users/{user_id}",
        json={"name": "Updated Name"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Name"


# --- Roles ---


@pytest.mark.asyncio
async def test_roles_list_permissions(client, admin_headers: dict):
    r = await client.get("/api/v1/roles/permissions", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert isinstance(r.json(), list)


@pytest.mark.asyncio
async def test_roles_list(client, admin_headers: dict):
    r = await client.get("/api/v1/roles", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_roles_get(client, admin_headers: dict):
    r = await client.get("/api/v1/roles", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["results"]) >= 1
    role_id = data["results"][0]["id"]
    r2 = await client.get(f"/api/v1/roles/{role_id}", headers=admin_headers)
    assert r2.status_code == 200, r2.text
    assert r2.json()["id"] == role_id


async def _create_role(client, admin_headers: dict):
    """Helper: create role, return role_id."""
    uid = uuid.uuid4().hex[:8]
    payload = {"name": f"TestRole-{uid}", "permission_codes": ["order_read"]}
    r = await client.post("/api/v1/roles", json=payload, headers=admin_headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


@pytest.mark.asyncio
async def test_roles_create(client, admin_headers: dict):
    role_id = await _create_role(client, admin_headers)
    assert role_id


@pytest.mark.asyncio
async def test_roles_update(client, admin_headers: dict):
    role_id = await _create_role(client, admin_headers)
    uid = uuid.uuid4().hex[:8]
    new_name = f"UpdatedRole-{uid}"
    r = await client.put(
        f"/api/v1/roles/{role_id}",
        json={"name": new_name, "permission_codes": ["order_read", "order_write"]},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert r.json()["name"] == new_name


@pytest.mark.asyncio
async def test_roles_delete(client, admin_headers: dict):
    role_id = await _create_role(client, admin_headers)
    r = await client.delete(f"/api/v1/roles/{role_id}", headers=admin_headers)
    assert r.status_code == 204


# --- Employees ---


@pytest.mark.asyncio
async def test_employees_list(client, admin_headers: dict):
    r = await client.get("/api/v1/employees", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "results" in data
    assert "total" in data


async def _create_employee(client, admin_headers: dict):
    """Helper: create employee, return employee_id."""
    uid = uuid.uuid4().hex[:8]
    payload = {
        "name": f"Test Employee {uid}",
        "email": f"emp-{uid}@example.com",
        "position": "Technician",
        "address": "123 Test St",
    }
    r = await client.post("/api/v1/employees", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()["id"]


@pytest.mark.asyncio
async def test_employees_create(client, admin_headers: dict):
    emp_id = await _create_employee(client, admin_headers)
    assert emp_id


@pytest.mark.asyncio
async def test_employees_update(client, admin_headers: dict):
    emp_id = await _create_employee(client, admin_headers)
    r = await client.put(
        f"/api/v1/employees/{emp_id}",
        json={"name": "Updated Employee", "position": "Senior Tech"},
        headers=admin_headers,
    )
    assert r.status_code == 200
    assert r.json()["name"] == "Updated Employee"


@pytest.mark.asyncio
async def test_employees_delete(client, admin_headers: dict):
    emp_id = await _create_employee(client, admin_headers)
    r = await client.delete(f"/api/v1/employees/{emp_id}", headers=admin_headers)
    assert r.status_code == 200
    assert r.json().get("ok") is True
