"""FastAPI router exposing LangGraph analysis endpoints.

Mounted only when settings.ENABLE_LANGGRAPH_GRAPHS is on (off by default:
the graphs are still being wired to real data). When mounted:
- every endpoint requires a signed-in workspace user;
- holdings-analysis and hidden-gems read research data (stored Stock
  Signals / scans), so they need the Lab plan AND the market's `research`
  feature (off on India unless the deployment enables it);
- weekly-report only accepts an account in the caller's workspace;
- graphs run synchronously in FastAPI's worker threads (plain `def`), never on
  the event loop;
- graph memory (checkpointer threads) is keyed by workspace on the server,
  never by a client-supplied id, so callers can't grow it without bound;
- failures return a generic message; details go to the log.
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

from .hidden_gems import hidden_gems_graph
from .holdings_analysis import holdings_analysis_graph
from .weekly_report import weekly_report_graph

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai/graphs", tags=["langgraph"])

RESEARCH = [Depends(require_feature("labs")), Depends(require_market_feature("research"))]


class HoldingsAnalysisRequest(BaseModel):
    symbol: str = Field(min_length=1, max_length=20)
    account_id: int | None = None


class HiddenGemsRequest(BaseModel):
    filters: dict | None = None


class WeeklyReportRequest(BaseModel):
    account_id: int


def _invoke(graph, initial: dict, thread_id: str, what: str, db: Session) -> dict:
    # The request's session rides in the config (app.ai.graphs.db), so graph
    # nodes share it rather than opening their own connections.
    try:
        return graph.invoke(initial, config={"configurable": {"thread_id": thread_id, "db": db}})
    except Exception:  # noqa: BLE001 - report generically, log the detail
        logger.exception("LangGraph %s failed", what)
        raise ExternalServiceError(f"The {what} analysis could not be completed right now")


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
