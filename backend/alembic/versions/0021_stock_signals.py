"""add stock_signals table

Revision ID: 0021
Revises: 0020
Create Date: 2026-09-29

Global (not org-scoped) daily scores for the Stock Signals Lab — see
app.stock_signals and app.db.models.stock_signal. Additive only.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0021"
down_revision: Union[str, None] = "0020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "stock_signals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("run_date", sa.Date(), nullable=False),
        sa.Column("symbol", sa.String(length=20), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("sector", sa.String(length=100), nullable=False),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("financial_score", sa.Float(), nullable=False),
        sa.Column("trend_score_day", sa.Float(), nullable=False),
        sa.Column("trend_score_week", sa.Float(), nullable=False),
        sa.Column("trend_score_month", sa.Float(), nullable=False),
        sa.Column("sector_score", sa.Float(), nullable=False),
        sa.Column("sentiment_score", sa.Float(), nullable=False),
        sa.Column("composite_day", sa.Float(), nullable=False),
        sa.Column("composite_week", sa.Float(), nullable=False),
        sa.Column("composite_month", sa.Float(), nullable=False),
        sa.Column("direction_day", sa.String(length=30), nullable=False),
        sa.Column("direction_week", sa.String(length=30), nullable=False),
        sa.Column("direction_month", sa.String(length=30), nullable=False),
        sa.Column("key_reasons", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("universe_as_of", sa.String(length=20), nullable=True),
        sa.Column("engine_version", sa.String(length=40), nullable=False),
        sa.Column("computed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("run_date", "symbol", name="uq_stock_signal_run_date_symbol"),
    )
    op.create_index("ix_stock_signals_run_date", "stock_signals", ["run_date"])


def downgrade() -> None:
    op.drop_index("ix_stock_signals_run_date", table_name="stock_signals")
    op.drop_table("stock_signals")
