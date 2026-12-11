"""Idempotent column ensures for production deploys without Alembic.

Adds columns that new code expects when the table already exists from an
earlier schema. Safe to run on every startup (IF NOT EXISTS).
"""

from sqlalchemy import text

from app.core.logging import get_logger
from app.db.session import engine

logger = get_logger(__name__)


def ensure_schema() -> None:
    statements = [
        "ALTER TABLE trades ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ",
        "CREATE INDEX IF NOT EXISTS ix_trades_deleted_at ON trades (deleted_at)",
    ]
    try:
        with engine.begin() as conn:
            for sql in statements:
                conn.execute(text(sql))
        logger.info("schema_ensure completed")
    except Exception:
        logger.exception("schema_ensure failed — soft-delete may be unavailable until DB is migrated")
