from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import GUID


class InvestorProfile(Base):
    """One saved Model Portfolio Builder intake per org (`org_id` is the
    primary key — a workspace has at most one profile, not a history of
    them). Saved automatically whenever `POST /model_portfolio/build`
    succeeds (see `app.model_portfolio.router`), so a user's stated
    investment amount/risk tolerance/preferences don't need re-entering on
    every visit — the builder page loads this to prefill the form."""

    __tablename__ = "investor_profiles"

    org_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True
    )
    investment_amount: Mapped[float] = mapped_column(Float, nullable=False)
    contribution_frequency: Mapped[str] = mapped_column(String(20), nullable=False, default="lump_sum")
    time_horizon: Mapped[str] = mapped_column(String(20), nullable=False)
    risk_tolerance: Mapped[str] = mapped_column(String(20), nullable=False)
    return_expectation: Mapped[str] = mapped_column(String(20), nullable=False)
    preferred_sectors: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    avoid_sectors: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    liquidity_tolerance: Mapped[str] = mapped_column(String(20), nullable=False, default="medium")
    cap_preference: Mapped[str] = mapped_column(String(20), nullable=False, default="any")
    dividend_preference: Mapped[str] = mapped_column(String(20), nullable=False, default="any")
    notes: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
