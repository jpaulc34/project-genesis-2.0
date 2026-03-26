from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import String, Float, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.order import Order


class Customer(Base):
    """Customer (e.g. walk-in retail or mechanic). Mechanics can have a discount."""
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    customer_type: Mapped[str] = mapped_column(String(40), default="retail")  # "retail" | "mechanic"
    discount_percent: Mapped[float | None] = mapped_column(Float, nullable=True)  # override; null = use default for type

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    orders: Mapped[list["Order"]] = relationship("Order", back_populates="customer")


class DiscountRule(Base):
    """Default discount percent by customer type (e.g. mechanic -> 10%)."""
    __tablename__ = "discount_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    customer_type: Mapped[str] = mapped_column(String(40), unique=True)  # e.g. "mechanic"
    discount_percent: Mapped[float] = mapped_column(Float, default=0.0)
