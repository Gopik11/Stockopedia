from __future__ import annotations

from typing import Any

from sqlalchemy import JSON, Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Plan(Base):
    """A billing plan — global reference data, not scoped to any organization.
    `code` (e.g. "mini", "enterprise", "internal") is the primary key, referenced
    by `Subscription.plan_code` rather than a surrogate id, since plan codes are
    the stable identifier everything else (seed data, Stripe price mapping,
    feature flags) is keyed on. `internal` is never returned by `GET
    /billing/plans` (see `is_public`) — it exists only for superadmin-provisioned
    complimentary/internal accounts."""

    __tablename__ = "plans"

    code: Mapped[str] = mapped_column(String(30), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    edition: Mapped[str] = mapped_column(String(20), nullable=False)  # "mini" | "enterprise"
    price_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    currency: Mapped[str] = mapped_column(String(10), nullable=False, default="usd")
    interval: Mapped[str] = mapped_column(String(20), nullable=False, default="month")
    trial_days: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    seat_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    account_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    features: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    is_public: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
