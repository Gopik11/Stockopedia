"""add organizations.kind/display_name; org_id on accounts/trades/positions

Revision ID: 0013
Revises: 0012
Create Date: 2026-09-27

Every account today is reachable through exactly one owning user, and every
user has exactly one membership as of migration 0011's backfill (personal
workspace on register, or an explicit membership from an invite/provision).
So backfilling accounts.org_id is: for each account, find its owner's
membership — preferring the org matching their last_org_id, falling back to
their oldest membership if that's somehow unset — then copy that org_id down
onto every trade/position through their parent account.

org_id becomes NOT NULL at the end: every code path that creates an account
after this migration must supply one (see app.portfolio.crud/service), so a
null here would only mean the backfill logic missed a row, which should fail
loudly rather than silently ship an unscoped account.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0013"
down_revision: Union[str, None] = "0012"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("organizations", sa.Column("kind", sa.String(length=20), nullable=False, server_default="personal"))
    op.add_column("organizations", sa.Column("display_name", sa.String(length=200), nullable=True))

    op.add_column("accounts", sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("trades", sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("positions", sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))

    conn = op.get_bind()

    accounts = conn.execute(sa.text("SELECT id, user_id FROM accounts")).fetchall()
    for account_id, user_id in accounts:
        row = conn.execute(
            sa.text(
                """
                SELECT m.org_id
                FROM memberships m
                JOIN users u ON u.id = m.user_id
                WHERE m.user_id = :user_id
                ORDER BY CASE WHEN m.org_id = u.last_org_id THEN 0 ELSE 1 END ASC, m.created_at ASC
                LIMIT 1
                """
            ),
            {"user_id": user_id},
        ).fetchone()
        if row is None:
            raise RuntimeError(
                f"Account {account_id}'s owner {user_id} has no membership — "
                "migration 0011 should have guaranteed one for every user."
            )
        conn.execute(sa.text("UPDATE accounts SET org_id = :org_id WHERE id = :account_id"), {"org_id": row[0], "account_id": account_id})

    conn.execute(sa.text("UPDATE trades SET org_id = accounts.org_id FROM accounts WHERE trades.account_id = accounts.id"))
    conn.execute(sa.text("UPDATE positions SET org_id = accounts.org_id FROM accounts WHERE positions.account_id = accounts.id"))

    op.drop_constraint("uq_account_user_name", "accounts", type_="unique")
    op.alter_column("accounts", "org_id", nullable=False)
    op.create_foreign_key("fk_accounts_org_id", "accounts", "organizations", ["org_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_accounts_org_id", "accounts", ["org_id"])
    op.create_unique_constraint("uq_account_org_name", "accounts", ["org_id", "name"])

    op.alter_column("trades", "org_id", nullable=False)
    op.create_foreign_key("fk_trades_org_id", "trades", "organizations", ["org_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_trades_org_id", "trades", ["org_id"])

    op.alter_column("positions", "org_id", nullable=False)
    op.create_foreign_key("fk_positions_org_id", "positions", "organizations", ["org_id"], ["id"], ondelete="CASCADE")
    op.create_index("ix_positions_org_id", "positions", ["org_id"])


def downgrade() -> None:
    op.drop_index("ix_positions_org_id", table_name="positions")
    op.drop_constraint("fk_positions_org_id", "positions", type_="foreignkey")
    op.drop_column("positions", "org_id")

    op.drop_index("ix_trades_org_id", table_name="trades")
    op.drop_constraint("fk_trades_org_id", "trades", type_="foreignkey")
    op.drop_column("trades", "org_id")

    op.drop_constraint("uq_account_org_name", "accounts", type_="unique")
    op.drop_index("ix_accounts_org_id", table_name="accounts")
    op.drop_constraint("fk_accounts_org_id", "accounts", type_="foreignkey")
    op.drop_column("accounts", "org_id")
    op.create_unique_constraint("uq_account_user_name", "accounts", ["user_id", "name"])

    op.drop_column("organizations", "display_name")
    op.drop_column("organizations", "kind")
