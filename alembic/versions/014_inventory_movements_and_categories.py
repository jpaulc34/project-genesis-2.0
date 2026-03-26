"""Inventory movements and categories.

Revision ID: 014
Revises: 013
Create Date: 2025-03-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "014"
down_revision: Union[str, None] = "013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Categories
    op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(80), nullable=False),
        sa.Column("slug", sa.String(80), nullable=False),
        sa.Column("description", sa.String(255), nullable=True),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_categories_name", "categories", ["name"], unique=True)
    op.create_index("ix_categories_slug", "categories", ["slug"], unique=True)
    op.create_index("ix_categories_parent_id", "categories", ["parent_id"], unique=False)
    op.create_foreign_key(
        "fk_categories_parent_id", "categories", "categories", ["parent_id"], ["id"], ondelete="SET NULL"
    )

    # Product category_id
    op.add_column("products", sa.Column("category_id", sa.Integer(), nullable=True))
    op.create_index("ix_products_category_id", "products", ["category_id"], unique=False)
    op.create_foreign_key(
        "fk_products_category_id", "products", "categories", ["category_id"], ["id"], ondelete="SET NULL"
    )

    # Inventory movements
    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("variant_id", sa.Integer(), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("movement_type", sa.String(40), nullable=False),
        sa.Column("reference_type", sa.String(40), nullable=True),
        sa.Column("reference_id", sa.Integer(), nullable=True),
        sa.Column("notes", sa.String(255), nullable=True),
        sa.Column("created_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_inventory_movements_variant_id", "inventory_movements", ["variant_id"], unique=False)
    op.create_index("ix_inventory_movements_created_by_id", "inventory_movements", ["created_by_id"], unique=False)
    op.create_foreign_key(
        "fk_inventory_movements_variant_id",
        "inventory_movements",
        "variants",
        ["variant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_inventory_movements_created_by_id",
        "inventory_movements",
        "users",
        ["created_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_inventory_movements_created_by_id", "inventory_movements", type_="foreignkey")
    op.drop_constraint("fk_inventory_movements_variant_id", "inventory_movements", type_="foreignkey")
    op.drop_index("ix_inventory_movements_created_by_id", table_name="inventory_movements")
    op.drop_index("ix_inventory_movements_variant_id", table_name="inventory_movements")
    op.drop_table("inventory_movements")

    op.drop_constraint("fk_products_category_id", "products", type_="foreignkey")
    op.drop_index("ix_products_category_id", table_name="products")
    op.drop_column("products", "category_id")

    op.drop_constraint("fk_categories_parent_id", "categories", type_="foreignkey")
    op.drop_index("ix_categories_parent_id", table_name="categories")
    op.drop_index("ix_categories_slug", table_name="categories")
    op.drop_index("ix_categories_name", table_name="categories")
    op.drop_table("categories")
