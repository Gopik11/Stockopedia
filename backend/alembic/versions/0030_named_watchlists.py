"""named watchlists

Revision ID: 0030
Revises: 0029
Create Date: 2026-12-09

Users can save multiple named watchlists (e.g. AI Momentum, Banks) and reopen
them later. Existing flat symbols are moved onto an auto-created "Default" list.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0030"
down_revision: Union[str, None] = "0029"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "watchlists",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_watchlists_user_id", "watchlists", ["user_id"])
    op.create_index("ix_watchlists_org_id", "watchlists", ["org_id"])
    op.create_unique_constraint("uq_watchlist_user_org_name", "watchlists", ["user_id", "org_id", "name"])

    op.add_column(
        "watchlist_items",
        sa.Column("list_id", postgresql.UUID(as_uuid=True), nullable=True),
    )

    # Backfill: one Default list per (user_id, org_id) that already has items.
    conn = op.get_bind()
    rows = conn.execute(
        sa.text("SELECT DISTINCT user_id, org_id FROM watchlist_items")
    ).fetchall()
    for user_id, org_id in rows:
        list_id = conn.execute(sa.text("SELECT gen_random_uuid()")).scalar()
        if org_id is None:
            conn.execute(
                sa.text(
                    "INSERT INTO watchlists (id, user_id, org_id, name) VALUES (:id, :uid, NULL, 'Default')"
                ),
                {"id": list_id, "uid": user_id},
            )
            conn.execute(
                sa.text(
                    "UPDATE watchlist_items SET list_id = :lid WHERE user_id = :uid AND org_id IS NULL"
                ),
                {"lid": list_id, "uid": user_id},
            )
        else:
            conn.execute(
                sa.text(
                    "INSERT INTO watchlists (id, user_id, org_id, name) VALUES (:id, :uid, :oid, 'Default')"
                ),
                {"id": list_id, "uid": user_id, "oid": org_id},
            )
            conn.execute(
                sa.text(
                    "UPDATE watchlist_items SET list_id = :lid WHERE user_id = :uid AND org_id = :oid"
                ),
                {"lid": list_id, "uid": user_id, "oid": org_id},
            )

    # Drop legacy unique constraint if present.
    try:
        op.drop_constraint("uq_watchlist_user_org_symbol", "watchlist_items", type_="unique")
    except Exception:
        pass

    op.alter_column("watchlist_items", "list_id", nullable=False)
    op.create_foreign_key(
        "fk_watchlist_items_list_id",
        "watchlist_items",
        "watchlists",
        ["list_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_index("ix_watchlist_items_list_id", "watchlist_items", ["list_id"])
    op.create_unique_constraint("uq_watchlist_list_symbol", "watchlist_items", ["list_id", "symbol"])


def downgrade() -> None:
    op.drop_constraint("uq_watchlist_list_symbol", "watchlist_items", type_="unique")
    op.drop_constraint("fk_watchlist_items_list_id", "watchlist_items", type_="foreignkey")
    op.drop_index("ix_watchlist_items_list_id", table_name="watchlist_items")
    op.drop_column("watchlist_items", "list_id")
    op.drop_table("watchlists")
    op.create_unique_constraint(
        "uq_watchlist_user_org_symbol", "watchlist_items", ["user_id", "org_id", "symbol"]
    )
