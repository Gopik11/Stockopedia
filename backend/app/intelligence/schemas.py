import uuid
from datetime import date as date_type
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict


class SignalRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    user_id: uuid.UUID | None
    portfolio_id: int
    asset: str
    date: date_type
    volatility_forecast: float | None
    regime: str | None
    trend_direction: float | None
    factor_drift: dict[str, Any] | None
    correlation_spike_prob: float | None
    stress_impact: dict[str, Any] | None
    ml_prob_up: float | None
    ml_prob_down: float | None
    anomaly_score: float | None
    forward_volatility: float | None
    expected_drawdown: float | None
    actionable_insights: list[str] | None
    created_at: datetime


class TodaySignalsResponse(BaseModel):
    date: date_type | None
    signals: list[SignalRead]


class HistorySignalsResponse(BaseModel):
    signals: list[SignalRead]


class RunNowResponse(BaseModel):
    date: date_type
    signals_generated: int
    signals: list[SignalRead]


class DailyIntelligenceSummaryResponse(BaseModel):
    date: date_type | None
    regime_summary: str
    volatility_outlook: str
    factor_drift_summary: str
    ml_signal_summary: str
    forward_risk_summary: str
    top_recommendations: list[str]
