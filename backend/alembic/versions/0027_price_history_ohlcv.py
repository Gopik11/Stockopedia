"""add open/high/low/volume to price_history

Revision ID: 0027
Revises: 0026
Create Date: 2026-11-20

Price history kept only the close. Daily high/low feed ATR-based ranges and
volume feeds liquidity checks (tax-loss harvesting, screening). Nullable and
additive: existing rows keep working and are filled in on their next fetch.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0027"
down_revision: Union[str, None] = "0026"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("price_history", sa.Column("open_price", sa.Float(), nullable=True))
    op.add_column("price_history", sa.Column("high_price", sa.Float(), nullable=True))
    op.add_column("price_history", sa.Column("low_price", sa.Float(), nullable=True))
    op.add_column("price_history", sa.Column("volume", sa.BigInteger(), nullable=True))


def downgrade() -> None:
    op.drop_column("price_history", "volume")
    op.drop_column("price_history", "low_price")
    op.drop_column("price_history", "high_price")
    op.drop_column("price_history", "open_price")
