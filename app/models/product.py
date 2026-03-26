from sqlalchemy import String, Float, Boolean, DateTime, Integer, func, ForeignKey, Table, Column
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import JSONB

from app.db.base import Base

# Many-to-many: product <-> categories
product_categories = Table(
    "product_categories",
    Base.metadata,
    Column("product_id", ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
    Column("category_id", ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
)


class ProductImage(Base):
    __tablename__ = "product_images"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    url: Mapped[str] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

    product: Mapped["Product"] = relationship(back_populates="images")

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Product(Base):
    __tablename__ = "products"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # e.g., BE00012
    sku: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(120))
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price_min: Mapped[float] = mapped_column(Float, default=0.0)
    price_max: Mapped[float] = mapped_column(Float, default=0.0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    image: Mapped[str | None] = mapped_column(String(500), nullable=True)

    @property
    def price(self) -> str:
        """Product price as range string: least to most expensive variant (e.g. '300-500')."""
        return f"{int(self.price_min)}-{int(self.price_max)}"

    categories: Mapped[list["Category"]] = relationship(
        "Category",
        secondary=product_categories,
        back_populates="products",
    )
    variants: Mapped[list["Variant"]] = relationship(back_populates="product", cascade="all, delete-orphan")
    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product", cascade="all, delete-orphan", order_by=[ProductImage.sort_order, ProductImage.id]
    )

    option_types: Mapped[list["ProductOptionType"]] = relationship(
        "ProductOptionType",
        back_populates="product",
        cascade="all, delete-orphan",
    )

    @property
    def total_stocks(self) -> int:
        return sum(v.stocks for v in self.variants)

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class ProductOptionType(Base):
    __tablename__ = "product_option_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(80))

    product: Mapped[Product] = relationship(back_populates="option_types")

class Variant(Base):
    __tablename__ = "variants"

    id: Mapped[int] = mapped_column(primary_key=True)
    variant_code: Mapped[str] = mapped_column(String(40), unique=True, index=True)  # e.g., VB00012
    sku: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(120))
    size: Mapped[str | None] = mapped_column(String(40), nullable=True)
    color: Mapped[str | None] = mapped_column(String(40), nullable=True)
    image: Mapped[str | None] = mapped_column(String(500), nullable=True)
    price: Mapped[float] = mapped_column(Float, default=0.0)
    cost: Mapped[float] = mapped_column(Float, default=0.0)
    options: Mapped[dict[str, str]] = mapped_column(JSONB, default=dict)

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id", ondelete="CASCADE"))
    product: Mapped[Product] = relationship(back_populates="variants")
    order_items: Mapped[list["OrderItem"]] = relationship(
        "OrderItem", back_populates="variant"
    )
    inventory: Mapped["InventoryItem"] = relationship(
        back_populates="variant", uselist=False, cascade="all, delete-orphan"
    )
    movements: Mapped[list["InventoryMovement"]] = relationship(
        "InventoryMovement", back_populates="variant", cascade="all, delete-orphan"
    )

    @property
    def stocks(self) -> int:
        return self.inventory.stocks if self.inventory else 0

    @property
    def low_stock_threshold(self) -> int:
        return self.inventory.low_stock_threshold if self.inventory else 5

    @property
    def inventory_description(self) -> str | None:
        return self.inventory.description if self.inventory else None

    created_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[DateTime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
