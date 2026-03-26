"""User status -> is_active boolean.

Revision ID: 004
Revises: 003
Create Date: 2025

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=True))
    op.execute(sa.text("UPDATE users SET is_active = true"))
    op.alter_column("users", "is_active", nullable=False)
    op.drop_column("users", "status")


def downgrade() -> None:
    op.add_column("users", sa.Column("status", sa.String(50), server_default=sa.text("'Offline'"), nullable=False))
    op.execute(sa.text("UPDATE users SET status = 'Online' WHERE is_active = true"))
    op.execute(sa.text("UPDATE users SET status = 'Offline' WHERE is_active = false"))
    op.drop_column("users", "is_active")
