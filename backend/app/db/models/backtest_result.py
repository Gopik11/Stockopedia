from __future__ import annotations

import uuid
from datetime import date as date_type
from datetime import datetime

from sqlalchemy import Boolean, Date, DateTime, Float, Integer, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.types import GUID


class BacktestResult(Base):
    """One row = the most recent walk-forward ML-signal backtest
    (`app.backtesting.walk_forward.backtest_ml_direction_signal`) for one
    (symbol, model_type) pair. Global, shared reference data — like
    `PriceHistory`, not scoped to a user or account, since a symbol's real
    historical signal accuracy is the same fact for everyone. One row per
    (symbol, model_type); re-running updates it in place rather than
    accumulating a history, since only the latest, most-complete backtest
    against however much price history now exists is meaningful — unlike
    `SignalPerformance`, this isn't a day-by-day time series.
    """

    __tablename__ = "backtest_results"
    __table_args__ = (UniqueConstraint("symbol", "model_type", name="uq_backtest_result_symbol_model"),)

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    symbol: Mapped[str] = mapped_column(String(20), nullable=False)
    model_type: Mapped[str] = mapped_column(String(30), nullable=False)
    sample_size: Mapped[int] = mapped_column(Integer, nullable=False)
    date_range_start: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    date_range_end: Mapped[date_type | None] = mapped_column(Date, nullable=True)
    hit_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    precision: Mapped[float | None] = mapped_column(Float, nullable=True)
    recall: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_always_up_hit_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    baseline_random_hit_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    beats_always_up_baseline: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    beats_random_baseline: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    mean_daily_strategy_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_daily_buy_and_hold_return: Mapped[float | None] = mapped_column(Float, nullable=True)
    mean_daily_strategy_return_net_of_costs: Mapped[float | None] = mapped_column(Float, nullable=True)
    num_trades: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fee_bps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    slippage_bps: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    reason: Mapped[str | None] = mapped_column(String(500), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
