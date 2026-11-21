"""Holdings Analysis Graph

Multi-step workflow that explains one holding from real computed numbers:
1. Fetch its stored daily prices and basic statistics.
2. Compute technical signals with the shared signal engine
   (app.portfolio.signals: momentum, EWMA volatility band, 200-day trend,
   ATR range), the stock's own price-behaviour regime
   (app.predictive.regime_detection), and the latest stored Stock Signals
   reading with its headline sentiment, if there is one.
3. Add valuation context (trailing P/E, vs the account's median when an
   account is given) and the market regime (benchmark vs its 200-day average).
4. Produce a plain-English condition summary and badges.

Every sentence is built from those numbers; when data is missing the summary
says so instead of filling the gap. Descriptive only — never advisory.
"""

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.core.exceptions import ValidationAppError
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
               "note": "No price history available"}
    if len(closes) >= 2:
        window = closes[-21:]
        summary.update(
            recent_return_20d=round(window[-1] / window[0] - 1, 4) if window[0] else None,
            last_close=closes[-1],
            note="Computed from stored price history",
        )
    return {"price_history_summary": summary, "current_step": "data_fetched"}


# classify_regime's labels, in words that fit a single stock and say what
# the rule behind each one actually checks.
REGIME_DESCRIPTIONS = {
    "liquidity-crisis": "severe stress (deep drawdown, volatility far above its usual level)",
    "rate-shock": "a volatility shock (volatility about double its usual level, with a drawdown)",
    "risk-off": "falling, with volatility above its usual level",
    "risk-on": "rising, with volatility below its usual level",
    "momentum": "trending (recent moves have tended to follow through)",
    "mean-reversion": "no clear trend (recent moves have tended to reverse or stall)",
}
SENTIMENT_TONE_CUTOFF = 0.15  # the Stock Signals engine's own positive/negative cut-off on -1..1


def stock_regime(closes: list[float]) -> dict | None:
    """This stock's own price-behaviour regime: the rule-based classifier over
    the last 20 sessions against up to a year of history, the low/high
    volatility state, and the Kalman trend direction. None with fewer than
    30 sessions of prices."""
    history = closes[-252:]
    if len(history) < 30:
        return None
    try:
        regime = regime_detection.classify_regime(history)
        vol_state = regime_detection.two_state_markov_switching(history)
        kalman = regime_detection.kalman_trend(history[-21:])
    except ValidationAppError:
        return None
    return {
        "label": regime["label"],
        "description": REGIME_DESCRIPTIONS.get(regime["label"], regime["label"]),
        "volatility_ratio": round(regime["volatility_ratio"], 2),
        "return_20d_pct": round(regime["cumulative_return"] * 100, 1),
        "max_drawdown_20d_pct": round(regime["drawdown"] * 100, 1),
        "volatility_state": vol_state["current_state"],
        "kalman_direction": kalman["direction"],
        "sessions_used": len(history),
    }


def headline_sentiment(latest: StockSignal | None) -> dict | None:
    """Company headline sentiment from the latest Stock Signals run (LLM-scored,
    -1..1), or None when that run scored no company headlines. The stored
    sentiment_score blends company, sector and macro headlines and falls back
    to a neutral 5 without them, so it isn't read as the company's tone."""
    company = ((latest.inputs or {}).get("company_sentiment") if latest is not None else None)
    if company is None:
        return None
    tone = ("positive" if company > SENTIMENT_TONE_CUTOFF
            else "negative" if company < -SENTIMENT_TONE_CUTOFF else "mixed")
    return {
        "tone": tone,
        "company": round(company, 2),
        "blended_score": round(latest.sentiment_score, 1),
        "detail": (f"Headline sentiment (LLM-scored, {latest.run_date}): {tone} for the company "
                   f"({company:+.2f} on a -1 to +1 scale); {latest.sentiment_score:.1f}/10 "
                   "blended with sector and market headlines"),
    }


def compute_signals_node(state: HoldingsAnalysisState, config: RunnableConfig) -> dict:
    """The same signals Holdings shows (app.portfolio.signals), the stock's
    own regime, plus the latest stored Stock Signals reading and its headline
    sentiment when they exist."""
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
    regime = stock_regime(closes)
    if regime is not None:
        computed.append({
            "type": "stock_regime",
            "label": regime["label"],
            "detail": (f"Its own price behaviour: {regime['description']} — 20-session volatility "
                       f"{regime['volatility_ratio']:.1f}x its longer-run level, deepest dip "
                       f"{regime['max_drawdown_20d_pct']:.1f}%, a {regime['volatility_state'].replace('-vol', '-volatility')} period, "
                       f"Kalman trend {regime['kalman_direction']}"),
        })
    sentiment = headline_sentiment(latest)
    if sentiment is not None:
        computed.append({"type": "sentiment", "label": sentiment["tone"], "detail": sentiment["detail"]})

    volatility = next((s for s in computed if s["type"] == "volatility"), None)
    return {
        "technical_signals": computed,
        "volatility_band": volatility["band"] if volatility else None,
        "regime_details": regime,
        "sentiment_note": sentiment["detail"] if sentiment else None,
        "current_step": "signals_computed",
    }


def context_node(state: HoldingsAnalysisState, config: RunnableConfig) -> dict:
    """Valuation (trailing P/E; vs the account's median P/E when an account
    is given) and the market regime — or None when they can't be computed."""
    symbol = state.get("symbol", "UNKNOWN")
    account_id = state.get("account_id")
    with node_session(config) as db:
        regime = sig.market_regime(db)
        peers = [symbol]
        if account_id is not None:
            peers += [p.instrument.symbol for p in crud.list_positions(db, account_id) if p.instrument.symbol != symbol]
    pes = sig._pe_lookup(peers)
    positive = [pe for pe in pes.values() if pe is not None and pe > 0]
    median = sorted(positive)[len(positive) // 2] if len(positive) >= 2 else None
    valuation = sig.valuation(pes.get(symbol), median)
    return {
        "valuation_context": valuation["detail"] if valuation else None,
        "regime": regime["detail"] if regime else None,
        "current_step": "context_added",
    }


def summary_node(state: HoldingsAnalysisState) -> dict:
    """Plain English and badges, strictly from the numbers above."""
    symbol = state.get("symbol", "Unknown")
    computed = {s["type"]: s for s in state.get("technical_signals") or []}
    price = state.get("price_history_summary") or {}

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
    if "stock_regime" in computed:
        sentences.append(computed["stock_regime"]["detail"] + ".")
        badges.append({"label": f"Regime: {computed['stock_regime']['label']}", "type": "regime"})
    if "sentiment" in computed:
        sentences.append(computed["sentiment"]["detail"] + ".")
        badges.append({"label": f"Headlines: {computed['sentiment']['label']}", "type": "sentiment"})
    if "stock_signal" in computed:
        sentences.append(computed["stock_signal"]["detail"] + ".")
    if state.get("valuation_context"):
        sentences.append(f"Valuation: {state['valuation_context']}.")
    if state.get("regime"):
        sentences.append(f"Market: {state['regime']}.")
    sentences.append("These describe recent conditions only and do not imply any particular action.")
    return {"plain_english_summary": f"{symbol}: " + " ".join(sentences), "badges": badges, "current_step": "complete"}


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
