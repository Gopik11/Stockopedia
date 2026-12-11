import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class LotRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    account_id: int
    instrument_id: int
    symbol: str
    qty_open: float
    qty_original: float
    cost_per_share: float
    acquired_at: datetime
    status: str


class RealizedGainRead(BaseModel):
    """One closed lot, shaped for both the `/tax/realized` JSON response and
    the `/tax/realized.csv` export. Candidate figures for a CPA, not a
    determination under IRC Section 1091 and not a Form 1099-B — the
    broker's own tax documents always govern."""

    lot_close_id: int
    account_id: int
    account_name: str
    registration_type: str
    symbol: str
    qty: float
    date_acquired: date
    date_sold: date
    proceeds: float
    cost_basis: float
    gain_loss: float
    st_or_lt: str
    wash_candidate: bool
    wash_matched_qty: float | None
    wash_disallowed_estimate: float | None
    ira_trap: bool
    engine_version: str | None


class RealizedGainsResponse(BaseModel):
    org_id: uuid.UUID
    year: int | None
    realized: list[RealizedGainRead]


class WashCandidatesResponse(BaseModel):
    org_id: uuid.UUID
    year: int | None
    candidates: list[RealizedGainRead]


class RecomputeResponse(BaseModel):
    pairs_rebuilt: int


class TaxRegimeRead(BaseModel):
    """What GET /tax/regime returns: how this deployment's tax figures are
    computed, for the Tax page's labels and notes."""

    code: str  # "US" | "IN"
    lot_method: str
    has_wash_sales: bool
    short_term_label: str
    long_term_label: str
    disclaimer: str
    year: int
    year_label: str  # "2026" | "FY 2026-27"
    year_start: date
    year_end: date  # inclusive


class RealizedBySymbol(BaseModel):
    symbol: str
    realized: float
    short_term: float
    long_term: float
    quantity: float
    closes: int


class RealizedByAccount(BaseModel):
    account_id: int
    account_name: str
    realized: float
    short_term: float
    long_term: float


class IndicativeTax(BaseModel):
    """India only: headline-rate estimate on net positive STCG/LTCG. Not a filing."""

    short_term_rate: float
    long_term_rate: float
    long_term_exemption: float
    short_term_tax: float
    long_term_tax: float
    total_tax: float
    notes: list[str] = []


class RealizedSummary(BaseModel):
    """Realized gains/losses for one tax year (calendar year in the US, the
    April-March financial year in India), from closed FIFO lots."""

    year: int
    year_label: str
    short_term_label: str
    long_term_label: str
    total: float
    short_term: float
    long_term: float
    proceeds: float
    cost_basis: float
    by_symbol: list[RealizedBySymbol]
    by_account: list[RealizedByAccount]
    indicative_tax: IndicativeTax | None = None


class HarvestCandidate(BaseModel):
    account_id: int
    account_name: str
    symbol: str
    name: str
    quantity: float
    average_cost: float
    last_price: float
    price_as_of: date | None
    cost_basis: float
    market_value: float
    unrealized_loss: float
    unrealized_loss_pct: float
    short_term_part: float
    long_term_part: float
    days_held_min: int
    days_held_max: int
    avg_daily_volume: int | None
    liquidity: str  # ok | low | unknown


class HarvestCandidatesResponse(BaseModel):
    as_of: date
    min_loss_pct: float
    short_term_label: str
    long_term_label: str
    rule_notes: list[str]
    candidates: list[HarvestCandidate]
    skipped_no_price: list[str]
