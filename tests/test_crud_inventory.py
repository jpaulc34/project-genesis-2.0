"""Unit tests for app.crud.inventory."""

import uuid

import pytest

from app.crud import product as product_crud
from app.crud import inventory as inventory_crud
from app.schemas.product import ProductCreate


def _product_create(product_code: str, sku: str, name: str, price: float, cost: float, initial_stocks: int = 10):
    return ProductCreate(
        product_code=product_code,
        sku=sku,
        name=name,
        description=None,
        price=price,
        cost=cost,
        variants=[],
        images=[],
        initial_stocks=initial_stocks,
        low_stock_threshold=5,
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_list_inventory(client, db_session, _rollback_db_after_test):
    items, total = await inventory_crud.list_inventory(db_session)
    assert isinstance(items, list)
    assert total >= 0


@pytest.mark.asyncio(loop_scope="session")
async def test_get_or_create_inventory(client, db_session, _rollback_db_after_test):
    # Create a product with variant first
    suffix = uuid.uuid4().hex[:6]
    payload = _product_create(f"INV-{suffix}", f"I{suffix}", "Test Product", 10.0, 5.0, initial_stocks=0)
    p = await product_crud.create_product(db_session, payload)
    await db_session.refresh(p, ["variants"])
    variant_id = p.variants[0].id

    item = await inventory_crud.get_or_create_inventory_for_variant(db_session, variant_id)
    assert item is not None
    assert item.variant_id == variant_id
    assert item.stocks >= 0


@pytest.mark.asyncio(loop_scope="session")
async def test_adjust_stocks(client, db_session, _rollback_db_after_test):
    suffix = uuid.uuid4().hex[:6]
    payload = _product_create(f"ADJ-{suffix}", f"A{suffix}", "Adjust Test", 10.0, 5.0)
    p = await product_crud.create_product(db_session, payload)
    await db_session.refresh(p, ["variants"])
    variant_id = p.variants[0].id

    item = await inventory_crud.adjust_stocks(db_session, variant_id, 5)
    assert item.stocks == 15

    item = await inventory_crud.adjust_stocks(db_session, variant_id, -3)
    assert item.stocks == 12


@pytest.mark.asyncio(loop_scope="session")
async def test_patch_inventory(client, db_session, _rollback_db_after_test):
    suffix = uuid.uuid4().hex[:6]
    payload = _product_create(f"PATCH-{suffix}", f"P{suffix}", "Patch Test", 10.0, 5.0, initial_stocks=5)
    p = await product_crud.create_product(db_session, payload)
    await db_session.refresh(p, ["variants"])
    variant_id = p.variants[0].id

    item = await inventory_crud.patch_inventory(
        db_session, variant_id, low_stock_threshold=10, description="Updated"
    )
    assert item is not None
    assert item.low_stock_threshold == 10
    assert item.description == "Updated"


@pytest.mark.asyncio(loop_scope="session")
async def test_patch_inventory_not_found(client, db_session, _rollback_db_after_test):
    result = await inventory_crud.patch_inventory(db_session, 99999)
    assert result is None
