from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, column, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.organization import Organization

OPEN_STATUSES = ("incomplete", "trialing", "active", "past_due", "paused")
_OPEN_STATUS_FILTER = column("status").in_(OPEN_STATUSES)


class Subscription(Base):
    """An org's billing relationship with one `Plan`. At most one *open*
    (non-terminal) subscription per org is enforced by the partial unique index
    below — a canceled/unpaid row can coexist with a new one (e.g. after a
    resubscribe), but two simultaneously-open ones would make "the org's
    current plan" ambiguous."""

    __tablename__ = "subscriptions"
    __table_args__ = (
        Index(
            "uq_subscription_one_open_per_org",
            "org_id",
            unique=True,
            postgresql_where=_OPEN_STATUS_FILTER,
            sqlite_where=_OPEN_STATUS_FILTER,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    plan_code: Mapped[str] = mapped_column(String(30), ForeignKey("plans.code"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="trialing")
    source: Mapped[str] = mapped_column(String(20), nullable=False, default="manual")  # stripe | manual | internal
    stripe_subscription_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    current_period_start: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_period_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    trial_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    cancel_at_period_end: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    seats: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    organization: Mapped["Organization"] = relationship(back_populates="subscriptions")
