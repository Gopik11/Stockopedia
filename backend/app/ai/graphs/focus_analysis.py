"""Focus Analysis Graph — production-grade symbol-level narrative.

Best-in-class grounded multi-factor analysis for any symbol:
1. Fetch price history and basic statistics (deterministic).
2. Compute technical signals, stock regime, volatility band, sentiment (deterministic).
3. Add valuation + market regime context.
4. Optionally enrich with portfolio impact if account_id is provided.
5. Build structured facts.
6. Generate high-quality grounded narrative via LLM (with strong deterministic fallback).
7. Attach badges, confidence, and explicit limitations.

Every claim is backed by computed numbers. Descriptive only — never advisory.
Designed for reliability: soft-fails to structured summary if LLM is unavailable.
"""

from __future__ import annotations

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph
from sqlalchemy import select

from app.ai.grounded_narrator import narrate
from app.core.exceptions import ValidationAppError
from app.db.models.stock_signal import StockSignal
from app.portfolio import crud
from app.portfolio import signals as sig
from app.predictive import regime_detection

from .db import node_session
from .state import FocusAnalysisState


REGIME_DESCRIPTIONS = {
    "liquidity-crisis": "severe stress (deep drawdown, volatility far above its usual level)",
    "rate-shock": "a volatility shock (volatility about double its usual level, with a drawdown)",
    "risk-off": "falling, with volatility above its usual level",
    "risk-on": "rising, with volatility below its usual level",
    "momentum": "trending (recent moves have tended to follow through)",
    "mean-reversion": "no clear trend (recent moves have tended to reverse or stall)",
}
SENTIMENT_TONE_CUTOFF = 0.15


def fetch_data_node(state: FocusAnalysisState, config: RunnableConfig) -> dict:
    symbol = state.get("symbol", "UNKNOWN")
    with node_session(config) as db:
        closes = [row.close_price for row in sig._rows(db, symbol)]
    summary = {
        "symbol": symbol,
        "data_points": len(closes),
        "recent_return_20d": None,
        "last_close": None,
        "note": "No price history available",
    }
    if len(closes) >= 2:
        window = closes[-21:]
        summary.update(
            recent_return_20d=round(window[-1] / window[0] - 1, 4) if window[0] else None,
            last_close=closes[-1],
            note="Computed from stored price history",
        )
    return {"price_history_summary": summary, "current_step": "data_fetched"}


def stock_regime(closes: list[float]) -> dict | None:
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
    company = ((latest.inputs or {}).get("company_sentiment") if latest is not None else None)
    if company is None:
        return None
    tone = (
        "positive" if company > SENTIMENT_TONE_CUTOFF
        else "negative" if company < -SENTIMENT_TONE_CUTOFF
        else "mixed"
    )
    return {
        "tone": tone,
        "company": round(company, 2),
        "blended_score": round(latest.sentiment_score, 1),
        "detail": (
            f"Headline sentiment (LLM-scored, {latest.run_date}): {tone} for the company "
            f"({company:+.2f} on a -1 to +1 scale); {latest.sentiment_score:.1f}/10 "
            "blended with sector and market headlines"
        ),
    }


def compute_signals_node(state: FocusAnalysisState, config: RunnableConfig) -> dict:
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
            "detail": (
                f"Its own price behaviour: {regime['description']} — 20-session volatility "
                f"{regime['volatility_ratio']:.1f}x its longer-run level, deepest dip "
                f"{regime['max_drawdown_20d_pct']:.1f}%, a {regime['volatility_state'].replace('-vol', '-volatility')} period, "
                f"Kalman trend {regime['kalman_direction']}"
            ),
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


def context_node(state: FocusAnalysisState, config: RunnableConfig) -> dict:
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


def portfolio_context_node(state: FocusAnalysisState, config: RunnableConfig) -> dict:
    """Optional portfolio impact when an account is provided."""
    account_id = state.get("account_id")
    symbol = state.get("symbol", "UNKNOWN")
    if account_id is None:
        return {"portfolio_context": None, "current_step": "portfolio_context_skipped"}

    with node_session(config) as db:
        positions = [p for p in crud.list_positions(db, account_id) if p.quantity != 0]
        if not positions:
            return {"portfolio_context": {"note": "Account has no open positions"}, "current_step": "portfolio_context_done"}

        total_value = 0.0
        symbol_value = 0.0
        for p in positions:
            # Approximate with cost basis if live price unavailable in this path
            mv = p.quantity * (p.avg_cost or 0)
            total_value += mv
            if p.instrument.symbol == symbol:
                symbol_value = mv

        weight = (symbol_value / total_value * 100) if total_value > 0 else 0.0
        return {
            "portfolio_context": {
                "weight_pct": round(weight, 1),
                "is_held": weight > 0,
                "positions_count": len(positions),
                "note": f"{symbol} represents approximately {weight:.1f}% of the account's cost-basis value" if weight > 0 else f"{symbol} is not currently held",
            },
            "current_step": "portfolio_context_done",
        }


