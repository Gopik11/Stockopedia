"""Holdings Analysis Graph

Multi-step workflow that explains one holding from real computed numbers:
1. Fetch its stored daily prices and basic statistics.
2. Compute technical signals with the shared signal engine
   (app.portfolio.signals: momentum, EWMA volatility band, 200-day trend,
   ATR range), plus the latest stored Stock Signals reading if there is one.
3. Add valuation context and both market-level and symbol-level regime.
4. Produce a plain-English condition summary and badges.

Every sentence is built from those numbers; when data is missing the summary
says so instead of filling the gap. Descriptive only — never advisory.
"""

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.db.models.stock_signal import StockSignal
from app.portfolio import crud
from app.portfolio import signals as sig
from app.predictive import regime_detection

from .db import node_session
from .state import HoldingsAnalysisState


def fetch_data_node(state: HoldingsAnalysisState, config: RunnableConfig) -> dict:
    """Stored daily prices for the symbol, and its ~20-session return."""
    symbol = state.get("symbol", "UNKNOWN")
    with node_session(config) as db:
        closes = [row.close_price for row in sig._rows(db, symbol)]
    summary = {"symbol": symbol, "data_points": len(closes), "recent_return_20d": None, "last_close": None,
               "closes": closes, "note": "No price history available"}
    if len(closes) >= 2:
        window = closes[-21:]
        summary.update(
            recent_return_20d=round(window[-1] / window[0] - 1, 4) if window[0] else None,
            last_close=closes[-1],
            note="Computed from stored price history",
        )
    return {"price_history_summary": summary, "current_step": "data_fetched"}


def compute_signals_node(state: HoldingsAnalysisState, config: RunnableConfig) -> dict:
    """The same signals Holdings shows (app.portfolio.signals), plus the
    latest stored Stock Signals reading when one exists."""
    symbol = state.get("symbol", "UNKNOWN")
    with node_session(config) as db:
        rows = sig._rows(db, symbol)
        latest = db.scalars(
            select(StockSignal).where(StockSignal.symbol == symbol).order_by(StockSignal.run_date.desc()).limit(1)
        ).first()
    closes = [row.close_price for row in rows]

    computed = []
    for kind, value in (
        ("momentum", sig.momentum(closes)),
        ("volatility", sig.volatility(closes)),
        ("trend", sig.trend(closes)),
        ("range", sig.price_range(rows)),
    ):
        if value is not None:
            computed.append({"type": kind, **value})
    if latest is not None:
        computed.append({
            "type": "stock_signal",
            "label": latest.direction_week,
            "value": latest.composite_week,
            "detail": f"Stored Stock Signals ({latest.run_date}): week direction '{latest.direction_week}', composite {latest.composite_week:.1f}",
        })

    volatility = next((s for s in computed if s["type"] == "volatility"), None)
    return {
        "technical_signals": computed,
        "volatility_band": volatility["band"] if volatility else None,
        "current_step": "signals_computed",
    }


def context_node(state: HoldingsAnalysisState, config: RunnableConfig) -> dict:
    """Valuation, market regime, and symbol-level regime classification."""
    symbol = state.get("symbol", "UNKNOWN")
    account_id = state.get("account_id")
    price_summary = state.get("price_history_summary") or {}
    closes = price_summary.get("closes") or []

    with node_session(config) as db:
        regime = sig.market_regime(db)
        peers = [symbol]
        if account_id is not None:
            peers += [p.instrument.symbol for p in crud.list_positions(db, account_id) if p.instrument.symbol != symbol]
    pes = sig._pe_lookup(peers)
    positive = [pe for pe in pes.values() if pe is not None and pe > 0]
    median = sorted(positive)[len(positive) // 2] if len(positive) >= 2 else None
    valuation = sig.valuation(pes.get(symbol), median)

    symbol_regime = None
    if len(closes) >= 25:
        try:
            classed = regime_detection.classify_regime(closes)
            markov = regime_detection.two_state_markov_switching(closes)
            kalman = regime_detection.kalman_trend(closes)
            symbol_regime = {
                "label": classed["label"],
                "volatility_ratio": round(classed["volatility_ratio"], 2),
                "drawdown": round(classed["drawdown"], 3),
                "markov_state": markov["current_state"],
                "kalman_direction": kalman["direction"],
            }
        except Exception:
            symbol_regime = None

    return {
        "valuation_context": valuation["detail"] if valuation else None,
        "regime": regime["detail"] if regime else None,
        "symbol_regime": symbol_regime,
        "current_step": "context_added",
    }


def summary_node(state: HoldingsAnalysisState) -> dict:
    """Plain English and badges, strictly from the numbers above."""
    symbol = state.get("symbol", "Unknown")
    computed = {s["type"]: s for s in state.get("technical_signals") or []}
    price = state.get("price_history_summary") or {}
    symbol_regime = state.get("symbol_regime")

    if not computed and not price.get("data_points"):
        return {
            "plain_english_summary": f"{symbol}: no stored price history yet — fetch prices on Holdings to analyse it.",
            "badges": [],
            "current_step": "complete",
        }

    sentences, badges = [], []
    if price.get("recent_return_20d") is not None:
        sentences.append(f"Over about 20 sessions it moved {price['recent_return_20d'] * 100:+.1f}%.")
        badges.append({"label": f"20d: {price['recent_return_20d'] * 100:+.1f}%", "type": "return"})
    for kind in ("momentum", "volatility", "trend"):
        if kind in computed:
            item = computed[kind]
            label = item.get("state") or item.get("band")
            sentences.append(f"{kind.capitalize()}: {label} — {item['detail']}.")
            badges.append({"label": label, "type": kind})
    if "range" in computed:
        sentences.append(computed["range"]["detail"])
    if "stock_signal" in computed:
        sentences.append(computed["stock_signal"]["detail"] + ".")
    if state.get("valuation_context"):
        sentences.append(f"Valuation: {state['valuation_context']}.")
    if state.get("regime"):
        sentences.append(f"Market: {state['regime']}.")
    if symbol_regime:
        sentences.append(
            f"Symbol regime label: {symbol_regime['label']} "
            f"(vol state {symbol_regime['markov_state']}, Kalman {symbol_regime['kalman_direction']})."
        )
        badges.append({"label": f"Regime: {symbol_regime['label']}", "type": "regime"})
        badges.append({"label": f"Vol: {symbol_regime['markov_state']}", "type": "regime"})
    sentences.append("These describe recent conditions only and do not imply any particular action.")
    return {
        "plain_english_summary": f"{symbol}: " + " ".join(sentences),
        "badges": badges,
        "symbol_regime": symbol_regime,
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
    return builder.compile(checkpointer=InMemorySaver())


holdings_analysis_graph = build_holdings_analysis_graph()
