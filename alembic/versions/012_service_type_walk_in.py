"""Change order service_type from DINE_IN/TAKEAWAY to WALK_IN (autopart store).

Revision ID: 012
Revises: 011
Create Date: 2025-03-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "012"
down_revision: Union[str, None] = "011"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Backfill existing rows that used restaurant-style types
    op.execute(
        sa.text(
            "UPDATE orders SET service_type = 'WALK_IN' "
            "WHERE service_type IN ('DINE_IN', 'TAKEAWAY', 'TAKE_OUT')"
        )
    )
    op.alter_column(
        "orders",
        "service_type",
        existing_type=sa.String(40),
        server_default=sa.text("'WALK_IN'"),
    )


def downgrade() -> None:
    op.alter_column(
        "orders",
        "service_type",
        existing_type=sa.String(40),
        server_default=sa.text("'DINE_IN'"),
    )
