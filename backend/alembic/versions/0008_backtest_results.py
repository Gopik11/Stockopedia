"""add backtest_results table

Revision ID: 0008
Revises: 0007
Create Date: 2026-09-18

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0008"
down_revision: Union[str, None] = "0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "backtest_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("model_type", sa.String(length=30), nullable=False),
        sa.Column("sample_size", sa.Integer(), nullable=False),
        sa.Column("date_range_start", sa.Date(), nullable=True),
        sa.Column("date_range_end", sa.Date(), nullable=True),
        sa.Column("hit_rate", sa.Float(), nullable=True),
        sa.Column("precision", sa.Float(), nullable=True),
        sa.Column("recall", sa.Float(), nullable=True),
        sa.Column("baseline_always_up_hit_rate", sa.Float(), nullable=True),
        sa.Column("baseline_random_hit_rate", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("beats_always_up_baseline", sa.Boolean(), nullable=True),
        sa.Column("beats_random_baseline", sa.Boolean(), nullable=True),
        sa.Column("mean_daily_strategy_return", sa.Float(), nullable=True),
        sa.Column("mean_daily_buy_and_hold_return", sa.Float(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("symbol", "model_type", name="uq_backtest_result_symbol_model"),
    )
    op.create_index("ix_backtest_results_symbol", "backtest_results", ["symbol"])


def downgrade() -> None:
    op.drop_index("ix_backtest_results_symbol", table_name="backtest_results")
    op.drop_table("backtest_results")
