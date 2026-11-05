import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.markets.gating import market_allows, require_market_feature
from app.ai import service
from app.ai.company_synopsis import generate_company_synopsis
from app.ai.schemas import CompanySynopsisResponse, DailyBriefingRequest, DailyBriefingResponse, SummaryResponse
from app.auth.dependencies import get_current_org_id, get_current_user
from app.db.models.user import User
from app.db.session import get_db
from app.intelligence.repository import SignalRepository
from app.intelligence.schemas import DailyIntelligenceSummaryResponse
from app.intelligence.summary import generate_daily_intelligence_summary
from app.optimization.ai_allocation_analyst import generate_allocation_analysis
from app.optimization.repository import OptimizationRepository, to_read
from app.optimization.schemas import AllocationAnalystResponse
from app.performance.ai_alpha_analyst import generate_alpha_analysis
from app.performance.schemas import AlphaAnalystResponse
from app.portfolio.service import require_account
from app.predictive.insights import generate_predictive_insights
from app.predictive.schemas import PredictiveInsightsRequest, PredictiveInsightsResponse
from app.reports.repository import WeeklyReportRepository
from app.reports.schemas import WeeklyAnalystResponse
from app.streaming.ai_monitor import ai_monitor
from app.streaming.market_stream import market_stream
from app.streaming.schemas import AIMonitorMessage, LiveMonitorResponse, RiskEvent

router = APIRouter(prefix="/ai", tags=["ai"])
# Analyst-style commentary (summaries, alpha tiers, allocation views, company
# write-ups) is research: off on a market without it. The weekly review stays,
# minus its suggested actions (see weekly_report_analyst).
RESEARCH = [Depends(require_market_feature("research"))]


@router.post("/summary/{account_id}", response_model=SummaryResponse, dependencies=RESEARCH)
def summarize(
    account_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> SummaryResponse:
    require_account(db, account_id, org_id)
    result = service.summarize_account(db, account_id)
    return SummaryResponse(**result)


@router.post("/daily_briefing", response_model=DailyBriefingResponse, dependencies=RESEARCH)
def daily_briefing(
    payload: DailyBriefingRequest, current_user: User = Depends(get_current_user)
) -> DailyBriefingResponse:
    result = service.generate_daily_briefing(payload)
    return DailyBriefingResponse(**result)


@router.get("/company_synopsis/{symbol}", response_model=CompanySynopsisResponse, dependencies=RESEARCH)
def company_synopsis(
    symbol: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)
) -> CompanySynopsisResponse:
    result = generate_company_synopsis(db, symbol)
    return CompanySynopsisResponse(**result)


@router.get("/live_monitor", response_model=LiveMonitorResponse, dependencies=RESEARCH)
def live_monitor(current_user: User = Depends(get_current_user)) -> LiveMonitorResponse:
    # market_stream / ai_monitor are a single shared (mock) feed, not per-user data — this
    # endpoint requires a valid login but doesn't filter anything, since there's nothing to
    # filter yet. See the streaming package's own notes for the "single shared feed" caveat.
    latest = ai_monitor.latest()
    return LiveMonitorResponse(
        latest_commentary=AIMonitorMessage(**latest) if latest else None,
        recent_events=[RiskEvent(**event) for event in market_stream.risk_engine.event_log[-20:]],
    )


@router.post("/predictive_insights", response_model=PredictiveInsightsResponse, dependencies=RESEARCH)
def predictive_insights(
    payload: PredictiveInsightsRequest, current_user: User = Depends(get_current_user)
) -> PredictiveInsightsResponse:
    result = generate_predictive_insights(payload)
    return PredictiveInsightsResponse(**result)


@router.get("/daily_intelligence", response_model=DailyIntelligenceSummaryResponse, dependencies=RESEARCH)
def daily_intelligence(
    portfolio_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> DailyIntelligenceSummaryResponse:
    require_account(db, portfolio_id, org_id)
    repository = SignalRepository(db)
    signals = repository.get_latest(portfolio_id, org_id)
    result = generate_daily_intelligence_summary(signals)
    return DailyIntelligenceSummaryResponse(**result)


@router.get("/alpha_analyst", response_model=AlphaAnalystResponse, dependencies=RESEARCH)
def alpha_analyst(
    portfolio_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    org_id: uuid.UUID = Depends(get_current_org_id),
) -> AlphaAnalystResponse:
    require_account(db, portfolio_id, org_id)
    result = generate_alpha_analysis(db, current_user.id, portfolio_id)
    return AlphaAnalystResponse(**result)


@router.get("/weekly_report", response_model=WeeklyAnalystResponse)
def weekly_report_analyst(
    portfolio_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> WeeklyAnalystResponse:
    require_account(db, portfolio_id, org_id)
    repository = WeeklyReportRepository(db)
    record = repository.get_latest(portfolio_id, org_id)

    if record is None:
        return WeeklyAnalystResponse(
            week_start=None,
            week_end=None,
            narrative_summary="No weekly report yet — run the weekly report pipeline first.",
            key_insights=[],
            recommended_actions=[],
            regime_outlook="N/A",
            risk_commentary="N/A",
            top_three_this_week=[],
        )

    ai_analysis = record.report_json.get("ai_analysis", {})
    return WeeklyAnalystResponse(
        week_start=record.week_start,
        week_end=record.week_end,
        narrative_summary=ai_analysis.get("narrative_summary", ""),
        key_insights=ai_analysis.get("key_insights", []),
        recommended_actions=ai_analysis.get("recommended_actions", []) if market_allows("research") else [],
        regime_outlook=ai_analysis.get("regime_outlook", ""),
        risk_commentary=ai_analysis.get("risk_commentary", ""),
        top_three_this_week=ai_analysis.get("top_three_this_week", []),
    )


@router.get("/allocation_analyst", response_model=AllocationAnalystResponse, dependencies=RESEARCH)
def allocation_analyst(
    portfolio_id: int, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> AllocationAnalystResponse:
    require_account(db, portfolio_id, org_id)
    repository = OptimizationRepository(db)
    record = repository.get_latest(portfolio_id, org_id)

    if record is None:
        result = generate_allocation_analysis({})
        return AllocationAnalystResponse(date=None, **result)

    result = generate_allocation_analysis(to_read(record).model_dump())
    return AllocationAnalystResponse(date=record.date, **result)
