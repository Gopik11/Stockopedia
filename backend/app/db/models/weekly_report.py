from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Date, DateTime, ForeignKey, LargeBinary, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID

if TYPE_CHECKING:
    from app.db.models.account import Account
    from app.db.models.organization import Organization
    from app.db.models.user import User


class WeeklyReport(Base):
    """One row = one user's one account's investor report for one calendar week
    (Monday `week_start` through Sunday `week_end`, inclusive). `portfolio_id` is an
    `Integer` FK onto `accounts.id`, not the `UUID` in the Phase 6 spec's literal
    column list — `Account.id` has always been a plain integer PK in this schema
    (see `Signal.portfolio_id`, `SignalPerformance.portfolio_id`), so this follows
    the existing type rather than introducing a UUID-vs-integer inconsistency onto
    the one table that would have it. `pdf_blob` holds the rendered PDF (Part 4),
    generated once at build time alongside `report_json` rather than on every GET.
    One workspace's account gets at most one report per week
    (`uq_weekly_report_org_portfolio_week`) — re-running for the same week
    updates the existing row rather than duplicating it, matching
    `Signal`/`SignalPerformance`. `user_id` is creator/audit metadata only.
    """

    __tablename__ = "weekly_reports"
    __table_args__ = (
        UniqueConstraint("org_id", "portfolio_id", "week_end", name="uq_weekly_report_org_portfolio_week"),
    )

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    org_id: Mapped[uuid.UUID] = mapped_column(GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    week_start: Mapped[date_type] = mapped_column(Date, nullable=False)
    week_end: Mapped[date_type] = mapped_column(Date, nullable=False)
    report_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    pdf_blob: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped["User"] = relationship()
    portfolio: Mapped["Account"] = relationship()
