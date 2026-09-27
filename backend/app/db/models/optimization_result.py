from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.user import User


class OptimizationResult(Base):
    """One row = one portfolio optimization run for one (user, portfolio) on one
    date. `portfolio_id` is an `Integer` FK onto `accounts.id`, not the `UUID` in
    the Phase 7 spec's literal column list — same documented deviation as
    `WeeklyReport`/`SignalPerformance`, since `Account.id` has always been a plain
    integer PK in this schema. `rationale` is a flexible JSON container (not just
    free text): alongside the human-readable adjustment notes it also holds the
    request's resolved constraints, the current-weights snapshot, factor exposures,
    alpha scores, regime context, and the full rebalance plan — everything needed
    to reconstruct a historical result later without re-querying live portfolio
    state (which changes) — see the backend README's "optimization result JSON
    shape" section. One workspace's account gets at most one stored result per
    date; re-running the same day updates it in place, matching every other
    daily upsert table in this codebase (`Signal`, `SignalPerformance`).
    `user_id` is creator/audit metadata only.
    """

    __tablename__ = "optimization_results"
    __table_args__ = (
        UniqueConstraint("org_id", "portfolio_id", "date", name="uq_optimization_result_org_portfolio_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    date: Mapped[date_type] = mapped_column(Date, nullable=False)
    optimal_weights: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    rationale: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    risk_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()
    portfolio: Mapped["Account"] = relationship()
