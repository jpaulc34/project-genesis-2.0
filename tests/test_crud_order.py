"""Unit tests for app.crud.order."""

import uuid

import pytest
from types import SimpleNamespace

from app.crud import product as product_crud
from app.crud import order as order_crud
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


@pytest.fixture
def order_create_payload():
    suffix = uuid.uuid4().hex[:6]
    return SimpleNamespace(
        order_no=f"ORD-TEST-{suffix}",
        items=[
            SimpleNamespace(
                product_id=1,  # Will be set by test
                variant_id=None,
                name="Test Item",
                variant_label=None,
                quantity=2,
                unit_price=19.99,
            ),
        ],
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_create_order(client, db_session, _rollback_db_after_test, order_create_payload):
    # Create product first (unique code per run)
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P-{suffix}", f"OP{suffix}", "Order Test Product", 19.99, 9.99)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    product_id, variant_id = product.id, product.variants[0].id

    order_create_payload.items[0].product_id = product_id
    order_create_payload.items[0].variant_id = variant_id

    order = await order_crud.create_order(db_session, order_create_payload)
    await db_session.refresh(order, ["items"])
    assert order.id is not None
    assert order.order_no == order_create_payload.order_no
    assert order.subtotal == 2 * 19.99
    assert len(order.items) == 1
    assert order.items[0].quantity == 2
    assert order.items[0].line_total == 2 * 19.99


@pytest.mark.asyncio(loop_scope="session")
async def test_list_orders(client, db_session, _rollback_db_after_test, order_create_payload):
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P-{suffix}", f"OP{suffix}", "Order Test Product 2", 10.0, 5.0)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    order_create_payload.order_no = f"ORD-T2-{suffix}"
    order_create_payload.items[0].product_id = product.id
    order_create_payload.items[0].variant_id = product.variants[0].id

    await order_crud.create_order(db_session, order_create_payload)
    orders, total = await order_crud.list_orders(db_session)
    assert len(orders) >= 1
    assert total >= 1


@pytest.mark.asyncio(loop_scope="session")
async def test_set_status_completed(client, db_session, _rollback_db_after_test, order_create_payload):
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P3-{suffix}", f"OP3{suffix}", "Order Test 3", 10.0, 5.0)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    order_create_payload.order_no = f"ORD-T3-{suffix}"
    order_create_payload.items[0].product_id = product.id
    order_create_payload.items[0].variant_id = product.variants[0].id

    order = await order_crud.create_order(db_session, order_create_payload)
    updated = await order_crud.set_status(db_session, order, "COMPLETED")
    await db_session.refresh(updated, ["items", "status_relation"])
    assert updated.status == "COMPLETED"
    assert updated.completed_at is not None


@pytest.mark.asyncio(loop_scope="session")
async def test_add_item(client, db_session, _rollback_db_after_test, order_create_payload):
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P4-{suffix}", f"OP4{suffix}", "Order Test 4", 15.0, 7.0)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    pid, vid = product.id, product.variants[0].id
    order_create_payload.order_no = f"ORD-T4-{suffix}"
    order_create_payload.items[0].product_id = pid
    order_create_payload.items[0].variant_id = vid
    order_create_payload.items[0].quantity = 1
    order_create_payload.items[0].unit_price = 15.0

    order = await order_crud.create_order(db_session, order_create_payload)
    item_payload = SimpleNamespace(
        product_id=pid,
        variant_id=vid,
        name="Extra Item",
        variant_label=None,
        quantity=3,
        unit_price=15.0,
    )
    updated = await order_crud.add_item(db_session, order, item_payload)
    await db_session.refresh(updated, ["items"])
    assert len(updated.items) == 2
    assert updated.subtotal == 1 * 15.0 + 3 * 15.0  # 60


@pytest.mark.asyncio(loop_scope="session")
async def test_update_item(client, db_session, _rollback_db_after_test, order_create_payload):
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P5-{suffix}", f"OP5{suffix}", "Order Test 5", 20.0, 10.0)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    order_create_payload.order_no = f"ORD-T5-{suffix}"
    order_create_payload.items[0].product_id = product.id
    order_create_payload.items[0].variant_id = product.variants[0].id
    order_create_payload.items[0].quantity = 2
    order_create_payload.items[0].unit_price = 20.0

    order = await order_crud.create_order(db_session, order_create_payload)
    await db_session.refresh(order, ["items"])
    item_id = order.items[0].id
    updated = await order_crud.update_item(db_session, order, item_id, quantity=5)
    await db_session.refresh(updated, ["items"])
    assert updated.items[0].quantity == 5
    assert updated.subtotal == 5 * 20.0


@pytest.mark.asyncio(loop_scope="session")
async def test_delete_item(client, db_session, _rollback_db_after_test, order_create_payload):
    suffix = uuid.uuid4().hex[:6]
    p_payload = _product_create(f"ORD-P6-{suffix}", f"OP6{suffix}", "Order Test 6", 25.0, 12.0)
    product = await product_crud.create_product(db_session, p_payload)
    await db_session.refresh(product, ["variants"])
    order_create_payload.order_no = f"ORD-T6-{suffix}"
    order_create_payload.items[0].product_id = product.id
    order_create_payload.items[0].variant_id = product.variants[0].id

    order = await order_crud.create_order(db_session, order_create_payload)
    await db_session.refresh(order, ["items"])
    item_id = order.items[0].id
    updated = await order_crud.delete_item(db_session, order, item_id)
    await db_session.refresh(updated, ["items"])  # reload items after delete
    assert len(updated.items) == 0, "expected no items after delete"
    assert updated.subtotal == 0
