from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_serializer, model_validator


class InventoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variant_id: int
    stocks: int
    low_stock_threshold: int
    description: str | None = None


class InventoryPatch(BaseModel):
    low_stock_threshold: int | None = None
    description: str | None = None


class InventoryAdjust(BaseModel):
    stocks_delta: int = 0
    reason: str | None = None


class InventoryMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variant_id: int
    quantity_delta: int
    movement_type: str
    reference_type: str | None = None
    reference_id: int | None = None
    notes: str | None = None
    created_by_id: int | None = None
    created_at: datetime | None = None

    @field_serializer("created_at")
    def serialize_created_at(self, v: datetime | None) -> str | None:
        return v.isoformat() if v else None


# For GET /inventory list with variant + product mapping
class VariantRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    size: str | None
    variant_code: str
    product_id: int
    image: str | None = None


class ProductRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    product_code: str
    image: str | None = None


class InventoryListOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variant_id: int
    stocks: int
    low_stock_threshold: int
    description: str | None = None
    variant: VariantRef
    product: ProductRef

    @model_validator(mode="wrap")
    @classmethod
    def extract_product_from_variant(cls, data, handler):
        """When building from an InventoryItem ORM object, product lives at variant.product."""
        if hasattr(data, "variant") and getattr(data.variant, "product", None) is not None:
            data = {
                "id": data.id,
                "variant_id": data.variant_id,
                "stocks": data.stocks,
                "low_stock_threshold": data.low_stock_threshold,
                "description": data.description,
                "variant": data.variant,
                "product": data.variant.product,
            }
        return handler(data)
