"""Holdings Analysis Graph — Intelligent multi-factor descriptive analysis

Combines:
- Stored technical / composite signals (StockSignal)
- Price history statistics
- Sentiment context
- Regime classification (from existing predictive.regime_detection)

Produces a richer plain-English condition summary and badges.
All outputs are descriptive statistical conditions only — never advisory or predictive of future prices.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select

from app.db.session import SessionLocal
from app.db.models.stock_signal import StockSignal
from app.db.models.price_history import PriceHistory
from app.db.models.instrument import Instrument
from app.predictive import regime_detection
from .state import HoldingsAnalysisState


def fetch_data_node(state: HoldingsAnalysisState) -> dict:
    symbol = state.get("symbol", "UNKNOWN")
    summary = {"symbol": symbol, "data_points": 0, "recent_return_20d": None, "note": "No price history", "closes": []}

    with SessionLocal() as db:
        instrument = db.scalars(select(Instrument).where(Instrument.symbol == symbol)).first()
        if instrument:
            closes = list(
                reversed(
                    db.scalars(
                        select(PriceHistory.close_price)
                        .where(PriceHistory.instrument_id == instrument.id)
                        .order_by(PriceHistory.price_date.desc())
                        .limit(60)
                    ).all()
                )
            )
            if len(closes) >= 2 and closes[0]:
                recent_return = closes[-1] / closes[0] - 1 if len(closes) >= 21 else None
                summary = {
                    "symbol": symbol,
                    "data_points": len(closes),
                    "recent_return_20d": round(recent_return, 4) if recent_return is not None else None,
                    "last_close": closes[-1],
                    "closes": closes,
                    "note": "From stored PriceHistory",
                }

    return {"price_history_summary": summary, "current_step": "data_fetched"}


def compute_signals_node(state: HoldingsAnalysisState) -> dict:
    symbol = state.get("symbol", "UNKNOWN")
    signals = []
    volatility_band = "Unknown"
    sentiment_note = "Sentiment data not available in stored signal"

    with SessionLocal() as db:
        latest = db.scalars(
            select(StockSignal)
            .where(StockSignal.symbol == symbol)
            .order_by(StockSignal.run_date.desc())
            .limit(1)
        ).first()

        if latest:
            signals = [
                {"type": "composite_week", "label": f"Week composite: {latest.composite_week:.1f}", "value": latest.composite_week},
                {"type": "direction_week", "label": latest.direction_week, "value": None},
                {"type": "trend_week", "label": f"Trend (week): {latest.trend_score_week:.1f}", "value": latest.trend_score_week},
                {"type": "sentiment", "label": f"Sentiment score: {latest.sentiment_score:.1f}", "value": latest.sentiment_score},
            ]
            volatility_band = "Moderate"
            if latest.assumptions:
                for a in latest.assumptions:
                    if "volatility" in a.lower():
                        volatility_band = "Elevated"
                        break
            if latest.sentiment_score is not None:
                if latest.sentiment_score > 6.5:
                    sentiment_note = "Headline sentiment relatively positive (LLM-scored)"
                elif latest.sentiment_score < 3.5:
                    sentiment_note = "Headline sentiment relatively negative (LLM-scored)"
                else:
                    sentiment_note = "Headline sentiment mixed / neutral (LLM-scored)"
        else:
            signals = [{"type": "momentum", "label": "No stored signal available", "value": None}]

    return {
        "technical_signals": signals,
        "volatility_band": volatility_band,
        "sentiment_note": sentiment_note,
        "current_step": "signals_computed",
    }


def context_node(state: HoldingsAnalysisState) -> dict:
    """Run existing regime detector on available price history."""
    price_summary = state.get("price_history_summary") or {}
    closes = price_summary.get("closes") or []
    regime_label = "Insufficient history for regime classification"
    regime_details = {}

    if len(closes) >= 25:
        try:
            regime = regime_detection.classify_regime(closes)
            markov = regime_detection.two_state_markov_switching(closes)
            kalman = regime_detection.kalman_trend(closes)
            regime_label = regime["label"]
            regime_details = {
                "label": regime["label"],
                "volatility_ratio": regime["volatility_ratio"],
                "drawdown": regime["drawdown"],
                "markov_state": markov["current_state"],
                "kalman_direction": kalman["direction"],
            }
        except Exception:
            regime_label = "Regime classification unavailable"

    return {
        "valuation_context": "Cross-sectional valuation relative to universe (see stored signal for details)",
        "regime": regime_label,
        "regime_details": regime_details,
        "current_step": "context_added",
    }


def summary_node(state: HoldingsAnalysisState) -> dict:
    symbol = state.get("symbol", "Unknown")
    vol = state.get("volatility_band", "unknown")
    signals = state.get("technical_signals") or []
    price_summary = state.get("price_history_summary") or {}
    sentiment_note = state.get("sentiment_note", "")
    regime = state.get("regime", "unknown")
    regime_details = state.get("regime_details") or {}

    direction = next((s["label"] for s in signals if s.get("type") == "direction_week"), "Neutral / Uncertain")
    ret = price_summary.get("recent_return_20d")
    ret_text = f" Approximate 20-day return: {ret*100:+.1f}%." if ret is not None else ""

    regime_text = f" Statistical regime label: {regime}."
    if regime_details.get("markov_state"):
        regime_text += f" Volatility state: {regime_details['markov_state']}. Kalman trend: {regime_details.get('kalman_direction', 'n/a')}."

    summary = (
        f"{symbol} multi-factor condition summary (descriptive only): "
        f"Latest stored signal direction is '{direction}'. "
        f"Volatility band: {vol}. {sentiment_note}.{ret_text}{regime_text} "
        "These statistical conditions do not predict future prices or imply any action."
    )

    badges = [
        {"label": f"Volatility: {vol}", "type": "volatility"},
        {"label": direction, "type": "direction"},
        {"label": f"Regime: {regime}", "type": "regime"},
    ]
    if ret is not None:
        badges.append({"label": f"20d: {ret*100:+.1f}%", "type": "return"})
    sentiment_badge = next((s for s in signals if s.get("type") == "sentiment"), None)
    if sentiment_badge:
        badges.append({"label": sentiment_badge["label"], "type": "sentiment"})
    if regime_details.get("markov_state"):
        badges.append({"label": f"Vol state: {regime_details['markov_state']}", "type": "regime"})

    return {
        "plain_english_summary": summary,
        "badges": badges,
        "regime_details": regime_details,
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
