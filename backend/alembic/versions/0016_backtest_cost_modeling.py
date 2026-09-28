"""add cost-of-trading fields to backtest_results

Revision ID: 0016
Revises: 0015
Create Date: 2026-09-28

The walk-forward backtest's mean_daily_strategy_return was a gross, free-to-
trade paper return — no real account trades for free. These columns record
the cost assumptions (fee_bps, slippage_bps) a run used, the resulting
net-of-cost return, and how many actual position changes ("trades") occurred,
so an existing/no-cost run reads as fee_bps=0.0, slippage_bps=0.0 rather than
a NULL that could be mistaken for "unknown."
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: Union[str, None] = "0015"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("backtest_results", sa.Column("mean_daily_strategy_return_net_of_costs", sa.Float(), nullable=True))
    op.add_column("backtest_results", sa.Column("num_trades", sa.Integer(), nullable=True))
    op.add_column("backtest_results", sa.Column("fee_bps", sa.Float(), nullable=False, server_default="0.0"))
    op.add_column("backtest_results", sa.Column("slippage_bps", sa.Float(), nullable=False, server_default="0.0"))


def downgrade() -> None:
    op.drop_column("backtest_results", "slippage_bps")
    op.drop_column("backtest_results", "fee_bps")
    op.drop_column("backtest_results", "num_trades")
    op.drop_column("backtest_results", "mean_daily_strategy_return_net_of_costs")
