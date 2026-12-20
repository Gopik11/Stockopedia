"""enforce one account per tenant on all plans

Revision ID: 0031
Revises: 0030
Create Date: 2026-12-20

Product decision: every workspace (tenant) has exactly one portfolio book.
Mini was already at 1 (migration 0029). This brings Enterprise and any other
plans to the same rule. Existing orgs that already have more than one account
keep them (no data deletion), but cannot create additional accounts.
Organization-level account_limit_override values above 1 are reset to 1 so
the limit cannot be silently raised via an old override.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0031"
down_revision: Union[str, None] = "0030"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    # All public plans: exactly one account per workspace
    op.execute(plans.update().values(account_limit=1))

    orgs = sa.table(
        "organizations",
        sa.column("id", sa.Uuid),
        sa.column("account_limit_override", sa.Integer),
    )
    # Cap any existing override at 1 so operators cannot keep multi-account via override
    op.execute(
        orgs.update()
        .where(orgs.c.account_limit_override.isnot(None))
        .where(orgs.c.account_limit_override > 1)
        .values(account_limit_override=1)
    )


def downgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    # Restore previous known defaults (best-effort)
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=1))
    op.execute(plans.update().where(plans.c.code == "enterprise").values(account_limit=5))
