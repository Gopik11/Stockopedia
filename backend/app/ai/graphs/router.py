"""FastAPI router exposing LangGraph analysis endpoints."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional

from .holdings_analysis import holdings_analysis_graph
from .hidden_gems import hidden_gems_graph

router = APIRouter(prefix="/ai/graphs", tags=["langgraph"])


class HoldingsAnalysisRequest(BaseModel):
    symbol: str
    account_id: Optional[int] = None
    thread_id: Optional[str] = None


class HiddenGemsRequest(BaseModel):
    filters: Optional[dict] = None
    thread_id: Optional[str] = None


@router.post("/holdings-analysis")
async def run_holdings_analysis(payload: HoldingsAnalysisRequest):
    config = {"configurable": {"thread_id": payload.thread_id or f"holdings-{payload.symbol}"}}
    initial = {
        "symbol": payload.symbol,
        "account_id": payload.account_id,
        "current_step": "start",
        "messages": [],
        "technical_signals": [],
        "badges": [],
    }
    try:
        result = holdings_analysis_graph.invoke(initial, config=config)
        return {
            "symbol": result.get("symbol"),
            "summary": result.get("plain_english_summary"),
            "badges": result.get("badges", []),
            "volatility_band": result.get("volatility_band"),
            "current_step": result.get("current_step"),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/hidden-gems")
async def run_hidden_gems(payload: HiddenGemsRequest):
    config = {"configurable": {"thread_id": payload.thread_id or "hidden-gems"}}
    initial = {
        "universe_filters": payload.filters or {},
        "current_step": "start",
        "messages": [],
        "candidates": [],
        "scored_results": [],
        "explanations": [],
    }
    try:
        result = hidden_gems_graph.invoke(initial, config=config)
        return {
            "ranked_results": result.get("ranked_results", []),
            "explanations": result.get("explanations", []),
            "current_step": result.get("current_step"),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
