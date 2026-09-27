"""add org_id to lab/secondary tables, backfilled from their parent account

Revision ID: 0014
Revises: 0013
Create Date: 2026-09-27

signals/signal_metrics/signal_performance/weekly_reports/optimization_results
are keyed by portfolio_id (accounts.id); broker_credentials/alert_notifications
are keyed directly by account_id. Every one of those accounts now has an
org_id (migration 0013), so this is a straight copy-down, no per-row lookup
needed. user_id stays on every table that has it — it's creator/audit
metadata now, not the tenant key; access control never reads it.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0014"
down_revision: Union[str, None] = "0013"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

TABLES_BY_PORTFOLIO_ID = ["signals", "signal_metrics", "signal_performance", "weekly_reports", "optimization_results"]
TABLES_BY_ACCOUNT_ID = ["broker_credentials", "alert_notifications"]


def upgrade() -> None:
    conn = op.get_bind()

    for table in TABLES_BY_PORTFOLIO_ID + TABLES_BY_ACCOUNT_ID:
        op.add_column(table, sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True))

    for table in TABLES_BY_PORTFOLIO_ID:
        conn.execute(sa.text(f"UPDATE {table} SET org_id = accounts.org_id FROM accounts WHERE {table}.portfolio_id = accounts.id"))
    for table in TABLES_BY_ACCOUNT_ID:
        conn.execute(sa.text(f"UPDATE {table} SET org_id = accounts.org_id FROM accounts WHERE {table}.account_id = accounts.id"))

    for table in TABLES_BY_PORTFOLIO_ID + TABLES_BY_ACCOUNT_ID:
        op.alter_column(table, "org_id", nullable=False)
        op.create_foreign_key(f"fk_{table}_org_id", table, "organizations", ["org_id"], ["id"], ondelete="CASCADE")
        op.create_index(f"ix_{table}_org_id", table, ["org_id"])

    # These three tables' real uniqueness key becomes the workspace's account,
    # not whichever member triggered the run — so any member re-running a
    # report/optimization/broker-connect for a shared account updates the one
    # row the whole workspace sees, instead of forking a per-member copy.
    op.drop_constraint("uq_broker_credential_user_account_broker", "broker_credentials", type_="unique")
    op.create_unique_constraint(
        "uq_broker_credential_org_account_broker", "broker_credentials", ["org_id", "account_id", "broker"]
    )
    op.drop_constraint("uq_weekly_report_user_portfolio_week", "weekly_reports", type_="unique")
    op.create_unique_constraint(
        "uq_weekly_report_org_portfolio_week", "weekly_reports", ["org_id", "portfolio_id", "week_end"]
    )
    op.drop_constraint("uq_optimization_result_user_portfolio_date", "optimization_results", type_="unique")
    op.create_unique_constraint(
        "uq_optimization_result_org_portfolio_date", "optimization_results", ["org_id", "portfolio_id", "date"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_optimization_result_org_portfolio_date", "optimization_results", type_="unique")
    op.create_unique_constraint(
        "uq_optimization_result_user_portfolio_date", "optimization_results", ["user_id", "portfolio_id", "date"]
    )
    op.drop_constraint("uq_weekly_report_org_portfolio_week", "weekly_reports", type_="unique")
    op.create_unique_constraint(
        "uq_weekly_report_user_portfolio_week", "weekly_reports", ["user_id", "portfolio_id", "week_end"]
    )
    op.drop_constraint("uq_broker_credential_org_account_broker", "broker_credentials", type_="unique")
    op.create_unique_constraint(
        "uq_broker_credential_user_account_broker", "broker_credentials", ["user_id", "account_id", "broker"]
    )

    for table in TABLES_BY_PORTFOLIO_ID + TABLES_BY_ACCOUNT_ID:
        op.drop_index(f"ix_{table}_org_id", table_name=table)
        op.drop_constraint(f"fk_{table}_org_id", table, type_="foreignkey")
        op.drop_column(table, "org_id")
