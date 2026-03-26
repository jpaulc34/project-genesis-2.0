"""Drop service_type column from orders.

Revision ID: 013
Revises: 012
Create Date: 2025-03-01

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "013"
down_revision: Union[str, None] = "012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_column("orders", "service_type")


def downgrade() -> None:
    op.add_column(
        "orders",
        sa.Column("service_type", sa.String(40), server_default=sa.text("'WALK_IN'"), nullable=False),
    )
