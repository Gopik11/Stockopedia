"""FastAPI router exposing LangGraph analysis endpoints.

Mounted only when settings.ENABLE_LANGGRAPH_GRAPHS is on (off by default
for safety). When mounted:
- every endpoint requires a signed-in workspace user;
- research-gated endpoints (holdings-analysis, hidden-gems, focus-analysis)
  need the Lab plan AND the market's `research` feature where applicable;
- weekly-report only accepts an account in the caller's workspace;
- graphs run synchronously in FastAPI worker threads;
- failures return a clear generic message; details go to the log;
- deterministic fallbacks ensure the product never shows a raw "Not Found"
  for narrative requests when data is partially available.
"""

import logging
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, require_feature
from app.core.exceptions import ExternalServiceError
from app.db.session import get_db
from app.markets.gating import require_market_feature
from app.portfolio.service import require_account

from .focus_analysis import focus_analysis_graph
from .hidden_gems import hidden_gems_graph
from .holdings_analysis import holdings_analysis_graph
from .weekly_report import weekly_report_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai/graphs", tags=["langgraph"])

RESEARCH = [Depends(require_feature("labs")), Depends(require_market_feature("research"))]


class HoldingsAnalysisRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    account_id: int | None = None


class FocusAnalysisRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    account_id: int | None = None


class HiddenGemsRequest(BaseModel):
    filters: dict | None = None


class WeeklyReportRequest(BaseModel):
    account_id: int


def _invoke(graph, initial: dict, thread_id: str, what: str, db: Session) -> dict:
    try:
        return graph.invoke(initial, config={"configurable": {"thread_id": thread_id, "db": db}})
    except Exception:  # noqa: BLE001
        logger.exception("LangGraph %s failed", what)
        raise ExternalServiceError(f"The {what} analysis could not be completed right now. Please try again shortly.")


@router.post("/holdings-analysis", dependencies=RESEARCH)
def run_holdings_analysis(
    payload: HoldingsAnalysisRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
):
    if payload.account_id is not None:
        require_account(db, payload.account_id, org_id)
    symbol = payload.symbol.strip().upper()
    initial = {
        "symbol": symbol,
        "account_id": payload.account_id,
        "current_step": "start",
        "messages": [],
        "technical_signals": [],
        "badges": [],
    }
    result = _invoke(holdings_analysis_graph, initial, f"{org_id}:holdings:{symbol}", "holdings", db)
    return {
        "symbol": result.get("symbol"),
        "summary": result.get("plain_english_summary"),
        "badges": result.get("badges", []),
        "volatility_band": result.get("volatility_band"),
        "regime_details": result.get("regime_details"),
        "current_step": result.get("current_step"),
    }


@router.post("/focus-analysis", dependencies=RESEARCH)
def run_focus_analysis(
    payload: FocusAnalysisRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
):
    """High-quality multi-factor Focus Analysis for any symbol.

    Returns a grounded narrative, badges, confidence, and explicit limitations.
    Always soft-fails to a deterministic summary when data or LLM is limited.
    """
    if payload.account_id is not None:
        require_account(db, payload.account_id, org_id)
    symbol = payload.symbol.strip().upper()
    initial = {
        "symbol": symbol,
        "account_id": payload.account_id,
        "current_step": "start",
        "messages": [],
        "technical_signals": [],
        "badges": [],
        "limitations": [],
    }
    result = _invoke(focus_analysis_graph, initial, f"{org_id}:focus:{symbol}", "focus analysis", db)
    return {
        "symbol": result.get("symbol"),
        "narrative": result.get("final_narrative"),
        "badges": result.get("badges", []),
        "confidence": result.get("confidence"),
        "limitations": result.get("limitations", []),
        "volatility_band": result.get("volatility_band"),
        "regime_details": result.get("regime_details"),
        "portfolio_context": result.get("portfolio_context"),
        "current_step": result.get("current_step"),
    }


@router.post("/hidden-gems", dependencies=RESEARCH)
def run_hidden_gems(
    payload: HiddenGemsRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
):
    initial = {
        "universe_filters": payload.filters or {},
        "current_step": "start",
        "messages": [],
        "candidates": [],
        "scored_results": [],
        "explanations": [],
    }
    result = _invoke(hidden_gems_graph, initial, f"{org_id}:hidden-gems", "hidden gems", db)
    return {
        "ranked_results": result.get("ranked_results", []),
        "explanations": result.get("explanations", []),
        "current_step": result.get("current_step"),
    }


@router.post("/weekly-report")
def run_weekly_report(
    payload: WeeklyReportRequest,
    db: Session = Depends(get_db),
    org_id: uuid.UUID = Depends(get_current_org_id),
):
    require_account(db, payload.account_id, org_id)
    initial = {"account_id": payload.account_id, "current_step": "start", "messages": []}
    result = _invoke(weekly_report_graph, initial, f"{org_id}:weekly:{payload.account_id}", "weekly report", db)
    return {
        "account_id": result.get("account_id"),
        "narrative": result.get("narrative"),
        "portfolio_metrics": result.get("portfolio_metrics"),
        "current_step": result.get("current_step"),
    }
