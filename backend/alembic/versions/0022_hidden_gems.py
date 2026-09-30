"""add hidden_gem_scans and hidden_gems tables

Revision ID: 0022
Revises: 0021
Create Date: 2026-09-30

Global (not org-scoped) weekly discovery scans for the Hidden Gems Lab — see
app.hidden_gems and app.db.models.hidden_gem. Additive only.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0022"
down_revision: Union[str, None] = "0021"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "hidden_gem_scans",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("scan_date", sa.Date(), nullable=False, unique=True),
        sa.Column("frequency", sa.String(length=20), nullable=False),
        sa.Column("universe_size", sa.Integer(), nullable=False),
        sa.Column("finalists", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("engine_version", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
    )
    op.create_table(
        "hidden_gems",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "scan_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("hidden_gem_scans.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("rank", sa.Integer(), nullable=False),
        sa.Column("ticker", sa.String(length=20), nullable=False),
        sa.Column("company_name", sa.String(length=255), nullable=False),
        sa.Column("exchange", sa.String(length=40), nullable=False),
        sa.Column("sector", sa.String(length=100), nullable=False),
        sa.Column("industry", sa.String(length=150), nullable=False),
        sa.Column("market_cap", sa.Float(), nullable=True),
        sa.Column("market_cap_category", sa.String(length=10), nullable=False),
        sa.Column("hidden_gem_score", sa.Float(), nullable=False),
        sa.Column("label", sa.String(length=40), nullable=False),
        sa.Column("score_f", sa.Float(), nullable=False),
        sa.Column("score_g", sa.Float(), nullable=False),
        sa.Column("score_v", sa.Float(), nullable=False),
        sa.Column("score_m", sa.Float(), nullable=False),
        sa.Column("score_s", sa.Float(), nullable=False),
        sa.Column("score_n", sa.Float(), nullable=False),
        sa.Column("score_i", sa.Float(), nullable=False),
        sa.Column("score_r", sa.Float(), nullable=False),
        sa.Column("company_sentiment", sa.Float(), nullable=True),
        sa.Column("sentiment_delta", sa.Float(), nullable=True),
        sa.Column("is_finalist", sa.Boolean(), nullable=False),
        sa.Column("key_drivers", sa.JSON(), nullable=False),
        sa.Column("risk_notes", sa.JSON(), nullable=False),
        sa.Column("assumptions", sa.JSON(), nullable=False),
        sa.Column("inputs", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("scan_id", "ticker", name="uq_hidden_gem_scan_ticker"),
    )
    op.create_index("ix_hidden_gems_scan_rank", "hidden_gems", ["scan_id", "rank"])
    op.create_index("ix_hidden_gems_scan_sector", "hidden_gems", ["scan_id", "sector"])
    op.create_index("ix_hidden_gems_scan_cap", "hidden_gems", ["scan_id", "market_cap_category"])


def downgrade() -> None:
    op.drop_index("ix_hidden_gems_scan_cap", table_name="hidden_gems")
    op.drop_index("ix_hidden_gems_scan_sector", table_name="hidden_gems")
    op.drop_index("ix_hidden_gems_scan_rank", table_name="hidden_gems")
    op.drop_table("hidden_gems")
    op.drop_table("hidden_gem_scans")
