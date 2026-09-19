import uuid
from datetime import date as date_type
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

OptimizationMethod = Literal["mean_variance", "risk_parity", "factor_aware", "regime_aware", "ml_enhanced"]


class OptimizationConstraintsInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_weight: float | None = Field(default=None, gt=0, le=1)
    sector_caps: dict[str, float] | None = None
    turnover_limit: float | None = Field(default=None, ge=0, le=2)
    risk_target: float | None = Field(default=None, gt=0)
    cash_buffer: float = Field(default=0.0, ge=0, le=0.5)
    target_market_beta: float | None = None  # only used by the factor_aware method


class OptimizationRunRequest(BaseModel):
    portfolio_id: int
    method: OptimizationMethod = "mean_variance"
    constraints: OptimizationConstraintsInput = Field(default_factory=OptimizationConstraintsInput)


class RebalanceTrade(BaseModel):
    asset: str
    current_weight: float
    target_weight: float
    delta_weight: float
    action: Literal["BUY", "SELL"]
    trade_value: float


class RebalancePlan(BaseModel):
    trades: list[RebalanceTrade]
    turnover: float
    estimated_cost: float
    cost_bps_assumption: float
    portfolio_value: float


class OptimizationRiskMetrics(BaseModel):
    expected_return: float | None
    expected_volatility: float | None
    sharpe_ratio: float | None
    expected_drawdown: float | None
    worst_case_drawdown_95pct: float | None
    risk_target: float | None
    risk_target_met: bool | None


class OptimizationResultRead(BaseModel):
    id: uuid.UUID
    portfolio_id: int
    date: date_type
    method: str
    optimal_weights: dict[str, float]
    current_weights: dict[str, float]
    factor_exposures: dict[str, float]
    alpha_scores: dict[str, float | None]
    regime_context: str | None
    regime_adjustment: str | None
    factor_adjustment: str | None
    constraints_applied: dict[str, Any]
    notes: list[str]
    symbols_used: list[str]
    symbols_excluded: list[str]
    risk_metrics: OptimizationRiskMetrics
    rebalance: RebalancePlan
    created_at: datetime


class LatestOptimizationResponse(BaseModel):
    result: OptimizationResultRead | None


class HistoryOptimizationResponse(BaseModel):
    results: list[OptimizationResultRead]


class AllocationAnalystResponse(BaseModel):
    date: date_type | None
    allocation_rationale: str
    risk_commentary: str
    factor_commentary: str
    regime_alignment: str
    top_recommended_adjustments: list[str]
