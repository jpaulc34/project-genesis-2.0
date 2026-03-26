"""Product–category many-to-many.

Revision ID: 015
Revises: 014
Create Date: 2025-03-02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "015"
down_revision: Union[str, None] = "014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create M2M association table
    op.create_table(
        "product_categories",
        sa.Column("product_id", sa.Integer(), sa.ForeignKey("products.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
    )

    # Migrate existing product.category_id into product_categories
    op.execute(
        sa.text(
            "INSERT INTO product_categories (product_id, category_id) "
            "SELECT id, category_id FROM products WHERE category_id IS NOT NULL"
        )
    )

    # Drop old product–category link
    op.drop_constraint("fk_products_category_id", "products", type_="foreignkey")
    op.drop_index("ix_products_category_id", table_name="products")
    op.drop_column("products", "category_id")

    # Drop denormalized category string
    op.drop_column("products", "category")


def downgrade() -> None:
    # Restore products.category and category_id
    op.add_column("products", sa.Column("category", sa.String(80), nullable=True))
    op.add_column("products", sa.Column("category_id", sa.Integer(), nullable=True))
    op.create_index("ix_products_category_id", "products", ["category_id"], unique=False)
    op.create_foreign_key(
        "fk_products_category_id", "products", "categories", ["category_id"], ["id"], ondelete="SET NULL"
    )

    # Migrate first category per product back to category_id (best-effort)
    op.execute(
        sa.text(
            "UPDATE products p SET category_id = (SELECT pc.category_id FROM product_categories pc WHERE pc.product_id = p.id LIMIT 1)"
        )
    )
    op.execute(
        sa.text(
            "UPDATE products p SET category = (SELECT c.name FROM product_categories pc JOIN categories c ON c.id = pc.category_id WHERE pc.product_id = p.id LIMIT 1) WHERE p.category_id IS NOT NULL"
        )
    )
    op.execute(sa.text("UPDATE products SET category = 'Uncategorized' WHERE category IS NULL"))
    op.alter_column("products", "category", nullable=False)

    op.drop_table("product_categories")
