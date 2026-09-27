from __future__ import annotations

import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, DateTime, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.membership import Membership
    from app.db.models.subscription import Subscription


class Organization(Base):
    """The billing unit — plans are purchased by an org, not a user (see the
    entitlements module's design note). `edition_override`/`feature_overrides`
    are superadmin-only levers that win over whatever the org's actual plan
    says, for comping/pinning an account without needing a fake plan row.
    `entitlements_ver` is bumped by `app.platform.service` on every plan/status
    change; a client whose cached token carries a stale version gets a 409 from
    `/auth/me` so it knows to refresh rather than silently acting on outdated
    access."""

    __tablename__ = "organizations"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)
    # "personal" (an individual's own book — the default on public register, never
    # shown an "Organization name" field) vs "firm" (a team/family-office workspace
    # with members and seats). Purely a display/UX distinction — the tenant model,
    # billing, and every ownership check are identical for both; see app.entitlements.
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="personal")
    display_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    billing_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    stripe_customer_id: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    edition_override: Mapped[str | None] = mapped_column(String(20), nullable=True)
    feature_overrides: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    seat_limit_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    account_limit_override: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="active")  # active | suspended
    entitlements_ver: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    memberships: Mapped[list["Membership"]] = relationship(back_populates="organization", cascade="all, delete-orphan")
    subscriptions: Mapped[list["Subscription"]] = relationship(
        back_populates="organization", cascade="all, delete-orphan"
    )
