from datetime import date, datetime

from pydantic import BaseModel


class SubScores(BaseModel):
    F: float
    G: float
    V: float
    M: float
    S: float
    N: float
    I: float
    R: float


class HiddenGemRecord(BaseModel):
    """Field names up to `risk_notes` follow the requested output format exactly."""

    ticker: str
    company_name: str
    exchange: str
    sector: str
    industry: str
    market_cap_category: str
    hidden_gem_score: float
    scores: SubScores
    key_drivers: list[str]
    risk_notes: list[str]
    # Additions for display and filtering.
    rank: int
    label: str
    market_cap: float | None
    company_sentiment: float | None
    sentiment_delta: float | None
    assumptions: list[str]


class HiddenGemsResponse(BaseModel):
    scan_timestamp: datetime | None
    scan_frequency: str | None
    universe: str
    hidden_gems: list[HiddenGemRecord]
    scan_date: date | None
    engine_version: str | None
    universe_size: int
    finalists: int
    matched: int
    methodology: str
    sentiment_source: str
    disclaimer: str
    run_in_progress: bool


class FacetCount(BaseModel):
    name: str
    count: int


class HiddenGemsFacets(BaseModel):
    scan_date: date | None
    sectors: list[FacetCount]
    industries: list[FacetCount]
    market_cap_categories: list[FacetCount]


class ScanStatusResponse(BaseModel):
    run_in_progress: bool
    stock_signals_running: bool
    last_scan_date: date | None
    last_scan_status: str | None
    universe_size: int
    finalists: int
    started_at: datetime | None
    finished_at: datetime | None
