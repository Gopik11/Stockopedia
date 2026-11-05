"""add instruments.isin

Revision ID: 0024
Revises: 0023
Create Date: 2026-11-05

ISIN (ISO 6166) on instruments: the matching key for Indian statements (CAS,
contract notes), where the same security has different NSE and BSE symbols.
Nullable and additive only — every existing US instrument keeps a NULL ISIN
and behaves exactly as before.
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: Union[str, None] = "0023"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("instruments", sa.Column("isin", sa.String(length=12), nullable=True))
    op.create_index("ix_instruments_isin", "instruments", ["isin"])


def downgrade() -> None:
    op.drop_index("ix_instruments_isin", table_name="instruments")
    op.drop_column("instruments", "isin")
