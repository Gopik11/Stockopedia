from __future__ import annotations

from datetime import date as date_type
from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Date, DateTime, Float, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class StockSignal(Base):
    """One S&P 500 symbol's Stock Signals score for one run date. Global market
    data like PriceHistory, not scoped to any org — every Enterprise workspace
    sees the same ranking. Stored per day (never overwritten across days) so a
    realized hit-rate can be measured against these labels later. See
    app.stock_signals for the scoring rules and what `assumptions` means."""

    __tablename__ = "stock_signals"
    __table_args__ = (UniqueConstraint("run_date", "symbol", name="uq_stock_signal_run_date_symbol"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_date: Mapped[date_type] = mapped_column(Date, nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    sector: Mapped[str] = mapped_column(String(100), nullable=False)
    rank: Mapped[int] = mapped_column(Integer, nullable=False)
    financial_score: Mapped[float] = mapped_column(Float, nullable=False)
    trend_score_day: Mapped[float] = mapped_column(Float, nullable=False)
    trend_score_week: Mapped[float] = mapped_column(Float, nullable=False)
    trend_score_month: Mapped[float] = mapped_column(Float, nullable=False)
    sector_score: Mapped[float] = mapped_column(Float, nullable=False)
    sentiment_score: Mapped[float] = mapped_column(Float, nullable=False)
    composite_day: Mapped[float] = mapped_column(Float, nullable=False)
    composite_week: Mapped[float] = mapped_column(Float, nullable=False)
    composite_month: Mapped[float] = mapped_column(Float, nullable=False)
    direction_day: Mapped[str] = mapped_column(String(30), nullable=False)
    direction_week: Mapped[str] = mapped_column(String(30), nullable=False)
    direction_month: Mapped[str] = mapped_column(String(30), nullable=False)
    key_reasons: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    assumptions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    inputs: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    universe_as_of: Mapped[str | None] = mapped_column(String(20), nullable=True)
    engine_version: Mapped[str] = mapped_column(String(40), nullable=False)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
