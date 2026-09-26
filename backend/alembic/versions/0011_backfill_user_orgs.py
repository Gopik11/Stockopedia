"""backfill a Mini-plan organization + owner membership for every existing user

Revision ID: 0011
Revises: 0010
Create Date: 2026-09-26

Every user created before this migration predates the org/membership concept
entirely. Without this backfill they would have no organization at all and,
per the entitlements resolver, no access on their next login. For each user
lacking a membership this creates a personal "<email> workspace" org, an
active Mini subscription (source=manual — nobody paid Stripe for it, this is
a grandfather clause), an owner membership, and points `last_org_id` at it so
login can pick it without prompting.
"""
import re
import uuid
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: Union[str, None] = "0010"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

_SLUG_INVALID = re.compile(r"[^a-z0-9]+")


def _slugify(email: str, user_id: uuid.UUID) -> str:
    local_part = email.split("@", 1)[0].lower()
    base = _SLUG_INVALID.sub("-", local_part).strip("-") or "org"
    return f"{base[:60]}-{user_id.hex[:8]}"


def upgrade() -> None:
    conn = op.get_bind()

    users = conn.execute(
        sa.text(
            """
            SELECT u.id, u.email
            FROM users u
            LEFT JOIN memberships m ON m.user_id = u.id
            WHERE m.id IS NULL
            """
        )
    ).fetchall()

    for user_id, email in users:
        org_id = uuid.uuid4()
        membership_id = uuid.uuid4()
        subscription_id = uuid.uuid4()
        slug = _slugify(email, user_id)

        conn.execute(
            sa.text(
                """
                INSERT INTO organizations (id, name, slug, status, entitlements_ver, feature_overrides)
                VALUES (:id, :name, :slug, 'active', 1, '{}')
                """
            ),
            {"id": org_id, "name": f"{email} workspace", "slug": slug},
        )
        conn.execute(
            sa.text(
                """
                INSERT INTO subscriptions (id, org_id, plan_code, status, source, seats, cancel_at_period_end)
                VALUES (:id, :org_id, 'mini', 'active', 'manual', 3, false)
                """
            ),
            {"id": subscription_id, "org_id": org_id},
        )
        conn.execute(
            sa.text(
                """
                INSERT INTO memberships (id, org_id, user_id, role)
                VALUES (:id, :org_id, :user_id, 'owner')
                """
            ),
            {"id": membership_id, "org_id": org_id, "user_id": user_id},
        )
        conn.execute(
            sa.text("UPDATE users SET last_org_id = :org_id WHERE id = :user_id"),
            {"org_id": org_id, "user_id": user_id},
        )


def downgrade() -> None:
    # Irreversible by design: we cannot tell a backfilled org apart from one a
    # user has since customized (renamed, invited teammates to) without a
    # marker column, and adding one would overreach this migration's purpose.
    pass
