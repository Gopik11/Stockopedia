"""set mini account_limit back to 1

Revision ID: 0029
Revises: 0028
Create Date: 2026-12-04

Product decision: Mini is one portfolio book per workspace. Multi-account
(household taxable + IRAs) confused individual users on India Mini. Existing
orgs that already created more than one account keep them, but cannot create
additional accounts while on Mini. Enterprise remains at 5 (overrideable).
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0029"
down_revision: Union[str, None] = "0028"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=1))


def downgrade() -> None:
    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=3))
