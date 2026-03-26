"""Unit tests for Pydantic schemas validation."""

import pytest
from pydantic import ValidationError

from app.schemas.product import ProductCreate, VariantCreate
from app.schemas.order import OrderCreate, OrderItemIn
from app.schemas.user import UserCreate


class TestProductCreate:
    def test_valid_minimal(self):
        p = ProductCreate(
            product_code="PC-001",
            sku="S001",
            name="Product",
        )
        assert p.product_code == "PC-001"
        assert p.price == 0.0
        assert p.variants == []

    def test_missing_required(self):
        with pytest.raises(ValidationError):
            ProductCreate(product_code="X")  # missing sku and name


class TestOrderItemIn:
    def test_valid(self):
        item = OrderItemIn(
            product_id=1,
            name="Item",
            quantity=2,
            unit_price=10.0,
        )
        assert item.variant_id is None
        assert item.quantity == 2

    def test_quantity_default(self):
        item = OrderItemIn(product_id=1, name="X")
        assert item.quantity == 1


class TestOrderCreate:
    def test_valid(self):
        o = OrderCreate(
            order_no="ORD-001",
            items=[
                OrderItemIn(product_id=1, name="Item", quantity=1, unit_price=10.0),
            ],
        )
        assert len(o.items) == 1


class TestUserCreate:
    def test_valid(self):
        u = UserCreate(
            name="User",
            email="user@example.com",
            password="secret",
            role="Staff",
        )
        assert u.role == "Staff"
