from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, Float, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.user import User


class Signal(Base):
    """One row = one asset's daily predictive-intelligence snapshot for one
    workspace's portfolio (`portfolio_id` maps onto `accounts.id` — "Account"
    is what plays the "portfolio" role in this schema). `org_id` (denormalized
    from `accounts.org_id`) is the tenant key; `user_id` is retained only as
    creator/audit metadata, matching `accounts.user_id`."""

    __tablename__ = "signals"
    __table_args__ = (UniqueConstraint("portfolio_id", "asset", "date", name="uq_signal_portfolio_asset_date"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    asset: Mapped[str] = mapped_column(String(20), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)

    volatility_forecast: Mapped[float | None] = mapped_column(Float, nullable=True)
    regime: Mapped[str | None] = mapped_column(String(50), nullable=True)
    trend_direction: Mapped[float | None] = mapped_column(Float, nullable=True)
    factor_drift: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    correlation_spike_prob: Mapped[float | None] = mapped_column(Float, nullable=True)
    stress_impact: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ml_prob_up: Mapped[float | None] = mapped_column(Float, nullable=True)
    ml_prob_down: Mapped[float | None] = mapped_column(Float, nullable=True)
    anomaly_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    forward_volatility: Mapped[float | None] = mapped_column(Float, nullable=True)
    expected_drawdown: Mapped[float | None] = mapped_column(Float, nullable=True)
    actionable_insights: Mapped[list[str] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    portfolio: Mapped["Account"] = relationship()
    user: Mapped["User"] = relationship()
