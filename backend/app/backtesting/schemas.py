from datetime import date as date_type
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BacktestResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    symbol: str
    model_type: str
    sample_size: int
    date_range_start: date_type | None
    date_range_end: date_type | None
    hit_rate: float | None
    precision: float | None
    recall: float | None
    baseline_always_up_hit_rate: float | None
    baseline_random_hit_rate: float
    beats_always_up_baseline: bool | None
    beats_random_baseline: bool | None
    mean_daily_strategy_return: float | None
    mean_daily_buy_and_hold_return: float | None
    mean_daily_strategy_return_net_of_costs: float | None
    num_trades: int | None
    fee_bps: float
    slippage_bps: float
    reason: str | None
    created_at: datetime


class BacktestResultsResponse(BaseModel):
    results: list[BacktestResultRead]


class RunBacktestRequest(BaseModel):
    # Bounded to keep this synchronous endpoint from hanging too long — a
    # walk-forward backtest retrains once per day tested, so 5 symbols against
    # a couple of years of history can still take a minute or two. Use
    # `python -m app.backtesting.cli run` for the full ticker universe instead.
    symbols: list[str] = Field(min_length=1, max_length=5)
    model_type: Literal["gradient_boosting", "random_forest"] = "gradient_boosting"
    # Basis points (5.0 = 0.05%) — a real, honest cost only applied on days the
    # strategy actually changes position (see walk_forward._summarize).
    fee_bps: float = Field(default=0.0, ge=0)
    slippage_bps: float = Field(default=0.0, ge=0)