def build_facts_node(state: FocusAnalysisState) -> dict:
    """Assemble clean structured facts for the narrator."""
    symbol = state.get("symbol", "Unknown")
    price = state.get("price_history_summary") or {}
    signals = {s["type"]: s for s in (state.get("technical_signals") or [])}

    facts = {
        "symbol": symbol,
        "price_summary": price,
        "momentum": signals.get("momentum"),
        "volatility": signals.get("volatility"),
        "trend": signals.get("trend"),
        "range": signals.get("range"),
        "stock_regime": signals.get("stock_regime"),
        "stock_signal": signals.get("stock_signal"),
        "sentiment": signals.get("sentiment"),
        "valuation_context": state.get("valuation_context"),
        "market_regime": state.get("regime"),
        "portfolio_context": state.get("portfolio_context"),
    }
    return {"structured_facts": facts, "current_step": "facts_built"}


def _deterministic_narrative(state: FocusAnalysisState) -> str:
    """High-quality template used as fallback and baseline."""
    symbol = state.get("symbol", "Unknown")
    price = state.get("price_history_summary") or {}
    signals = {s["type"]: s for s in (state.get("technical_signals") or [])}

    if not signals and not price.get("data_points"):
        return (
            f"{symbol}: no stored price history is available yet. "
            "Fetch or sync prices on Holdings to run a full Focus Analysis. "
            "This is a descriptive condition report only."
        )

    sentences = [f"Focus Analysis for {symbol}."]
    if price.get("recent_return_20d") is not None:
        sentences.append(f"Over roughly the last 20 sessions it moved {price['recent_return_20d'] * 100:+.1f}%.")
    for kind in ("momentum", "volatility", "trend"):
        if kind in signals:
            item = signals[kind]
            label = item.get("state") or item.get("band")
            sentences.append(f"{kind.capitalize()}: {label} — {item.get('detail', '')}.")
    if "stock_regime" in signals:
        sentences.append(signals["stock_regime"]["detail"] + ".")
    if "sentiment" in signals:
        sentences.append(signals["sentiment"]["detail"] + ".")
    if state.get("valuation_context"):
        sentences.append(f"Valuation context: {state['valuation_context']}.")
    if state.get("regime"):
        sentences.append(f"Market regime: {state['regime']}.")
    if state.get("portfolio_context") and state["portfolio_context"].get("note"):
        sentences.append(state["portfolio_context"]["note"] + ".")
    sentences.append(
        "These statements describe recent statistical conditions only and do not constitute "
        "investment advice or a recommendation to buy, sell, or hold."
    )
    return " ".join(sentences)


def generate_narrative_node(state: FocusAnalysisState) -> dict:
    fallback = _deterministic_narrative(state)
    facts = state.get("structured_facts") or {}

    if not facts.get("price_summary", {}).get("data_points") and not state.get("technical_signals"):
        return {
            "final_narrative": fallback,
            "draft_narrative": fallback,
            "confidence": 0.3,
            "limitations": ["Insufficient price history for a full multi-factor analysis."],
            "current_step": "complete",
        }

    task = (
        "Write a clear, professional 5-8 sentence Focus Analysis narrative for an individual investor. "
        "Cover recent price behaviour, key technical and regime conditions, valuation context if present, "
        "and any portfolio context if present. End by explicitly noting that the description is of "
        "recent statistical conditions only and is not investment advice."
    )

    narrative = narrate(
        facts=facts,
        task=task,
        fallback=fallback,
        max_tokens=550,
    )

    limitations = [
        "Metrics are primarily backward-looking and based on stored price history.",
        "Regime labels are statistical classifications, not predictions of future returns.",
        "This is a descriptive condition report only — not investment advice.",
    ]

    # Simple confidence heuristic
    confidence = 0.55
    if state.get("technical_signals"):
        confidence += 0.15
    if state.get("regime_details"):
        confidence += 0.1
    if state.get("valuation_context"):
        confidence += 0.05
    if state.get("portfolio_context"):
        confidence += 0.05
    confidence = min(round(confidence, 2), 0.92)

    badges = []
    for s in state.get("technical_signals") or []:
        label = s.get("state") or s.get("band") or s.get("label")
        if label:
            badges.append({"label": str(label), "type": s.get("type", "signal")})

    return {
        "final_narrative": narrative,
        "draft_narrative": narrative,
        "badges": badges,
        "confidence": confidence,
        "limitations": limitations,
        "current_step": "complete",
    }


def build_focus_analysis_graph():
    builder = StateGraph(FocusAnalysisState)
    builder.add_node("fetch_data", fetch_data_node)
    builder.add_node("compute_signals", compute_signals_node)
    builder.add_node("add_context", context_node)
    builder.add_node("portfolio_context", portfolio_context_node)
    builder.add_node("build_facts", build_facts_node)
    builder.add_node("generate_narrative", generate_narrative_node)

    builder.set_entry_point("fetch_data")
    builder.add_edge("fetch_data", "compute_signals")
    builder.add_edge("compute_signals", "add_context")
    builder.add_edge("add_context", "portfolio_context")
    builder.add_edge("portfolio_context", "build_facts")
    builder.add_edge("build_facts", "generate_narrative")
    builder.add_edge("generate_narrative", END)

    return builder.compile(checkpointer=InMemorySaver())


focus_analysis_graph = build_focus_analysis_graph()
