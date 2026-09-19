from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class PriceTick(BaseModel):
    symbol: str
    price: float
    timestamp: datetime


class RiskEvent(BaseModel):
    type: Literal["volatility", "beta_drift", "correlation_spike", "drawdown"]
    severity: Literal["info", "warning", "critical"]
    message: str
    symbol: str | None = None
    timestamp: datetime


class AIMonitorMessage(BaseModel):
    commentary: str
    key_insights: list[str]
    triggered_by: str | None = None
    timestamp: datetime


class LiveMonitorResponse(BaseModel):
    latest_commentary: AIMonitorMessage | None
    recent_events: list[RiskEvent]
