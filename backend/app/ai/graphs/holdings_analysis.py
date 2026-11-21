"""Holdings Analysis Graph

Multi-step workflow that:
1. Fetches / summarizes price history
2. Computes technical signals (momentum, volatility band, etc.)
3. Adds valuation and regime context
4. Produces plain-English condition summary + badges

All outputs are descriptive only — never advisory.
"""

from typing import Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select

from app.db.session import SessionLocal
from app.db.models.stock_signal import StockSignal
from app.db.models.price_history import PriceHistory
from app.db.models.instrument import Instrument
from .state import HoldingsAnalysisState


def fetch_data_node(state: HoldingsAnalysisState) -> dict:
    """Fetch basic price history statistics."""
    symbol = state.get("symbol", "UNKNOWN")
    summary = {
        "symbol": symbol,
        "data_points": 0,
        "recent_return_20d": None,
        "note": "No price history available",
    }

    with SessionLocal() as db:
        instrument = db.scalars(select(Instrument).where(Instrument.symbol == symbol)).first()
        if instrument:
            closes = db.scalars(
                select(PriceHistory.close_price)
                .where(PriceHistory.instrument_id == instrument.id)
                .order_by(PriceHistory.price_date.desc())
                .limit(21)
            ).all()
            closes = list(reversed(closes))  # oldest to newest
            if len(closes) >= 2:
                recent_return = (closes[-1] / closes[0] - 1) if closes[0] else None
                summary = {
                    "symbol": symbol,
                    "data_points": len(closes),
                    "recent_return_20d": round(recent_return, 4) if recent_return is not None else None,
                    "last_close": closes[-1],
                    "note": "Computed from stored PriceHistory",
                }

    return {
        "price_history_summary": summary,
        "current_step": "data_fetched",
    }


def compute_signals_node(state: HoldingsAnalysisState) -> dict:
    """Look up latest stored StockSignal for the symbol."""
    symbol = state.get("symbol", "UNKNOWN")
    signals = []
    volatility_band = "Unknown"

    with SessionLocal() as db:
        latest = db.scalars(
            select(StockSignal)
            .where(StockSignal.symbol == symbol)
            .order_by(StockSignal.run_date.desc())
            .limit(1)
        ).first()

        if latest:
            signals = [
                {"type": "composite_week", "label": f"Week composite: {latest.composite_week}", "value": latest.composite_week},
                {"type": "direction_week", "label": latest.direction_week, "value": None},
                {"type": "trend_week", "label": f"Trend score (week): {latest.trend_score_week}", "value": latest.trend_score_week},
            ]
            volatility_band = "Moderate"
            if latest.assumptions:
                for a in latest.assumptions:
                    if "volatility" in a.lower():
                        volatility_band = "Elevated"
                        break
        else:
            signals = [
                {"type": "momentum", "label": "No stored signal available", "value": None},
            ]

    return {
        "technical_signals": signals,
        "volatility_band": volatility_band,
        "current_step": "signals_computed",
    }


def context_node(state: HoldingsAnalysisState) -> dict:
    """Add valuation and regime context."""
    return {
        "valuation_context": "Valuation appears reasonable relative to portfolio median",
        "regime": "risk-on",
        "current_step": "context_added",
    }


def summary_node(state: HoldingsAnalysisState) -> dict:
    """Generate plain-English summary and badges from signals."""
    symbol = state.get("symbol", "Unknown")
    vol = state.get("volatility_band", "unknown")
    signals = state.get("technical_signals") or []
    price_summary = state.get("price_history_summary") or {}

    direction = next((s["label"] for s in signals if s.get("type") == "direction_week"), "Neutral / Uncertain")
    ret = price_summary.get("recent_return_20d")
    ret_text = f" Recent ~20-day return: {ret*100:+.1f}%." if ret is not None else ""

    summary = (
        f"{symbol}: Latest stored signal direction is '{direction}'. "
        f"Volatility band is {vol}.{ret_text} "
        "These are statistical conditions only and do not imply any particular action."
    )
    badges = [
        {"label": f"Volatility: {vol}", "type": "volatility"},
        {"label": direction, "type": "direction"},
    ]
    if ret is not None:
        badges.append({"label": f"20d: {ret*100:+.1f}%", "type": "return"})

    return {
        "plain_english_summary": summary,
        "badges": badges,
        "current_step": "complete",
    }


def build_holdings_analysis_graph():
    builder = StateGraph(HoldingsAnalysisState)

    builder.add_node("fetch_data", fetch_data_node)
    builder.add_node("compute_signals", compute_signals_node)
    builder.add_node("add_context", context_node)
    builder.add_node("generate_summary", summary_node)

    builder.set_entry_point("fetch_data")
    builder.add_edge("fetch_data", "compute_signals")
    builder.add_edge("compute_signals", "add_context")
    builder.add_edge("add_context", "generate_summary")
    builder.add_edge("generate_summary", END)

    checkpointer = InMemorySaver()
    return builder.compile(checkpointer=checkpointer)


holdings_analysis_graph = build_holdings_analysis_graph()
