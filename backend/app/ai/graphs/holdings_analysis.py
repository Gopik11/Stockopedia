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

from .state import HoldingsAnalysisState


def fetch_data_node(state: HoldingsAnalysisState) -> dict:
    """Placeholder: integrate with existing price history / data services."""
    symbol = state.get("symbol", "UNKNOWN")
    # TODO: call existing services for price history, fundamentals
    summary = {
        "symbol": symbol,
        "note": "Price history summary placeholder — wire to real data provider",
        "data_points": 0,
    }
    return {
        "price_history_summary": summary,
        "current_step": "data_fetched",
    }


def compute_signals_node(state: HoldingsAnalysisState) -> dict:
    """Placeholder: compute momentum, volatility bands, etc."""
    # TODO: call existing technical indicator / volatility services
    signals = [
        {"type": "momentum", "label": "Momentum stable", "value": 0.5},
        {"type": "volatility", "label": "Moderate", "value": 0.22},
    ]
    return {
        "technical_signals": signals,
        "volatility_band": "Moderate",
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
    """Generate plain-English summary and badges."""
    symbol = state.get("symbol", "Unknown")
    vol = state.get("volatility_band", "unknown")
    summary = (
        f"{symbol}: Volatility is currently {vol}. "
        "Momentum appears stable. These are statistical conditions only and "
        "do not imply any particular action."
    )
    badges = [
        {"label": f"Volatility: {vol}", "type": "volatility"},
        {"label": "Momentum: stable", "type": "momentum"},
    ]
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

    # Use in-memory checkpointer for development; swap for PostgresSaver in production
    checkpointer = InMemorySaver()
    return builder.compile(checkpointer=checkpointer)


holdings_analysis_graph = build_holdings_analysis_graph()
