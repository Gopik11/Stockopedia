"""add signal_performance and signal_metrics tables

Revision ID: 0005
Revises: 0004
Create Date: 2026-09-24

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: Union[str, None] = "0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "signal_performance",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("signal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("signals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asset", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("horizon_return_1d", sa.Float(), nullable=True),
        sa.Column("horizon_return_3d", sa.Float(), nullable=True),
        sa.Column("horizon_return_7d", sa.Float(), nullable=True),
        sa.Column("realized_vol", sa.Float(), nullable=True),
        sa.Column("realized_regime", sa.String(length=50), nullable=True),
        sa.Column("hit_rate", sa.Float(), nullable=True),
        sa.Column("error", sa.Float(), nullable=True),
        sa.Column("alpha_contribution", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("signal_id", name="uq_signal_performance_signal"),
    )
    op.create_index("ix_signal_performance_portfolio_id", "signal_performance", ["portfolio_id"])
    op.create_index("ix_signal_performance_user_id", "signal_performance", ["user_id"])
    op.create_index("ix_signal_performance_date", "signal_performance", ["date"])

    op.create_table(
        "signal_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("asset", sa.String(length=20), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("metrics_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "user_id", "portfolio_id", "asset", "date", name="uq_signal_metrics_user_portfolio_asset_date"
        ),
    )
    op.create_index("ix_signal_metrics_portfolio_id", "signal_metrics", ["portfolio_id"])
    op.create_index("ix_signal_metrics_date", "signal_metrics", ["date"])


def downgrade() -> None:
    op.drop_index("ix_signal_metrics_date", table_name="signal_metrics")
    op.drop_index("ix_signal_metrics_portfolio_id", table_name="signal_metrics")
    op.drop_table("signal_metrics")

    op.drop_index("ix_signal_performance_date", table_name="signal_performance")
    op.drop_index("ix_signal_performance_user_id", table_name="signal_performance")
    op.drop_index("ix_signal_performance_portfolio_id", table_name="signal_performance")
    op.drop_table("signal_performance")
