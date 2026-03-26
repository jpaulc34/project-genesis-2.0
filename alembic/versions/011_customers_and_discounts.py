"""Add customers, discount_rules, and order discount fields (mechanic discount).

Revision ID: 011
Revises: 010
Create Date: 2025-03-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "011"
down_revision: Union[str, None] = "010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "customers",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("customer_type", sa.String(40), server_default=sa.text("'retail'"), nullable=False),
        sa.Column("discount_percent", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )

    op.create_table(
        "discount_rules",
        sa.Column("id", sa.Integer(), sa.Identity(always=False), primary_key=True),
        sa.Column("customer_type", sa.String(40), nullable=False),
        sa.Column("discount_percent", sa.Float(), server_default=sa.text("0"), nullable=False),
    )
    op.create_index("ix_discount_rules_customer_type", "discount_rules", ["customer_type"], unique=True)

    op.execute(sa.text("""
        INSERT INTO discount_rules (customer_type, discount_percent)
        VALUES ('mechanic', 10)
    """))

    op.add_column(
        "orders",
        sa.Column("customer_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("discount_percent", sa.Float(), nullable=True),
    )
    op.add_column(
        "orders",
        sa.Column("discount_amount", sa.Float(), server_default=sa.text("0"), nullable=False),
    )
    op.create_foreign_key(
        "fk_orders_customer_id_customers",
        "orders", "customers",
        ["customer_id"], ["id"],
        ondelete="SET NULL",
    )
    op.create_index("ix_orders_customer_id", "orders", ["customer_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_orders_customer_id", table_name="orders")
    op.drop_constraint("fk_orders_customer_id_customers", "orders", type_="foreignkey")
    op.drop_column("orders", "discount_amount")
    op.drop_column("orders", "discount_percent")
    op.drop_column("orders", "customer_id")
    op.drop_index("ix_discount_rules_customer_type", table_name="discount_rules")
    op.drop_table("discount_rules")
    op.drop_table("customers")
