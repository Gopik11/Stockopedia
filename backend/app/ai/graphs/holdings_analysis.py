"""Holdings Analysis Graph

Multi-step workflow that:
1. Fetches / summarizes price history
2. Computes technical signals (momentum, volatility band, etc.)
3. Adds valuation and regime context
4. Produces plain-English condition summary + badges

All outputs are descriptive only — never advisory.

Integration notes:
- Prefer stored StockSignal rows when available (from stock_signals pipeline).
- Fall back to lightweight single-symbol scoring using app.stock_signals.scoring
  functions when needed.
- Price history via app.live_data.fetch_market_data or PriceHistory model.
"""

from typing import Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver

from .state import HoldingsAnalysisState


def fetch_data_node(state: HoldingsAnalysisState) -> dict:
    """Fetch price history summary. Wire to PriceHistory / live_data."""
    symbol = state.get("symbol", "UNKNOWN")
    # TODO: Query PriceHistory for symbol, compute basic stats (returns, vol)
    # Example: from app.db.models.price_history import PriceHistory
    # from app.live_data.fetch_market_data import fetch_ohlcv
    summary = {
        "symbol": symbol,
        "note": "Ready for PriceHistory / fetch_ohlcv integration",
        "data_points": 0,
        "recent_return_20d": None,
    }
    return {
        "price_history_summary": summary,
        "current_step": "data_fetched",
    }


def compute_signals_node(state: HoldingsAnalysisState) -> dict:
    """Compute signals using stock_signals.scoring or stored results."""
    symbol = state.get("symbol", "UNKNOWN")
    # TODO: Look up latest StockSignal for symbol, or call score_universe on single-symbol inputs
    # from app.stock_signals.scoring import SymbolInputs, score_universe
    signals = [
        {"type": "momentum", "label": "Momentum stable (placeholder)", "value": 0.5},
        {"type": "volatility", "label": "Moderate (placeholder)", "value": 0.22},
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
