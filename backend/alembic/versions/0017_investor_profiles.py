"""add investor_profiles table

Revision ID: 0017
Revises: 0016
Create Date: 2026-09-28

Persists the Model Portfolio Builder's intake per org, so the "7 questions"
don't need re-entering on every visit — see app.db.models.investor_profile
and app.model_portfolio.profile_crud.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0017"
down_revision: Union[str, None] = "0016"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "investor_profiles",
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("investment_amount", sa.Float(), nullable=False),
        sa.Column("contribution_frequency", sa.String(length=20), nullable=False, server_default="lump_sum"),
        sa.Column("time_horizon", sa.String(length=20), nullable=False),
        sa.Column("risk_tolerance", sa.String(length=20), nullable=False),
        sa.Column("return_expectation", sa.String(length=20), nullable=False),
        sa.Column("preferred_sectors", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("avoid_sectors", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
        sa.Column("liquidity_tolerance", sa.String(length=20), nullable=False, server_default="medium"),
        sa.Column("cap_preference", sa.String(length=20), nullable=False, server_default="any"),
        sa.Column("dividend_preference", sa.String(length=20), nullable=False, server_default="any"),
        sa.Column("notes", sa.String(length=2000), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )


def downgrade() -> None:
    op.drop_table("investor_profiles")
