from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.user import User


class SignalMetrics(Base):
    """One row = the full set of rolling accuracy/alpha metrics for one (user,
    portfolio, asset) as of one date — computed by `app.performance.metrics` and
    stored as a single JSON blob (`metrics_json`) rather than one column per metric.
    The metric set here is expected to keep growing (this phase alone adds a dozen),
    and a JSON document avoids a migration every time it does — the same tradeoff
    `Signal.factor_drift`/`Signal.stress_impact` already make in this codebase."""

    __tablename__ = "signal_metrics"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "portfolio_id", "asset", "date", name="uq_signal_metrics_user_portfolio_asset_date"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    asset: Mapped[str] = mapped_column(String(20), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()
    portfolio: Mapped["Account"] = relationship()
