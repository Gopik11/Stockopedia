from datetime import date, datetime

from pydantic import BaseModel


class SelectedStock(BaseModel):
    """Field names follow the requested output format exactly."""

    ticker: str
    company_name: str
    composite_score: float
    direction_next_day: str
    direction_next_week: str
    direction_next_month: str
    key_reasons: list[str]


class RankedStock(BaseModel):
    rank: int
    ticker: str
    company_name: str
    sector: str
    composite_day: float
    composite_week: float
    composite_month: float
    direction_next_day: str
    direction_next_week: str
    direction_next_month: str
    financial_score: float
    trend_score_week: float
    sector_score: float
    sentiment_score: float
    key_reasons: list[str]
    assumptions: list[str]


class StockSignalsResponse(BaseModel):
    analysis_timestamp: str | None
    subscription_tier: str
    selected_stocks: list[SelectedStock]
    run_date: date | None
    universe: str
    universe_as_of: str | None
    universe_size: int
    engine_version: str | None
    selection_rule: str
    sentiment_source: str
    disclaimer: str
    run_in_progress: bool
    ranked: list[RankedStock]


class RunStartedResponse(BaseModel):
    started: bool
    message: str


class RunStatusResponse(BaseModel):
    """Superadmin console view of the job, independent of any org's labs flag."""

    run_in_progress: bool
    last_run_date: date | None
    last_run_symbols: int
    last_computed_at: datetime | None
