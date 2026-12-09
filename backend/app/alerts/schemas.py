from typing import Literal

from pydantic import BaseModel, Field


class Alert(BaseModel):
    type: str
    severity: Literal["info", "warning", "critical"]
    message: str


class HealthCheckRequest(BaseModel):
    weights: dict[str, float] = Field(default_factory=dict)
    prices: list[float] = Field(default_factory=list)
    correlation_symbols: list[str] = Field(default_factory=list)
    correlation_matrix: list[list[float]] = Field(default_factory=list)
    current_factor_exposures: dict[str, float] = Field(default_factory=dict)
    baseline_factor_exposures: dict[str, float] = Field(default_factory=dict)
    concentration_threshold: float = 0.25
    drawdown_threshold: float = -0.15
    correlation_threshold: float = 0.85
    factor_drift_threshold: float = 0.15


class HealthCheckResponse(BaseModel):
    # Null when there is nothing meaningful to score (empty book / no weights).
    # A round 100 on an empty portfolio is misleading.
    health_score: int | None
    alerts: list[Alert]


class RunNotificationsResponse(BaseModel):
    new_alerts: list[Alert]
