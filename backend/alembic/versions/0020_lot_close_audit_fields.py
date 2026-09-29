"""add engine_version/computed_at audit fields to lot_closes

Revision ID: 0020
Revises: 0019
Create Date: 2026-09-29

Additive-only: lets an export or the UI show which version of the wash-
matching rule (app.tax.wash_sale.ENGINE_VERSION) produced a given row, and
when. No default needed for existing rows — POST /tax/recompute (or the next
trade for that account+instrument) rebuilds every lot_close from scratch and
stamps both fields, same as every other lot_close field.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0020"
down_revision: Union[str, None] = "0019"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("lot_closes", sa.Column("engine_version", sa.String(length=40), nullable=True))
    op.add_column("lot_closes", sa.Column("computed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("lot_closes", "computed_at")
    op.drop_column("lot_closes", "engine_version")
