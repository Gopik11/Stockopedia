"""add users table, broker_credentials table, and user_id scoping

Revision ID: 0004
Revises: 0003
Create Date: 2026-09-18

This is a breaking schema change (accounts.user_id and signals.user_id become
required, non-nullable FKs) — acceptable because no production data exists on
this platform yet. A real migration path against live data would need to
backfill a default/migration user before adding the NOT NULL constraint.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004"
down_revision: Union[str, None] = "0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    op.drop_constraint("accounts_name_key", "accounts", type_="unique")
    op.add_column("accounts", sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key("fk_accounts_user_id", "accounts", "users", ["user_id"], ["id"], ondelete="CASCADE")
    op.alter_column("accounts", "user_id", nullable=False)
    op.create_unique_constraint("uq_account_user_name", "accounts", ["user_id", "name"])

    op.alter_column("signals", "user_id", existing_type=postgresql.UUID(as_uuid=True), nullable=False)
    op.create_foreign_key("fk_signals_user_id", "signals", "users", ["user_id"], ["id"], ondelete="CASCADE")

    op.create_table(
        "broker_credentials",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("broker", sa.String(length=50), nullable=False, server_default="alpaca"),
        sa.Column("api_key_encrypted", sa.String(), nullable=False),
        sa.Column("api_secret_encrypted", sa.String(), nullable=False),
        sa.Column("base_url", sa.String(length=255), nullable=False, server_default="https://paper-api.alpaca.markets"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "account_id", "broker", name="uq_broker_credential_user_account_broker"),
    )


def downgrade() -> None:
    op.drop_table("broker_credentials")
    op.drop_constraint("fk_signals_user_id", "signals", type_="foreignkey")
    op.alter_column("signals", "user_id", existing_type=postgresql.UUID(as_uuid=True), nullable=True)
    op.drop_constraint("uq_account_user_name", "accounts", type_="unique")
    op.drop_constraint("fk_accounts_user_id", "accounts", type_="foreignkey")
    op.drop_column("accounts", "user_id")
    op.create_unique_constraint("accounts_name_key", "accounts", ["name"])
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
