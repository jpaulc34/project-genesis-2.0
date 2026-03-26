from pydantic import BaseModel, ConfigDict, Field, model_validator
from datetime import datetime

from app.schemas.category import CategoryOut


class ProductImageBase(BaseModel):
    url: str
    sort_order: int = 0


class ProductImageCreate(ProductImageBase):
    pass


class ProductImageOut(ProductImageBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    created_at: datetime | None = None


class VariantBase(BaseModel):
    variant_code: str = Field(..., min_length=1, description="Variant code (unique)")
    sku: str = Field(..., min_length=1, description="SKU")
    name: str = Field(..., min_length=1, description="Variant name")
    size: str | None = None
    color: str | None = None
    image: str | None = None
    price: float = 0.0
    cost: float = 0.0
    options: dict[str, str] = {}


class VariantCreate(VariantBase):
    # Optional inventory: if provided use it; if none, inventory is created with stocks=0
    stocks: int | None = None
    low_stock_threshold: int | None = None
    description: str | None = None


class VariantInventoryOut(BaseModel):
    """Nested inventory info when displaying a variant."""

    model_config = ConfigDict(from_attributes=True)

    stocks: int = 0
    low_stock_threshold: int = 5
    description: str | None = Field(None, serialization_alias="inventory_description")


class VariantOut(VariantBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    inventory: VariantInventoryOut

    @model_validator(mode="wrap")
    @classmethod
    def coerce_empty_variant_strings(cls, data, handler):
        """When loading from ORM, coerce empty variant_code/sku/name to placeholders so validation succeeds."""
        if hasattr(data, "variant_code"):
            code = (getattr(data, "variant_code", None) or "").strip() or "(no code)"
            sku = (getattr(data, "sku", None) or "").strip() or "(no sku)"
            name = (getattr(data, "name", None) or "").strip() or "(unnamed)"
            if not (getattr(data, "variant_code", None) or "").strip() or not (getattr(data, "sku", None) or "").strip() or not (getattr(data, "name", None) or "").strip():
                inv = getattr(data, "inventory", None)
                if inv is None:
                    inv = VariantInventoryOut(stocks=0, low_stock_threshold=5, description=None)
                data = {
                    "id": data.id,
                    "variant_code": code,
                    "sku": sku,
                    "name": name,
                    "size": getattr(data, "size", None),
                    "color": getattr(data, "color", None),
                    "image": getattr(data, "image", None),
                    "price": getattr(data, "price", 0.0),
                    "cost": getattr(data, "cost", 0.0),
                    "inventory": inv,
                }
        return handler(data)

    @model_validator(mode="wrap")
    @classmethod
    def default_inventory(cls, data, handler):
        """Ensure inventory is always an object; use defaults when variant.inventory is None."""
        if hasattr(data, "inventory") and data.inventory is None:
            data = {
                "id": data.id,
                "variant_code": data.variant_code,
                "sku": data.sku,
                "name": data.name,
                "size": data.size,
                "color": getattr(data, "color", None),
                "image": getattr(data, "image", None),
                "price": data.price,
                "cost": data.cost,
                "inventory": VariantInventoryOut(stocks=0, low_stock_threshold=5, description=None),
            }
        return handler(data)

class ProductBase(BaseModel):
    product_code: str
    sku: str
    name: str
    description: str | None = None
    image: str | None = None
    price: str  # Range string e.g. "300-500" (least to most expensive variant)
    cost: float = 0.0
    is_active: bool = True


class ProductOptionTypeBase(BaseModel):
    name: str


class ProductOptionTypeOut(ProductOptionTypeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


class ProductCreate(BaseModel):
    product_code: str
    sku: str
    name: str
    description: str | None = None
    image: str | None = None
    cost: float = 0.0
    is_active: bool = True
    category_ids: list[int] = []  # many-to-many: product can be in multiple categories
    variants: list[VariantCreate] = []
    images: list[ProductImageCreate] = []
    # For auto-created default variant when variants is empty (price/cost used for that variant)
    price: float = 0.0
    initial_stocks: int | None = None
    low_stock_threshold: int | None = None


class ProductUpdate(BaseModel):
    sku: str | None = None
    name: str | None = None
    category_ids: list[int] | None = None
    description: str | None = None
    image: str | None = None
    cost: float | None = None
    is_active: bool | None = None


class ProductOut(ProductBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_ids: list[int] = []
    categories: list[CategoryOut] = []  # nested for convenience
    total_stocks: int = 0
    variants: list[VariantOut] = []
    # Product-level aggregation of variant options; populated in service layer.
    option_types: list[str] = Field(default_factory=list, validation_alias="__option_types_src")
    options: dict[str, list[str]] = Field(default_factory=dict, validation_alias="__options_src")
    images: list[ProductImageOut] = []
    created_at: datetime | None = None

    @model_validator(mode="after")
    def set_category_ids_from_categories(self):
        """When loading from ORM, set category_ids from categories if not provided."""
        if self.categories and not self.category_ids:
            return self.model_copy(update={"category_ids": [c.id for c in self.categories]})
        return self
