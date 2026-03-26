"""Inventory per variant: variant_id, stocks; drop product_id, store_qty.

Revision ID: 006
Revises: 005
Create Date: 2025-02-27

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "006"
down_revision: Union[str, None] = "005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("inventory_items", sa.Column("variant_id", sa.Integer(), nullable=True))
    op.add_column("inventory_items", sa.Column("stocks", sa.Integer(), server_default=sa.text("0"), nullable=False))
    op.create_foreign_key(
        "fk_inventory_items_variant_id",
        "inventory_items",
        "variants",
        ["variant_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_inventory_items_variant_id", "inventory_items", ["variant_id"], unique=False)

    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT id, product_id, store_qty, low_stock_threshold, description FROM inventory_items")
    ).fetchall()
    for row in rows:
        inv_id, product_id, store_qty, low_stock_threshold, description = row
        variants = conn.execute(
            sa.text("SELECT id FROM variants WHERE product_id = :pid ORDER BY id"),
            {"pid": product_id},
        ).fetchall()
        if not variants:
            conn.execute(sa.text("DELETE FROM inventory_items WHERE id = :id"), {"id": inv_id})
            continue
        first_vid = variants[0][0]
        conn.execute(
            sa.text("UPDATE inventory_items SET variant_id = :vid, stocks = :stocks WHERE id = :id"),
            {"vid": first_vid, "stocks": store_qty, "id": inv_id},
        )
        for (vid,) in variants[1:]:
            conn.execute(
                sa.text(
                    """INSERT INTO inventory_items (variant_id, description, stocks, low_stock_threshold, created_at, updated_at)
                       SELECT :vid, description, 0, low_stock_threshold, created_at, updated_at FROM inventory_items WHERE id = :inv_id"""
                ),
                {"vid": vid, "inv_id": inv_id},
            )

    op.drop_index("ix_inventory_items_product_id", table_name="inventory_items")
    op.drop_constraint("inventory_items_product_id_fkey", "inventory_items", type_="foreignkey")
    op.drop_column("inventory_items", "product_id")
    op.drop_column("inventory_items", "store_qty")

    op.alter_column("inventory_items", "variant_id", nullable=False)
    op.create_unique_constraint("uq_inventory_items_variant_id", "inventory_items", ["variant_id"])


def downgrade() -> None:
    op.drop_constraint("uq_inventory_items_variant_id", "inventory_items", type_="unique")
    op.add_column("inventory_items", sa.Column("product_id", sa.Integer(), nullable=True))
    op.add_column("inventory_items", sa.Column("store_qty", sa.Integer(), server_default=sa.text("0"), nullable=False))
    conn = op.get_bind()
    for row in conn.execute(sa.text("SELECT id, variant_id, stocks FROM inventory_items")).fetchall():
        inv_id, variant_id, stocks = row
        (pid,) = conn.execute(sa.text("SELECT product_id FROM variants WHERE id = :id"), {"id": variant_id}).fetchone()
        conn.execute(
            sa.text("UPDATE inventory_items SET product_id = :pid, store_qty = :stocks WHERE id = :id"),
            {"pid": pid, "stocks": stocks, "id": inv_id},
        )
    op.alter_column("inventory_items", "product_id", nullable=False)
    op.create_foreign_key(
        "inventory_items_product_id_fkey", "inventory_items", "products", ["product_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index("ix_inventory_items_product_id", "inventory_items", ["product_id"], unique=False)
    op.drop_index("ix_inventory_items_variant_id", table_name="inventory_items")
    op.drop_constraint("fk_inventory_items_variant_id", "inventory_items", type_="foreignkey")
    op.drop_column("inventory_items", "variant_id")
    op.drop_column("inventory_items", "stocks")