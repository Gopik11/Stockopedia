"""add price_history table

Revision ID: 0002
Revises: 0001
Create Date: 2026-09-15

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "price_history",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "instrument_id", sa.Integer(), sa.ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("price_date", sa.Date(), nullable=False),
        sa.Column("close_price", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("instrument_id", "price_date", name="uq_price_history_instrument_date"),
    )
    op.create_index("ix_price_history_instrument_id", "price_history", ["instrument_id"])


def downgrade() -> None:
    op.drop_index("ix_price_history_instrument_id", table_name="price_history")
    op.drop_table("price_history")
