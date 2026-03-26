"""Inventory movement log: every stock change (sale, return, adjustment, etc.)."""

from sqlalchemy import String, Integer, DateTime, func, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class InventoryMovement(Base):
    __tablename__ = "inventory_movements"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_id: Mapped[int] = mapped_column(
        ForeignKey("variants.id", ondelete="CASCADE"), index=True
    )
    quantity_delta: Mapped[int] = mapped_column(Integer)  # positive = in, negative = out
    movement_type: Mapped[str] = mapped_column(String(40))  # sale, return, refund, adjustment, receive
    reference_type: Mapped[str | None] = mapped_column(String(40), nullable=True)  # order, order_item
    reference_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    variant: Mapped["Variant"] = relationship(back_populates="movements")
