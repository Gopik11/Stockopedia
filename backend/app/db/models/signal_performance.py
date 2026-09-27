from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.signal import Signal
    from app.db.models.user import User


class SignalPerformance(Base):
    """One row = the realized outcome of exactly one previously-generated `Signal`,
    evaluated once real (calendar-dated) price history exists for the days that
    follow it. `portfolio_id` isn't in the Phase 5 spec's literal column list but is
    added for the same reason `BrokerCredential.account_id` was added in Phase 4:
    every other account-scoped resource in this codebase needs it for the
    404-not-403 ownership check in `portfolio.service.require_account`, and
    denormalizing `Signal.portfolio_id`/`Signal.user_id` onto this row lets it be
    queried directly without a join for the common case (today/history endpoints).

    One `Signal` is evaluated at most once (`uq_signal_performance_signal`) — a
    second evaluation run updates the existing row in place rather than duplicating
    it, matching `SignalRepository.upsert`'s pattern.
    """

    __tablename__ = "signal_performance"
    __table_args__ = (UniqueConstraint("signal_id", name="uq_signal_performance_signal"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    signal_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("signals.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    asset: Mapped[str] = mapped_column(String(20), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)

    horizon_return_1d: Mapped[float | None] = mapped_column(Float, nullable=True)
    horizon_return_3d: Mapped[float | None] = mapped_column(Float, nullable=True)
    horizon_return_7d: Mapped[float | None] = mapped_column(Float, nullable=True)
    realized_vol: Mapped[float | None] = mapped_column(Float, nullable=True)
    realized_regime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    hit_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    error: Mapped[float | None] = mapped_column(Float, nullable=True)
    alpha_contribution: Mapped[float | None] = mapped_column(Float, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    signal: Mapped["Signal"] = relationship()
    user: Mapped["User"] = relationship()
    portfolio: Mapped["Account"] = relationship()
