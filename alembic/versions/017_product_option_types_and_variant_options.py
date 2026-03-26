"""Product option types table and variant.options JSONB.

Revision ID: 017
Revises: 016
Create Date: 2026-03-16

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "017"
down_revision: Union[str, None] = "016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add options JSONB column to variants (default empty object)
    op.add_column(
        "variants",
        sa.Column(
            "options",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )

    # Create product_option_types table
    op.create_table(
        "product_option_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "product_id",
            sa.Integer(),
            sa.ForeignKey("products.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("name", sa.String(length=80), nullable=False),
    )
    op.create_index(
        "ix_product_option_types_product_id",
        "product_option_types",
        ["product_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_product_option_types_product_id", table_name="product_option_types")
    op.drop_table("product_option_types")
    op.drop_column("variants", "options")

