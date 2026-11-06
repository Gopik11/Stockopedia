"""add trades.broker

Revision ID: 0025
Revises: 0024
Create Date: 2026-11-06

The broker a trade was placed through (e.g. from a "Broker" column in an
imported transactions file). Per trade, not just per account, because one
account's history can span brokers. Nullable and additive only.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0025"
down_revision: Union[str, None] = "0024"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("trades", sa.Column("broker", sa.String(length=100), nullable=True))


def downgrade() -> None:
    op.drop_column("trades", "broker")
