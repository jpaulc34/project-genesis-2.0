from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator

from app.schemas.product import VariantOut


class OrderItemIn(BaseModel):
    product_id: int
    variant_id: int | None = None
    name: str
    variant_label: str | None = None
    quantity: int = 1
    unit_price: float = 0.0


class OrderItemOut(OrderItemIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    variant: VariantOut | None = None
    quantity_returned: int = 0
    unit_cost: float = 0.0
    line_total: float

    @field_validator("unit_price", "unit_cost", "line_total", mode="before")
    @classmethod
    def coerce_float(cls, v):
        if v is None:
            return 0.0
        return float(v)

    @field_validator("variant_label", mode="before")
    @classmethod
    def coerce_variant_label(cls, v):
        if v is None:
            return None
        return str(v)

class OrderCreate(BaseModel):
    order_no: str
    customer_id: int | None = None  # mechanic (or other) for discount
    items: list[OrderItemIn] = []


class CustomerSummary(BaseModel):
    """Minimal customer info for order response."""
    id: int
    name: str
    customer_type: str


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_no: str
    status: str
    customer_id: int | None = None
    subtotal: float
    discount_percent: float | None = None
    discount_amount: float = 0.0
    tax_rate: float
    tax_amount: float
    total: float
    items: list[OrderItemOut] = []
    created_at: datetime
    completed_at: datetime | None = None
    refunded_at: datetime | None = None

    @field_validator("status", mode="before")
    @classmethod
    def coerce_status(cls, v):
        if v is None:
            return ""
        return str(v)

    @field_validator("subtotal", "discount_amount", "tax_rate", "tax_amount", "total", "discount_percent", mode="before")
    @classmethod
    def coerce_float(cls, v):
        if v is None:
            return v  # preserve None for optional fields (e.g. discount_percent)
        return float(v)

    @field_validator("created_at", "completed_at", "refunded_at", mode="before")
    @classmethod
    def coerce_datetime(cls, v):
        if v is None:
            return v
        if hasattr(v, "isoformat"):
            return v
        if isinstance(v, (int, float)):
            return datetime.fromtimestamp(v, tz=timezone.utc)
        return v

class OrderStatusUpdate(BaseModel):
    status: str  # ACTIVE/COMPLETED/CANCELLED/REFUNDED


class ReturnItemIn(BaseModel):
    """Return part or all of a line. Only for COMPLETED orders."""
    quantity: int = 1  # units to return (max = item.quantity - item.quantity_returned)


class OrderStatusOut(BaseModel):
    """Order status reference (ACTIVE, COMPLETED, CANCELLED, REFUNDED)."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    code: str
    label: str
    sort_order: int
