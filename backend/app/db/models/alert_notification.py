from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import GUID


class AlertNotification(Base):
    """Tracks which real alert conditions (`app.alerts.service`'s check_*
    functions) have already been emailed for an account, so
    `app.alerts.notifier` only sends a new email when a condition newly
    appears — rather than repeating the same still-open alert on every
    scheduled run. `alert_key` disambiguates multiple alerts of the same
    type on one account (e.g. a separate concentration alert per over-weight
    symbol); it's derived from the alert's own message since the underlying
    check_* functions don't return a separate machine-readable key.

    A row is deleted once its condition is no longer present (see
    `notifier.evaluate_and_notify_account`), so a resolved-then-recurring
    condition correctly counts as new again rather than staying silently
    suppressed forever.
    """

    __tablename__ = "alert_notifications"
    __table_args__ = (
        UniqueConstraint("account_id", "alert_type", "alert_key", name="uq_alert_notification_account_type_key"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    account_id: Mapped[int] = mapped_column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    alert_type: Mapped[str] = mapped_column(String(50), nullable=False)
    alert_key: Mapped[str] = mapped_column(String(300), nullable=False)
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    severity: Mapped[str] = mapped_column(String(20), nullable=False)
    first_triggered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_notified_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
