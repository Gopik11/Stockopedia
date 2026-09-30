from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import GUID


class HiddenGemScan(Base):
    """One Hidden Gems discovery scan. Global market data (like PriceHistory),
    not scoped to any org. One scan per scan_date: re-running the same day
    replaces that scan's rows, while earlier scans are kept so sentiment
    change and a later hit-rate can be measured against them."""

    __tablename__ = "hidden_gem_scans"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    scan_date: Mapped[date_type] = mapped_column(Date, nullable=False, unique=True)
    frequency: Mapped[str] = mapped_column(String(20), nullable=False)
    universe_size: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    finalists: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    engine_version: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)  # running | complete | failed


class HiddenGem(Base):
    """One scanned symbol's Hidden Gem score within a scan. Every scored
    symbol is stored, not only the top N shown to users. See app.hidden_gems
    for the scoring rules; `assumptions` lists every neutral fallback and
    `inputs` the raw metrics each score was computed from."""

    __tablename__ = "hidden_gems"
    __table_args__ = (
        UniqueConstraint("scan_id", "ticker", name="uq_hidden_gem_scan_ticker"),
        Index("ix_hidden_gems_scan_rank", "scan_id", "rank"),
        Index("ix_hidden_gems_scan_sector", "scan_id", "sector"),
        Index("ix_hidden_gems_scan_cap", "scan_id", "market_cap_category"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scan_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("hidden_gem_scans.id", ondelete="CASCADE"), nullable=False
    )
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    ticker: Mapped[str] = mapped_column(String(20), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    exchange: Mapped[str] = mapped_column(String(40), nullable=False)
    sector: Mapped[str] = mapped_column(String(100), nullable=False)
    industry: Mapped[str] = mapped_column(String(150), nullable=False)
    market_cap: Mapped[float | None] = mapped_column(Float, nullable=True)
    market_cap_category: Mapped[str] = mapped_column(String(10), nullable=False)
    hidden_gem_score: Mapped[float] = mapped_column(Float, nullable=False)
    label: Mapped[str] = mapped_column(String(40), nullable=False)
    score_f: Mapped[float] = mapped_column(Float, nullable=False)
    score_g: Mapped[float] = mapped_column(Float, nullable=False)
    score_v: Mapped[float] = mapped_column(Float, nullable=False)
    score_m: Mapped[float] = mapped_column(Float, nullable=False)
    score_s: Mapped[float] = mapped_column(Float, nullable=False)
    score_n: Mapped[float] = mapped_column(Float, nullable=False)
    score_i: Mapped[float] = mapped_column(Float, nullable=False)
    score_r: Mapped[float] = mapped_column(Float, nullable=False)
    company_sentiment: Mapped[float | None] = mapped_column(Float, nullable=True)
    sentiment_delta: Mapped[float | None] = mapped_column(Float, nullable=True)
    is_finalist: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    key_drivers: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    risk_notes: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
