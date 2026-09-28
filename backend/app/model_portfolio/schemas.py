from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

RiskTolerance = Literal["low", "moderate", "high"]
TimeHorizon = Literal["short", "medium", "long"]
ReturnExpectation = Literal["conservative", "balanced", "aggressive"]
ContributionFrequency = Literal["lump_sum", "monthly"]
LiquidityTolerance = Literal["low", "medium", "high"]
CapPreference = Literal["blue_chip", "mid_cap", "small_cap", "any"]
DividendPreference = Literal["dividend", "growth", "any"]


class ModelPortfolioRequest(BaseModel):
    investment_amount: float = Field(gt=0)
    contribution_frequency: ContributionFrequency = "lump_sum"
    time_horizon: TimeHorizon
    risk_tolerance: RiskTolerance
    return_expectation: ReturnExpectation
    preferred_sectors: list[str] = Field(default_factory=list)
    avoid_sectors: list[str] = Field(default_factory=list)
    liquidity_tolerance: LiquidityTolerance = "medium"
    cap_preference: CapPreference = "any"
    dividend_preference: DividendPreference = "any"
    notes: str | None = None


class InvestorProfileRead(ModelPortfolioRequest):
    """The org's saved intake — same shape as what you POST to /build, plus
    when it was last saved. Auto-saved on every successful /build call, not a
    separate save step; see app.model_portfolio.profile_crud."""

    model_config = ConfigDict(from_attributes=True)

    updated_at: datetime


class ModelPortfolioHolding(BaseModel):
    symbol: str
    name: str
    sector: str | None
    weight: float
    allocated_amount: float
    momentum_label: str
    momentum_probability_up: float | None
    volatility_label: str
    volatility_annualized: float | None
    regime_label: str | None
    market_cap: float | None
    cap_bucket: str | None
    trailing_pe: float | None
    dividend_yield_pct: float | None
    dividend_label: str | None
    valuation_label: str
    why_it_fits: str
    trend_volatility_summary: str
    allocation_rationale: str


class ModelPortfolioResponse(BaseModel):
    holdings: list[ModelPortfolioHolding]
    expected_return: float | None
    expected_volatility: float | None
    universe_notes: list[str]
    unsupported_preferences: list[str]
    disclaimer: str
    generated_at: datetime


class SectorListResponse(BaseModel):
    sectors: list[str]
