"""add signals table

Revision ID: 0003
Revises: 0002
Create Date: 2026-09-17

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003"
down_revision: Union[str, None] = "0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asset", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("volatility_forecast", sa.Float(), nullable=True),
        sa.Column("regime", sa.String(length=50), nullable=True),
        sa.Column("trend_direction", sa.Float(), nullable=True),
        sa.Column("factor_drift", sa.JSON(), nullable=True),
        sa.Column("correlation_spike_prob", sa.Float(), nullable=True),
        sa.Column("stress_impact", sa.JSON(), nullable=True),
        sa.Column("ml_prob_up", sa.Float(), nullable=True),
        sa.Column("ml_prob_down", sa.Float(), nullable=True),
        sa.Column("anomaly_score", sa.Float(), nullable=True),
        sa.Column("forward_volatility", sa.Float(), nullable=True),
        sa.Column("expected_drawdown", sa.Float(), nullable=True),
        sa.Column("actionable_insights", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("portfolio_id", "asset", "date", name="uq_signal_portfolio_asset_date"),
    )
    op.create_index("ix_signals_portfolio_id", "signals", ["portfolio_id"])
    op.create_index("ix_signals_date", "signals", ["date"])


def downgrade() -> None:
    op.drop_index("ix_signals_date", table_name="signals")
    op.drop_index("ix_signals_portfolio_id", table_name="signals")
    op.drop_table("signals")
