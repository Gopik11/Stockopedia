"""Add broker order identity and a scoped uniqueness constraint.

Revision ID: 0031
Revises: 0030
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: Union[str, None] = "0030"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("trades", sa.Column("external_order_id", sa.String(length=128), nullable=True))
    op.create_unique_constraint(
        "uq_trade_broker_order", "trades", ["account_id", "broker", "external_order_id"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_trade_broker_order", "trades", type_="unique")
    op.drop_column("trades", "external_order_id")
