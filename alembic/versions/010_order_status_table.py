"""Add order_statuses table and link orders to it.

Revision ID: 010
Revises: 009
Create Date: 2025-03-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "010"
down_revision: Union[str, None] = "009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "order_statuses",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("label", sa.String(80), nullable=False),
        sa.Column("sort_order", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )
    op.create_index("ix_order_statuses_code", "order_statuses", ["code"], unique=True)

    op.execute(sa.text("""
        INSERT INTO order_statuses (id, code, label, sort_order)
        VALUES
            (1, 'ACTIVE', 'Active', 1),
            (2, 'COMPLETED', 'Completed', 2),
            (3, 'CANCELLED', 'Cancelled', 3),
            (4, 'REFUNDED', 'Refunded', 4)
    """))
    # Ensure sequence is set (PostgreSQL) so future inserts get id > 4 if needed
    conn = op.get_bind()
    if conn.dialect.name == "postgresql":
        op.execute(sa.text("""
            SELECT setval(pg_get_serial_sequence('order_statuses', 'id'), (SELECT max(id) FROM order_statuses))
        """))

    op.add_column(
        "orders",
        sa.Column("status_id", sa.Integer(), nullable=True),
    )
    op.execute(sa.text("""
        UPDATE orders
        SET status_id = (SELECT id FROM order_statuses WHERE order_statuses.code = orders.status)
    """))
    op.alter_column(
        "orders",
        "status_id",
        nullable=False,
        server_default=sa.text("1"),
    )
    op.drop_column("orders", "status")
    op.create_foreign_key(
        "fk_orders_status_id_order_statuses",
        "orders", "order_statuses",
        ["status_id"], ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_orders_status_id_order_statuses", "orders", type_="foreignkey")
    op.add_column(
        "orders",
        sa.Column("status", sa.String(40), server_default=sa.text("'ACTIVE'"), nullable=False),
    )
    op.execute(sa.text("""
        UPDATE orders
        SET status = (SELECT code FROM order_statuses WHERE order_statuses.id = orders.status_id)
    """))
    op.drop_column("orders", "status_id")
    op.drop_index("ix_order_statuses_code", table_name="order_statuses")
    op.drop_table("order_statuses")
