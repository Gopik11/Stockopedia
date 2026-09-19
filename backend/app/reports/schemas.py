import uuid
from datetime import date as date_type
from datetime import datetime
from typing import Any

from pydantic import BaseModel


class WeeklyReportRead(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    portfolio_id: int
    week_start: date_type
    week_end: date_type
    report: dict[str, Any]
    created_at: datetime
    has_pdf: bool


class LatestReportResponse(BaseModel):
    report: WeeklyReportRead | None


class HistoryReportResponse(BaseModel):
    reports: list[WeeklyReportRead]


class RunNowResponse(BaseModel):
    generated_count: int
    reports: list[WeeklyReportRead]


class WeeklyAnalystResponse(BaseModel):
    week_start: date_type | None
    week_end: date_type | None
    narrative_summary: str
    key_insights: list[str]
    recommended_actions: list[str]
    regime_outlook: str
    risk_commentary: str
    top_three_this_week: list[str]
