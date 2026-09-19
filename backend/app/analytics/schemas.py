from typing import Literal

from pydantic import BaseModel, Field


class VolatilityRequest(BaseModel):
    prices: list[float] = Field(min_length=2)
    annualize: bool = True
    periods_per_year: int = 252


class VolatilityResponse(BaseModel):
    volatility: float
    annualized: bool


class DrawdownRequest(BaseModel):
    prices: list[float] = Field(min_length=2)


class DrawdownResponse(BaseModel):
    max_drawdown: float
    drawdown_series: list[float]
    peak_index: int
    trough_index: int


class CorrelationRequest(BaseModel):
    returns: dict[str, list[float]] = Field(min_length=2)


class CorrelationResponse(BaseModel):
    symbols: list[str]
    matrix: list[list[float]]


class FactorExposureRequest(BaseModel):
    instrument_returns: dict[str, list[float]] = Field(min_length=1)
    weights: dict[str, float] = Field(min_length=1)
    factor_names: list[str] | None = None
    method: Literal["ols", "ridge"] = "ols"
    ridge_alpha: float = 1.0
    seed: int = 42


class InstrumentFactorBetas(BaseModel):
    symbol: str
    betas: dict[str, float]


class FactorExposureResponse(BaseModel):
    instrument_betas: list[InstrumentFactorBetas]
    portfolio_exposures: dict[str, float]
    factor_correlation: CorrelationResponse


class AttributionRequest(BaseModel):
    start_prices: dict[str, float] = Field(min_length=1)
    end_prices: dict[str, float] = Field(min_length=1)
    start_weights: dict[str, float] = Field(min_length=1)
    sectors: dict[str, str] | None = None
    instrument_betas: dict[str, dict[str, float]] | None = None
    factor_period_returns: dict[str, float] | None = None
    benchmark_return: float = 0.0


class AttributionResponse(BaseModel):
    portfolio_return: float
    relative_return: float
    position_contributions: dict[str, float]
    sector_attribution: dict[str, float]
    factor_attribution: dict[str, float] | None = None


class OptimizationConstraints(BaseModel):
    max_weight: float | None = Field(default=None, gt=0, le=1)
    sector_caps: dict[str, float] | None = None
    region_caps: dict[str, float] | None = None


class OptimizationRequest(BaseModel):
    returns: dict[str, list[float]] = Field(min_length=2)
    objective: Literal["min_variance", "max_sharpe", "risk_parity"]
    risk_free_rate: float = 0.0
    sectors: dict[str, str] | None = None
    regions: dict[str, str] | None = None
    constraints: OptimizationConstraints = Field(default_factory=OptimizationConstraints)


class OptimizationResponse(BaseModel):
    objective: str
    weights: dict[str, float]
    expected_return: float
    expected_volatility: float
    sharpe_ratio: float
