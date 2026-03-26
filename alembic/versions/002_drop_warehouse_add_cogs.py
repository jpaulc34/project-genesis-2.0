"""Drop warehouse_qty; add cost/unit_cost for COGS.

Revision ID: 002
Revises: 001
Create Date: 2025-02-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("inventory_items", "warehouse_qty")

    op.add_column("products", sa.Column("cost", sa.Float(), server_default=sa.text("0.0"), nullable=False))
    op.add_column("variants", sa.Column("cost", sa.Float(), nullable=True))

    op.add_column("order_items", sa.Column("unit_cost", sa.Float(), server_default=sa.text("0.0"), nullable=False))


def downgrade() -> None:
    op.drop_column("order_items", "unit_cost")
    op.drop_column("variants", "cost")
    op.drop_column("products", "cost")

    op.add_column(
        "inventory_items",
        sa.Column("warehouse_qty", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
