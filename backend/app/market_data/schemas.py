from datetime import datetime

from pydantic import BaseModel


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


class FundamentalsResponse(BaseModel):
    """Real fundamentals from yfinance (see app.live_data.fetch_fundamentals) —
    any field is None, not fabricated, when Yahoo doesn't report it for a
    symbol. dividend_yield_pct is already a percentage (0.32 means 0.32%)."""

    symbol: str
    market_cap: float | None
    trailing_pe: float | None
    price_to_book: float | None
    trailing_eps: float | None
    dividend_yield_pct: float | None
    source: str = "yfinance"
