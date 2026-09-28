"""add registration_type/lot_method and tax-lot tables

Revision ID: 0018
Revises: 0017
Create Date: 2026-09-28

Additive-only: registration_type/lot_method default every existing account to
taxable/fifo (identical behavior to before this migration), and lots/
lot_closes/wash_sale_flags are a brand-new, parallel ledger — Position.avg_cost
and every existing holdings/dashboard query are untouched. See
app.tax.lots/app.tax.wash_sale for the engine these tables back.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0018"
down_revision: Union[str, None] = "0017"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "accounts",
        sa.Column("registration_type", sa.String(length=20), nullable=False, server_default="taxable"),
    )
    op.add_column(
        "accounts", sa.Column("lot_method", sa.String(length=20), nullable=False, server_default="fifo")
    )

    op.create_table(
        "lots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("instrument_id", sa.Integer(), sa.ForeignKey("instruments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("qty_open", sa.Float(), nullable=False),
        sa.Column("qty_original", sa.Float(), nullable=False),
        sa.Column("cost_per_share", sa.Float(), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_trade_id", sa.Integer(), sa.ForeignKey("trades.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False, server_default="open"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_lots_account_instrument", "lots", ["account_id", "instrument_id"])
    op.create_index("ix_lots_org_id", "lots", ["org_id"])

    op.create_table(
        "lot_closes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lot_id", sa.Integer(), sa.ForeignKey("lots.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sell_trade_id", sa.Integer(), sa.ForeignKey("trades.id", ondelete="CASCADE"), nullable=False),
        sa.Column("qty", sa.Float(), nullable=False),
        sa.Column("proceeds", sa.Float(), nullable=False),
        sa.Column("cost_basis", sa.Float(), nullable=False),
        sa.Column("gain_loss", sa.Float(), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sold_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("term", sa.String(length=2), nullable=False),
        sa.Column("wash_candidate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("wash_matched_qty", sa.Float(), nullable=True),
        sa.Column("wash_disallowed_estimate", sa.Float(), nullable=True),
        sa.Column("ira_trap", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_lot_closes_org_id", "lot_closes", ["org_id"])
    op.create_index("ix_lot_closes_sold_at", "lot_closes", ["sold_at"])

    op.create_table(
        "wash_sale_flags",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("lot_close_id", sa.Integer(), sa.ForeignKey("lot_closes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("replacement_trade_id", sa.Integer(), sa.ForeignKey("trades.id", ondelete="CASCADE"), nullable=False),
        sa.Column("replacement_account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_wash_sale_flags_org_id", "wash_sale_flags", ["org_id"])


def downgrade() -> None:
    op.drop_table("wash_sale_flags")
    op.drop_table("lot_closes")
    op.drop_table("lots")
    op.drop_column("accounts", "lot_method")
    op.drop_column("accounts", "registration_type")
