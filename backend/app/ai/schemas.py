from datetime import datetime

from pydantic import BaseModel, Field


class SummaryResponse(BaseModel):
    account_id: int
    summary: str
    generated_at: datetime


class DailyBriefingRequest(BaseModel):
    account_id: int
    factor_exposures: dict[str, float] = Field(default_factory=dict)
    previous_factor_exposures: dict[str, float] = Field(default_factory=dict)
    volatility: float | None = None
    previous_volatility: float | None = None
    max_drawdown: float | None = None
    attribution_return: float | None = None
    top_contributors: dict[str, float] = Field(default_factory=dict)
    optimization_suggestion: dict[str, float] = Field(default_factory=dict)
    alerts: list[str] = Field(default_factory=list)


class DailyBriefingResponse(BaseModel):
    account_id: int
    briefing: str
    key_insights: list[str]
    generated_at: datetime


class CompanySynopsisResponse(BaseModel):
    symbol: str
    name: str
    synopsis: str
    generated_at: datetime
