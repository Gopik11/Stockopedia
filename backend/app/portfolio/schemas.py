import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.db.models.trade import TradeType


class InstrumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    name: str
    asset_class: str | None
    sector: str | None
    currency: str
    exchange: str | None
    isin: str | None = None


# US: taxable, IRA/401(k) (drive wash-sale IRA-trap detection). India: an
# individual demat is "taxable"; joint, HUF and NRI (NRE/NRO) holdings are
# recorded for the tax work in Phase 1 and treated like taxable until then.
RegistrationType = Literal["taxable", "ira_traditional", "ira_roth", "401k", "other", "joint", "huf", "nri_nre", "nri_nro"]
LotMethod = Literal["fifo", "spec_id"]


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    broker: str | None = None
    # None = the deployment market's currency (USD on US, INR on India).
    base_currency: str | None = Field(default=None, min_length=3, max_length=10)
    registration_type: RegistrationType = "taxable"
    lot_method: LotMethod = "fifo"


class AccountUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    broker: str | None = None
    base_currency: str | None = Field(default=None, min_length=3, max_length=10)
    registration_type: RegistrationType | None = None
    lot_method: LotMethod | None = None


class AccountRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    org_id: uuid.UUID
    name: str
    broker: str | None
    base_currency: str
    registration_type: str
    lot_method: str
    created_at: datetime


class PositionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    instrument: InstrumentRead
    quantity: float
    avg_cost: float
    opened_at: datetime
    updated_at: datetime


class TradeCreate(BaseModel):
    account_id: int
    symbol: str = Field(min_length=1, max_length=20)
    trade_type: TradeType
    quantity: float = Field(gt=0)
    price: float = Field(gt=0)
    fee: float = Field(default=0.0, ge=0)
    trade_date: datetime
    # Optional details (e.g. from a broker's transactions export). Company
    # name, sector and exchange fill in the instrument where it doesn't have
    # them yet; on India the exchange picks the listing (NSE:/BSE:).
    company_name: str | None = Field(default=None, max_length=255)
    sector: str | None = Field(default=None, max_length=100)
    exchange: str | None = Field(default=None, max_length=50)
    broker: str | None = Field(default=None, max_length=100)
    # ISO 6166 — primary matching key for Indian CAS / contract notes.
    isin: str | None = Field(default=None, min_length=12, max_length=12)


class TradeUpdate(BaseModel):
    """Partial update for a recorded trade. Quantity, price, fee, date and
    type can be corrected; the position is recomputed from the full ledger
    after every change so the book stays consistent."""
    trade_type: TradeType | None = None
    quantity: float | None = Field(default=None, gt=0)
    price: float | None = Field(default=None, gt=0)
    fee: float | None = Field(default=None, ge=0)
    trade_date: datetime | None = None
    broker: str | None = Field(default=None, max_length=100)


class TradeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    instrument: InstrumentRead
    trade_type: TradeType
    quantity: float
    price: float
    fee: float
    trade_date: datetime
    broker: str | None = None
    created_at: datetime


class CSVIngestRowError(BaseModel):
    row_number: int
    error: str


class PositionMarketData(BaseModel):
    """One position enriched with real market data — `last_price`/`previous_close`
    come from the most recently ingested two `PriceHistory` rows for the
    symbol, not a live intraday tick (this app has no real-time market data
    subscription tied to arbitrary held symbols — see the holdings design
    notes in the backend README). `has_price_data` is `False` when the symbol
    has no ingested history yet; every price/value/pnl field is then `None`
    except `current_value`, which falls back to `invested_value` so portfolio
    totals aren't silently understated by an untracked symbol."""

    id: int
    symbol: str
    name: str
    sector: str | None = None
    exchange: str | None = None
    isin: str | None = None
    quantity: float
    avg_cost: float
    invested_value: float
    has_price_data: bool
    last_price: float | None
    previous_close: float | None
    price_as_of: date | None
    current_value: float
    unrealized_pnl: float | None
    unrealized_pnl_pct: float | None
    day_change_pct: float | None
    day_pnl: float | None


class PortfolioMarketSummary(BaseModel):
    invested_value: float
    current_value: float
    unrealized_pnl: float
    unrealized_pnl_pct: float
    day_pnl: float
    day_pnl_pct: float
    positions: list[PositionMarketData]
    # The most recent ingested EOD date backing any position below — None
    # when no position has price data yet. Every "official" figure here is
    # already as-of this date; the field just surfaces it in the UI (the
    # "Official EOD as-of ..." banner).
    as_of: date | None = None


class CSVIngestResult(BaseModel):
    total_rows: int
    successful: int
    failed: int
    errors: list[CSVIngestRowError]
    # Accounts the import created because an `Account` name didn't exist yet.
    accounts_created: list[str] = []


# --- Holdings signals (app.portfolio.signals) ---


class MomentumSignal(BaseModel):
    state: str  # Strengthening | Positive, slowing | Mixed | Negative, easing | Weakening
    detail: str


class VolatilitySignal(BaseModel):
    band: str  # Calm | Moderate | Elevated | Turbulent
    annualized_pct: float
    detail: str


class TrendSignal(BaseModel):
    state: str
    above: bool
    detail: str


class ValuationSignal(BaseModel):
    state: str
    pe: float
    relative_pct: float | None = None
    detail: str


class PriceRange(BaseModel):
    atr: float
    atr_pct: float | None
    low_1d: float
    high_1d: float
    low_5d: float
    high_5d: float
    support_20d: float
    resistance_20d: float
    estimated: bool  # ATR from closes only (no high/low stored yet)
    detail: str


class Recommendation(BaseModel):
    label: str  # Buy | Hold | Sell | Insufficient data
    score: float | None
    confidence: str
    reasons: list[str]
    disclaimer: str


class PositionSignals(BaseModel):
    symbol: str
    name: str
    weight_pct: float
    drawdown_pct: float | None
    sessions: int
    momentum: MomentumSignal | None
    volatility: VolatilitySignal | None
    trend: TrendSignal | None
    range: PriceRange | None
    valuation: ValuationSignal | None
    recommendation: Recommendation | None = None


class MarketRegime(BaseModel):
    benchmark: str
    state: str  # Risk-on | Risk-off
    risk_on: bool
    detail: str


class AttentionItem(BaseModel):
    severity: str  # high | warn | info
    symbol: str
    title: str
    detail: str


class PortfolioSignalsResponse(BaseModel):
    as_of: date
    market_regime: MarketRegime | None
    recommendations_enabled: bool
    disclaimer: str
    positions: list[PositionSignals]
    attention: list[AttentionItem]
