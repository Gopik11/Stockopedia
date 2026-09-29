"""raise mini's account_limit from 1 to 3

Revision ID: 0019
Revises: 0018
Create Date: 2026-09-29

Mini's account_limit=1 (set by 0015) blocked the exact multi-account
household the tax-lot feature is built for: a taxable brokerage plus a
traditional and a Roth IRA can't coexist in one workspace at 1. Raising it to
3 is additive-only — it only ever loosens the cap, never tightens it, and an
org with an explicit account_limit_override is unaffected either way.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: Union[str, None] = "0018"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=3))


def downgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=1))
