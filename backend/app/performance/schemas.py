import uuid
from datetime import date as date_type
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SignalPerformanceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    signal_id: uuid.UUID
    user_id: uuid.UUID
    portfolio_id: int
    asset: str
    date: date_type
    horizon_return_1d: float | None
    horizon_return_3d: float | None
    horizon_return_7d: float | None
    realized_vol: float | None
    realized_regime: str | None
    hit_rate: float | None
    error: float | None
    alpha_contribution: float | None
    created_at: datetime


class TodayPerformanceResponse(BaseModel):
    date: date_type | None
    performance: list[SignalPerformanceRead]


class HistoryPerformanceResponse(BaseModel):
    performance: list[SignalPerformanceRead]


class RunEvaluationResponse(BaseModel):
    date: date_type
    evaluated_count: int
    performance: list[SignalPerformanceRead]


class SignalMetricsEntry(BaseModel):
    asset: str
    date: date_type
    metrics: dict[str, Any]


class MetricsHistoryResponse(BaseModel):
    metrics: list[SignalMetricsEntry]


class AlphaScoreEntry(BaseModel):
    asset: str
    alpha_1d: float | None
    alpha_3d: float | None
    alpha_7d: float | None
    alpha_trend: float | None
    tier: str
    sample_size: int


class AlphaScoresResponse(BaseModel):
    portfolio_id: int
    rankings: list[AlphaScoreEntry]


class BenchmarkComparisonResponse(BaseModel):
    account_id: int
    benchmark_symbol: str
    dates: list[str]
    portfolio_cumulative_returns: list[float]
    benchmark_cumulative_returns: list[float]
    total_portfolio_return: float
    total_benchmark_return: float
    excess_return: float
    beta: float | None
    correlation: float | None


class AlphaAnalystResponse(BaseModel):
    date: date_type | None
    strongest_signals: list[str]
    weakest_signals: list[str]
    regime_performance: dict[str, float]
    volatility_forecast_bias: str
    factor_drift_summary: str
    ml_signal_summary: str
    top_alpha_contributors: list[str]
    narrative: str
