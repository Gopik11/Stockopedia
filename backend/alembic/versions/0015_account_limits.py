"""add account_limit to plans, account_limit_override to organizations

Revision ID: 0015
Revises: 0014
Create Date: 2026-09-27

Mirrors the existing seat_limit / seat_limit_override pattern (see 0010) for
how many portfolio Accounts an org may hold: Mini is capped at exactly 1
(auto-provisioned at registration, never user-created), Enterprise gets a
sane default of 5 that a platform admin can raise per-org via
account_limit_override, same lever as seat_limit_override today.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: Union[str, None] = "0014"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("plans", sa.Column("account_limit", sa.Integer(), nullable=True))
    op.add_column("organizations", sa.Column("account_limit_override", sa.Integer(), nullable=True))

    plans = sa.table("plans", sa.column("code", sa.String), sa.column("account_limit", sa.Integer))
    op.execute(plans.update().where(plans.c.code == "mini").values(account_limit=1))
    op.execute(plans.update().where(plans.c.code == "enterprise").values(account_limit=5))
    # "internal" keeps account_limit NULL (unlimited), matching its existing NULL seat_limit.


def downgrade() -> None:
    op.drop_column("organizations", "account_limit_override")
    op.drop_column("plans", "account_limit")
