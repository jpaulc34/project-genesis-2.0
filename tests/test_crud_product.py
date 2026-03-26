"""Unit tests for app.crud.product."""

import uuid

import pytest

from app.crud import product as crud
from app.models.product import Product, Variant
from app.schemas.product import ProductCreate, ProductUpdate, VariantCreate


@pytest.fixture
def product_create_payload():
    suffix = uuid.uuid4().hex[:6]
    return ProductCreate(
        product_code=f"TEST-{suffix}",
        sku=f"T{suffix}",
        name="Engine Oil 5W-30",
        description="Engine oil test product",
        price=19.99,
        cost=9.99,
        variants=[],
        images=[],
        initial_stocks=10,
        low_stock_threshold=5,
    )


@pytest.fixture
def variant_create_payload():
    return VariantCreate(
        variant_code="OIL-5W30-1L-CASTROL",
        sku="OIL-5W30-1L-CASTROL",
        name="Engine Oil 5W-30 1L Castrol",
        size=None,
        color=None,
        image=None,
        price=19.99,
        cost=9.99,
        stocks=10,
        low_stock_threshold=5,
        description=None,
        options={"viscosity": "5W-30", "volume_l": "1", "brand": "Castrol"},
    )


@pytest.mark.asyncio(loop_scope="session")
async def test_create_product_default_variant(client, db_session, _rollback_db_after_test, product_create_payload):
    p = await crud.create_product(db_session, product_create_payload)
    assert p.id is not None
    assert p.product_code == product_create_payload.product_code
    assert len(p.variants) == 1
    assert p.variants[0].variant_code == f"{product_create_payload.product_code}-01"


@pytest.mark.asyncio(loop_scope="session")
async def test_create_product_with_variants(client, db_session, _rollback_db_after_test, product_create_payload):
    pc = product_create_payload.product_code
    payload_with_variants = ProductCreate(
        **product_create_payload.model_dump(exclude={"variants"}),
        variants=[
            VariantCreate(
                variant_code=f"{pc}-S",
                sku=f"{pc}-S",
                name="Size S",
                size="S",
                color=None,
                image=None,
                price=19.99,
                cost=9.99,
                stocks=5,
                low_stock_threshold=2,
                description=None,
            ),
            VariantCreate(
                variant_code=f"{pc}-M",
                sku=f"{pc}-M",
                name="Size M",
                size="M",
                color=None,
                image=None,
                price=22.99,
                cost=11.0,
                stocks=8,
                low_stock_threshold=3,
                description=None,
            ),
        ],
    )
    p = await crud.create_product(db_session, payload_with_variants)
    assert len(p.variants) == 2
    assert p.variants[0].inventory.stocks == 5
    assert p.variants[1].inventory.stocks == 8


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products(client, db_session, _rollback_db_after_test, product_create_payload):
    await crud.create_product(db_session, product_create_payload)
    items, total = await crud.list_products(db_session)
    assert total >= 1
    assert len(items) >= 1


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products_with_search(client, db_session, _rollback_db_after_test, product_create_payload):
    await crud.create_product(db_session, product_create_payload)
    items, total = await crud.list_products(db_session, q="Test Product")
    assert total >= 1
    assert any("Test" in p.name for p in items)


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products_search_by_description(client, db_session, _rollback_db_after_test, product_create_payload):
    await crud.create_product(db_session, product_create_payload)
    items, total = await crud.list_products(db_session, q="test product")
    assert total >= 1
    assert any(p.description and "test product" in p.description.lower() for p in items)


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products_price_range(client, db_session, _rollback_db_after_test, product_create_payload):
    await crud.create_product(db_session, product_create_payload)
    items, total = await crud.list_products(db_session, min_price=10.0, max_price=25.0)
    assert total >= 1
    for p in items:
        # Product price is range; filter returns products whose range overlaps [10, 25]
        assert p.price_max >= 10.0 and p.price_min <= 25.0


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products_in_stock(client, db_session, _rollback_db_after_test, product_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    items, total = await crud.list_products(db_session, in_stock=True)
    assert total >= 1
    assert any(p.id == created.id for p in items)
    for p in items:
        assert p.total_stocks > 0


@pytest.mark.asyncio(loop_scope="session")
async def test_list_products_in_stock_excludes_zero_stock(client, db_session, _rollback_db_after_test, product_create_payload):
    payload_zero = ProductCreate(
        **product_create_payload.model_dump(exclude={"product_code", "sku", "initial_stocks"}),
        product_code=f"ZERO-{product_create_payload.product_code}",
        sku=f"Z{product_create_payload.sku}",
        initial_stocks=0,
    )
    await crud.create_product(db_session, payload_zero)
    items, total = await crud.list_products(db_session, in_stock=True)
    zero_product_ids = [p.id for p in items if p.total_stocks == 0]
    assert len(zero_product_ids) == 0


@pytest.mark.asyncio(loop_scope="session")
async def test_get_product(client, db_session, _rollback_db_after_test, product_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    p = await crud.get_product(db_session, created.id)
    assert p is not None
    assert p.id == created.id


@pytest.mark.asyncio(loop_scope="session")
async def test_get_product_not_found(client, db_session, _rollback_db_after_test):
    p = await crud.get_product(db_session, 99999)
    assert p is None


@pytest.mark.asyncio(loop_scope="session")
async def test_update_product(client, db_session, _rollback_db_after_test, product_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    payload = ProductUpdate(sku=f"{product_create_payload.sku}-UPD", name="Updated Name")
    updated = await crud.update_product(db_session, created, payload)
    assert updated.sku == f"{product_create_payload.sku}-UPD"
    assert updated.name == "Updated Name"


@pytest.mark.asyncio(loop_scope="session")
async def test_add_variant(client, db_session, _rollback_db_after_test, product_create_payload, variant_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    variant_create_payload.variant_code = f"{product_create_payload.product_code}-S"
    variant_create_payload.sku = f"{product_create_payload.sku}-S"
    v = await crud.add_variant(db_session, created.id, variant_create_payload)
    assert v.id is not None
    assert v.variant_code == f"{product_create_payload.product_code}-S"
    assert v.inventory.stocks == 10
    # Adding a variant when product had only the default placeholder replaces it → one variant, one inventory entry
    product = await crud.get_product(db_session, created.id)
    assert product is not None
    assert len(product.variants) == 1
    assert product.variants[0].variant_code == v.variant_code
    assert product.variants[0].inventory is not None
    assert product.variants[0].inventory.stocks == 10


@pytest.mark.asyncio(loop_scope="session")
async def test_delete_last_variant_raises(client, db_session, _rollback_db_after_test, product_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    variant = created.variants[0]
    with pytest.raises(ValueError, match="Cannot delete the last variant"):
        await crud.delete_variant(db_session, variant)


@pytest.mark.asyncio(loop_scope="session")
async def test_add_product_image(client, db_session, _rollback_db_after_test, product_create_payload):
    created = await crud.create_product(db_session, product_create_payload)
    im = await crud.add_product_image(db_session, created.id, "https://example.com/img.png", 1)
    assert im.id is not None
    assert im.url == "https://example.com/img.png"
    assert im.sort_order == 1
