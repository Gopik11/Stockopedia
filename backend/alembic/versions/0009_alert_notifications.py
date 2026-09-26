"""add alert_notifications table

Revision ID: 0009
Revises: 0008
Create Date: 2026-09-26

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009"
down_revision: Union[str, None] = "0008"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "alert_notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alert_type", sa.String(length=50), nullable=False),
        sa.Column("alert_key", sa.String(length=300), nullable=False),
        sa.Column("message", sa.String(length=500), nullable=False),
        sa.Column("severity", sa.String(length=20), nullable=False),
        sa.Column("first_triggered_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("last_notified_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint(
            "account_id", "alert_type", "alert_key", name="uq_alert_notification_account_type_key"
        ),
    )
    op.create_index("ix_alert_notifications_account_id", "alert_notifications", ["account_id"])


def downgrade() -> None:
    op.drop_index("ix_alert_notifications_account_id", table_name="alert_notifications")
    op.drop_table("alert_notifications")
