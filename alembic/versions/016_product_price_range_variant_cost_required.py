"""Product price as range (price_min/price_max); variant cost required.

Revision ID: 016
Revises: 015
Create Date: 2025-03-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "016"
down_revision: Union[str, None] = "015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add product price range columns
    op.add_column("products", sa.Column("price_min", sa.Float(), server_default=sa.text("0.0"), nullable=False))
    op.add_column("products", sa.Column("price_max", sa.Float(), server_default=sa.text("0.0"), nullable=False))

    # Backfill from variants: set price_min, price_max per product from variant prices
    op.execute(
        sa.text("""
            UPDATE products p
            SET price_min = sub.min_price, price_max = sub.max_price
            FROM (
                SELECT product_id, MIN(price) AS min_price, MAX(price) AS max_price
                FROM variants
                GROUP BY product_id
            ) sub
            WHERE p.id = sub.product_id
        """)
    )

    # Drop old product.price column
    op.drop_column("products", "price")

    # Variant cost: set NULL to 0 then make NOT NULL
    op.execute(sa.text("UPDATE variants SET cost = 0.0 WHERE cost IS NULL"))
    op.alter_column(
        "variants",
        "cost",
        existing_type=sa.Float(),
        nullable=False,
        server_default=sa.text("0.0"),
    )


def downgrade() -> None:
    op.alter_column(
        "variants",
        "cost",
        existing_type=sa.Float(),
        nullable=True,
        server_default=None,
    )

    op.add_column("products", sa.Column("price", sa.Float(), server_default=sa.text("0.0"), nullable=False))
    op.execute(sa.text("UPDATE products SET price = price_min"))
    op.drop_column("products", "price_max")
    op.drop_column("products", "price_min")
