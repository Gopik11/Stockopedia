"""Append-only audit events for portfolio ledger mutations.

Writes into the existing platform `audit_log` table so superadmins can see
trade create/update/delete activity per org without a new table. Tenant users
do not read this store yet — that is a later product surface.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.db.models.audit_log import AuditLog


def log_trade_event(
    db: Session,
    *,
    org_id: uuid.UUID,
    action: str,
    trade_id: int | None,
    meta: dict[str, Any] | None = None,
    actor_user_id: uuid.UUID | None = None,
) -> None:
    """Record a trade ledger change. Never raises — audit must not block the trade."""
    try:
        db.add(
            AuditLog(
                actor_user_id=actor_user_id,
                org_id=org_id,
                action=action,
                target=f"trade:{trade_id}" if trade_id is not None else "trade",
                meta=meta or {},
            )
        )
        db.commit()
    except Exception:
        db.rollback()
