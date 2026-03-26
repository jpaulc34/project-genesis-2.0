from sqlalchemy.exc import IntegrityError, MissingGreenlet

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, require_permission
from app.core.audit import record as record_audit
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.product import ProductCreate, ProductOut, ProductUpdate, VariantCreate, VariantOut, ProductImageCreate, ProductImageOut
from app.schemas.inventory import InventoryAdjust, InventoryPatch
from app.services.product import ProductService

router = APIRouter(prefix="/products")


@router.get(
    "",
    response_model=PaginatedResponse[ProductOut],
    dependencies=[Depends(require_permission("products", write=False))],
)
async def list_products(
    q: str | None = None,
    status: str | None = None,
    category_id: int | None = None,
    min_price: float | None = None,
    max_price: float | None = None,
    in_stock: bool | None = None,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """List products with optional search (name, sku, code, description, category), filters (status, category_id, price range, in stock), and pagination (page, page_size max 100)."""
    return await ProductService.list_products(
        db,
        q=q,
        status=status,
        category_id=category_id,
        min_price=min_price,
        max_price=max_price,
        in_stock=in_stock,
        page=page,
        page_size=page_size,
    )


@router.post("", response_model=ProductOut)
async def create_product(
    payload: ProductCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    created = await ProductService.create_product(db, payload)
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "create", "product", resource_id=created.id, details=created.name, request_id=request_id)
    return created


@router.get("/{product_id}", response_model=ProductOut, dependencies=[Depends(require_permission("products", write=False))])
async def get_product(product_id: int, db: AsyncSession = Depends(get_db)):
    out = await ProductService.get_product(db, product_id)
    if not out:
        raise HTTPException(404, "Not found")
    return out


@router.put("/{product_id}", response_model=ProductOut)
async def update_product(
    product_id: int,
    payload: ProductUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    updated = await ProductService.update_product(db, product_id, payload)
    if not updated:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    details = ", ".join(k for k in payload.model_dump(exclude_unset=True).keys())
    await record_audit(db, current_user, "update", "product", resource_id=product_id, details=details or "product", request_id=request_id)
    return updated


@router.post("/{product_id}/images", response_model=ProductImageOut)
async def add_product_image(
    product_id: int,
    payload: ProductImageCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    created = await ProductService.add_image(db, product_id, payload)
    if not created:
        raise HTTPException(404, "Product not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "create", "product_image", resource_id=created.id, details=f"product_id={product_id}", request_id=request_id)
    return created


@router.delete("/{product_id}/images/{image_id}")
async def delete_product_image(
    product_id: int,
    image_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    ok = await ProductService.delete_image(db, product_id, image_id)
    if not ok:
        raise HTTPException(404, "Image not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "delete", "product_image", resource_id=image_id, details=f"product_id={product_id}", request_id=request_id)
    return {"ok": True}


@router.delete("/{product_id}")
async def delete_product(
    product_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    p = await ProductService.get_product(db, product_id)
    if not p:
        raise HTTPException(404, "Not found")
    name = p.name
    await ProductService.delete_product(db, product_id)
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "delete", "product", resource_id=product_id, details=name, request_id=request_id)
    return {"ok": True}


@router.post("/{product_id}/variants", response_model=VariantOut)
async def add_variant(
    product_id: int,
    payload: VariantCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    try:
        created = await ProductService.add_variant(db, product_id, payload)
    except ValueError as e:
        if "already in use" in str(e):
            raise HTTPException(409, str(e))
        raise
    except IntegrityError:
        # Don't rollback here—can trigger MissingGreenlet. Pre-check in crud avoids this in most cases.
        raise HTTPException(409, "variant_code or sku already in use")
    except MissingGreenlet:
        raise HTTPException(409, "variant_code or sku already in use")
    if not created:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "create", "product_variant", resource_id=created.id, details=f"product_id={product_id}", request_id=request_id)
    return created


@router.get("/{product_id}/variants", response_model=list[VariantOut], dependencies=[Depends(require_permission("products", write=False))])
async def list_variants(product_id: int, db: AsyncSession = Depends(get_db)):
    variants = await ProductService.list_variants(db, product_id)
    if variants is None:
        raise HTTPException(404, "Not found")
    return variants


@router.put("/{product_id}/variants/{variant_id}", response_model=VariantOut)
async def update_variant(
    product_id: int,
    variant_id: int,
    payload: VariantCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    try:
        updated = await ProductService.update_variant(db, product_id, variant_id, payload)
    except ValueError as e:
        if "already in use" in str(e):
            raise HTTPException(409, str(e))
        raise HTTPException(400, str(e))
    except IntegrityError:
        raise HTTPException(409, "variant_code or sku already in use")
    except MissingGreenlet:
        raise HTTPException(409, "variant_code or sku already in use")
    if not updated:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "update", "product_variant", resource_id=variant_id, request_id=request_id)
    return updated


@router.delete("/{product_id}/variants/{variant_id}")
async def delete_variant(
    product_id: int,
    variant_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("products", write=True)),
):
    try:
        ok = await ProductService.delete_variant(db, product_id, variant_id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if not ok:
        raise HTTPException(404, "Not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "delete", "product_variant", resource_id=variant_id, request_id=request_id)
    return {"ok": True}


@router.post("/{product_id}/variants/{variant_id}/inventory/adjust")
async def adjust_variant_inventory(
    product_id: int,
    variant_id: int,
    payload: InventoryAdjust,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("inventory", write=True)),
):
    item = await ProductService.adjust_inventory(db, product_id, variant_id, payload, user_id=current_user.id)
    if not item:
        raise HTTPException(404, "Variant not found")
    request_id = getattr(request.state, "request_id", None)
    await record_audit(db, current_user, "adjust", "inventory", resource_id=variant_id, details=f"stocks_delta={payload.stocks_delta}", request_id=request_id)
    return item


@router.patch("/{product_id}/variants/{variant_id}/inventory")
async def patch_variant_inventory(
    product_id: int,
    variant_id: int,
    payload: InventoryPatch,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permission("inventory", write=True)),
):
    item = await ProductService.patch_inventory(db, product_id, variant_id, payload)
    if not item:
        raise HTTPException(404, "Inventory not found for variant")
    request_id = getattr(request.state, "request_id", None)
    details = ", ".join(k for k in payload.model_dump(exclude_unset=True).keys())
    await record_audit(db, current_user, "update", "inventory", resource_id=variant_id, details=details or "inventory", request_id=request_id)
    return item
