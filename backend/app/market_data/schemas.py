from datetime import datetime

from pydantic import BaseModel, Field


class PriceResponse(BaseModel):
    symbol: str
    price: float
    currency: str
    as_of: datetime
    source: str


class FXRateResponse(BaseModel):
    base: str
    quote: str
    rate: float
    as_of: datetime
    source: str


class SectorResponse(BaseModel):
    symbol: str
    sector: str | None
    asset_class: str | None
    source: str


class NewsItem(BaseModel):
    """A real headline from Yahoo Finance (see app.live_data.fetch_news) — no
    sentiment score or summarization beyond what Yahoo itself provides."""

    id: str
    title: str
    summary: str | None
    publisher: str | None
    url: str
    published_at: datetime | None


class NewsResponse(BaseModel):
    symbol: str
    items: list[NewsItem]
    source: str = "yfinance"


class DividendPayment(BaseModel):
    date: str
    amount: float


class SplitEvent(BaseModel):
    date: str
    ratio: float = Field(description="Shares after / shares before (e.g. 4.0 for a 4-for-1 split)")


class FundamentalsResponse(BaseModel):
    """Real fundamentals from yfinance (see app.live_data.fetch_fundamentals).
    Any field is None when Yahoo doesn't report it. dividend_yield_pct is already
    a percentage (0.32 means 0.32%). Ownership fields are fractions (0.55 = 55%).
    debt_to_equity is Yahoo's percentage-style figure (150.0 = 1.5x)."""

    symbol: str
    market_cap: float | None = None
    enterprise_value: float | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    peg_ratio: float | None = None
    price_to_book: float | None = None
    price_to_sales: float | None = None
    ev_to_ebitda: float | None = None
    trailing_eps: float | None = None
    book_value: float | None = None
    roe: float | None = None
    roa: float | None = None
    profit_margin: float | None = None
    operating_margin: float | None = None
    gross_margin: float | None = None
    revenue_growth: float | None = None
    earnings_growth: float | None = None
    free_cash_flow: float | None = None
    debt_to_equity: float | None = None
    current_ratio: float | None = None
    quick_ratio: float | None = None
    total_cash: float | None = None
    total_debt: float | None = None
    beta: float | None = None
    shares_outstanding: float | None = None
    float_shares: float | None = None
    institutional_pct: float | None = None
    insider_pct: float | None = None
    dividend_yield_pct: float | None = None
    dividend_rate: float | None = None
    payout_ratio: float | None = None
    five_year_avg_dividend_yield: float | None = None
    ex_dividend_date: str | None = None
    last_split_factor: str | None = None
    last_split_date: str | None = None
    recent_dividends: list[DividendPayment] = Field(default_factory=list)
    recent_splits: list[SplitEvent] = Field(default_factory=list)
    source: str = "yfinance"
