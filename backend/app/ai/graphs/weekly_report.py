"""Weekly Report Narrative Graph

Pulls the account's real numbers from existing services and turns them into
a grounded, non-advisory narrative:
- positions and values (app.portfolio.holdings),
- top contributors / detractors by unrealized P&L and today's move,
- realized P&L for the current tax year (app.tax.insights),
- market regime and attention list (app.portfolio.signals).
Every sentence is built from those numbers; nothing is assumed when data is
missing. The final narrative may be polished by the grounded LLM narrator
when an API key is available; otherwise the deterministic template is kept.
"""

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph

from app.ai.grounded_narrator import narrate
from app.db.models.account import Account
from app.portfolio import crud
from app.portfolio.holdings import build_portfolio_market_summary
from app.portfolio.signals import portfolio_signals
from app.tax.insights import realized_summary

from .db import node_session
from .state import WeeklyReportState


def fetch_metrics_node(state: WeeklyReportState, config: RunnableConfig) -> dict:
    account_id = state.get("account_id")
    with node_session(config) as db:
        account = db.get(Account, account_id)
        if account is None:
            return {"portfolio_metrics": None, "top_contributors": [], "regime_summary": None,
                    "error": "Account not found", "current_step": "metrics_fetched"}
        # Open holdings only: fully sold positions stay in the table at zero
        # quantity, and a weekly narrative is about what is held now.
        held = [p for p in crud.list_positions(db, account_id) if p.quantity != 0]
        summary = build_portfolio_market_summary(db, held)
        realized = realized_summary(db, account.org_id, None, account_id)
        signals = portfolio_signals(db, summary)

    priced = [p for p in summary.positions if p.unrealized_pnl is not None]
    by_pnl = sorted(priced, key=lambda p: p.unrealized_pnl)
    movers = [
        {"symbol": p.symbol, "unrealized_pnl": round(p.unrealized_pnl, 2),
         "unrealized_pnl_pct": round(p.unrealized_pnl_pct * 100, 1) if p.unrealized_pnl_pct is not None else None,
         "day_change_pct": round(p.day_change_pct * 100, 2) if p.day_change_pct is not None else None}
        for p in (by_pnl[-3:][::-1] + by_pnl[:3])
    ]
    metrics = {
        "account_name": account.name,
        "positions_count": len(summary.positions),
        "invested_value": round(summary.invested_value, 2),
        "current_value": round(summary.current_value, 2),
        "unrealized_pnl": round(summary.unrealized_pnl, 2),
        "unrealized_pnl_pct": round(summary.unrealized_pnl_pct * 100, 2),
        "day_pnl": round(summary.day_pnl, 2),
        "as_of": summary.as_of.isoformat() if summary.as_of else None,
        "realized_year_label": realized["year_label"],
        "realized_total": realized["total"],
        "realized_short_term": realized["short_term"],
        "realized_long_term": realized["long_term"],
        "short_term_label": realized["short_term_label"],
        "long_term_label": realized["long_term_label"],
        "attention": signals["attention"][:5],
    }
    regime = signals["market_regime"]
    return {
        "portfolio_metrics": metrics,
        "top_contributors": movers,
        "regime_summary": f"{regime['state']} — {regime['detail']}" if regime else None,
        "current_step": "metrics_fetched",
    }


def _template_narrative(state: WeeklyReportState) -> str:
    m = state.get("portfolio_metrics")
    if not m:
        return "No report: the account wasn't found."
    if m["positions_count"] == 0:
        return f"{m['account_name']} has no open positions yet."

    sentences = [
        f"{m['account_name']}: {m['positions_count']} position(s) worth {m['current_value']:,.2f} "
        f"against {m['invested_value']:,.2f} invested ({m['unrealized_pnl']:+,.2f}, {m['unrealized_pnl_pct']:+.2f}%)"
        + (f" as of {m['as_of']}." if m["as_of"] else "."),
        f"Today's move: {m['day_pnl']:+,.2f}.",
    ]
    movers = state.get("top_contributors") or []
    gainers = [x for x in movers if x["unrealized_pnl"] > 0]
    losers = [x for x in movers if x["unrealized_pnl"] < 0]
    if gainers:
        sentences.append("Largest gains: " + ", ".join(f"{x['symbol']} {x['unrealized_pnl']:+,.2f}" for x in gainers[:3]) + ".")
    if losers:
        sentences.append("Largest losses: " + ", ".join(f"{x['symbol']} {x['unrealized_pnl']:+,.2f}" for x in losers[:3]) + ".")
    sentences.append(
        f"Realized in {m['realized_year_label']}: {m['realized_total']:+,.2f} "
        f"({m['short_term_label']} {m['realized_short_term']:+,.2f}, {m['long_term_label']} {m['realized_long_term']:+,.2f})."
    )
    if state.get("regime_summary"):
        sentences.append(f"Market: {state['regime_summary']}.")
    if m["attention"]:
        sentences.append("Worth a look: " + "; ".join(f"{a['symbol']} — {a['title'].lower()} ({a['detail']})" for a in m["attention"]) + ".")
    sentences.append("Descriptive only; no recommendations are made.")
    return " ".join(sentences)


def synthesize_narrative_node(state: WeeklyReportState) -> dict:
    fallback = _template_narrative(state)
    m = state.get("portfolio_metrics")
    if not m or m.get("positions_count", 0) == 0:
        return {"narrative": fallback, "current_step": "complete"}

    facts = {
        "account_name": m["account_name"],
        "positions_count": m["positions_count"],
        "invested_value": m["invested_value"],
        "current_value": m["current_value"],
        "unrealized_pnl": m["unrealized_pnl"],
        "unrealized_pnl_pct": m["unrealized_pnl_pct"],
        "day_pnl": m["day_pnl"],
        "as_of": m.get("as_of"),
        "realized": {
            "year_label": m["realized_year_label"],
            "total": m["realized_total"],
            "short_term": m["realized_short_term"],
            "long_term": m["realized_long_term"],
            "short_term_label": m["short_term_label"],
            "long_term_label": m["long_term_label"],
        },
        "top_movers": state.get("top_contributors") or [],
        "regime_summary": state.get("regime_summary"),
        "attention": m.get("attention") or [],
    }

    narrative = narrate(
        facts=facts,
        task=(
            "Write a clear 4-8 sentence weekly-style portfolio narrative. "
            "Cover current value vs invested, today's move, notable gainers/losers, "
            "realized P&L for the tax year, and market regime if present. "
            "Do not recommend any trades or actions."
        ),
        fallback=fallback,
        max_tokens=500,
    )
    return {"narrative": narrative, "current_step": "complete"}


def build_weekly_report_graph():
    builder = StateGraph(WeeklyReportState)
    builder.add_node("fetch_metrics", fetch_metrics_node)
    builder.add_node("synthesize_narrative", synthesize_narrative_node)
    builder.set_entry_point("fetch_metrics")
    builder.add_edge("fetch_metrics", "synthesize_narrative")
    builder.add_edge("synthesize_narrative", END)
    return builder.compile(checkpointer=InMemorySaver())


weekly_report_graph = build_weekly_report_graph()
