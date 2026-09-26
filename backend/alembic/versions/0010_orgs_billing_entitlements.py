"""add plans, organizations, memberships, subscriptions, billing_events, audit_log; extend users

Revision ID: 0010
Revises: 0009
Create Date: 2026-09-26

Adds the multi-tenant billing/entitlements schema. `users` gains four nullable
columns so this is non-breaking for existing rows; a separate migration (0011)
backfills a Mini-plan organization + membership for every pre-existing user.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0010"
down_revision: Union[str, None] = "0009"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

OPEN_STATUSES = ("incomplete", "trialing", "active", "past_due", "paused")


def upgrade() -> None:
    op.create_table(
        "plans",
        sa.Column("code", sa.String(length=30), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("edition", sa.String(length=20), nullable=False),
        sa.Column("price_cents", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=10), nullable=False, server_default="usd"),
        sa.Column("interval", sa.String(length=20), nullable=False, server_default="month"),
        sa.Column("trial_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("seat_limit", sa.Integer(), nullable=True),
        sa.Column("features", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "organizations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=220), nullable=False, unique=True),
        sa.Column("billing_email", sa.String(length=255), nullable=True),
        sa.Column("stripe_customer_id", sa.String(length=255), nullable=True, unique=True),
        sa.Column("edition_override", sa.String(length=20), nullable=True),
        sa.Column("feature_overrides", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("seat_limit_override", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="active"),
        sa.Column("entitlements_ver", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_organizations_slug", "organizations", ["slug"], unique=True)

    op.create_table(
        "memberships",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=20), nullable=False, server_default="owner"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("org_id", "user_id", name="uq_membership_org_user"),
    )

    op.create_table(
        "subscriptions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("plan_code", sa.String(length=30), sa.ForeignKey("plans.code"), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="trialing"),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="manual"),
        sa.Column("stripe_subscription_id", sa.String(length=255), nullable=True, unique=True),
        sa.Column("current_period_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("current_period_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("trial_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_at_period_end", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("seats", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "uq_subscription_one_open_per_org",
        "subscriptions",
        ["org_id"],
        unique=True,
        postgresql_where=sa.column("status").in_(OPEN_STATUSES),
    )

    op.create_table(
        "billing_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("provider", sa.String(length=30), nullable=False, server_default="stripe"),
        sa.Column("event_id", sa.String(length=255), nullable=False),
        sa.Column("type", sa.String(length=100), nullable=False),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.String(length=1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("provider", "event_id", name="uq_billing_event_provider_event_id"),
    )

    op.create_table(
        "audit_log",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("target", sa.String(length=255), nullable=True),
        sa.Column("meta", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="{}"),
        sa.Column("ip", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.add_column("users", sa.Column("is_platform_admin", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("users", sa.Column("platform_role", sa.String(length=20), nullable=True))
    op.add_column("users", sa.Column("last_org_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.add_column("users", sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True))
    op.create_foreign_key("fk_users_last_org_id", "users", "organizations", ["last_org_id"], ["id"], ondelete="SET NULL")

    plans_table = sa.table(
        "plans",
        sa.column("code", sa.String),
        sa.column("name", sa.String),
        sa.column("edition", sa.String),
        sa.column("price_cents", sa.Integer),
        sa.column("currency", sa.String),
        sa.column("interval", sa.String),
        sa.column("trial_days", sa.Integer),
        sa.column("seat_limit", sa.Integer),
        sa.column("features", postgresql.JSONB),
        sa.column("is_public", sa.Boolean),
        sa.column("active", sa.Boolean),
    )
    mini_features = {
        "labs": False,
        "roles": False,
        "audit": False,
        "multi_book_rollup": False,
        "ai_notes": True,
        "weekly_pdf": True,
        "broker_import": True,
        "sso": False,
    }
    enterprise_features = {
        "labs": True,
        "roles": True,
        "audit": True,
        "multi_book_rollup": True,
        "ai_notes": True,
        "weekly_pdf": True,
        "broker_import": True,
        "sso": True,
    }
    op.bulk_insert(
        plans_table,
        [
            {
                "code": "mini",
                "name": "Mini",
                "edition": "mini",
                "price_cents": 4900,
                "currency": "usd",
                "interval": "month",
                "trial_days": 14,
                "seat_limit": 3,
                "features": mini_features,
                "is_public": True,
                "active": True,
            },
            {
                "code": "enterprise",
                "name": "Enterprise",
                "edition": "enterprise",
                "price_cents": 249000,
                "currency": "usd",
                "interval": "month",
                "trial_days": 14,
                "seat_limit": 25,
                "features": enterprise_features,
                "is_public": True,
                "active": True,
            },
            {
                "code": "internal",
                "name": "Internal",
                "edition": "enterprise",
                "price_cents": 0,
                "currency": "usd",
                "interval": "month",
                "trial_days": 0,
                "seat_limit": None,
                "features": enterprise_features,
                "is_public": False,
                "active": True,
            },
        ],
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_last_org_id", "users", type_="foreignkey")
    op.drop_column("users", "disabled_at")
    op.drop_column("users", "last_org_id")
    op.drop_column("users", "platform_role")
    op.drop_column("users", "is_platform_admin")

    op.drop_table("audit_log")
    op.drop_table("billing_events")
    op.drop_index("uq_subscription_one_open_per_org", table_name="subscriptions")
    op.drop_table("subscriptions")
    op.drop_table("memberships")
    op.drop_index("ix_organizations_slug", table_name="organizations")
    op.drop_table("organizations")
    op.drop_table("plans")
