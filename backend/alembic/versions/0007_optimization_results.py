"""add optimization_results table

Revision ID: 0007
Revises: 0006
Create Date: 2026-10-15

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007"
down_revision: Union[str, None] = "0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "optimization_results",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("portfolio_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("optimal_weights", sa.JSON(), nullable=False),
        sa.Column("rationale", sa.JSON(), nullable=False),
        sa.Column("risk_metrics", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "portfolio_id", "date", name="uq_optimization_result_user_portfolio_date"),
    )
    op.create_index("ix_optimization_results_portfolio_id", "optimization_results", ["portfolio_id"])
    op.create_index("ix_optimization_results_user_id", "optimization_results", ["user_id"])
    op.create_index("ix_optimization_results_date", "optimization_results", ["date"])


def downgrade() -> None:
    op.drop_index("ix_optimization_results_date", table_name="optimization_results")
    op.drop_index("ix_optimization_results_user_id", table_name="optimization_results")
    op.drop_index("ix_optimization_results_portfolio_id", table_name="optimization_results")
    op.drop_table("optimization_results")
