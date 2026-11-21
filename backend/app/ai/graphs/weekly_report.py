"""Weekly Report Narrative Graph

Pulls the account's real numbers from existing services and turns them into
a grounded, non-advisory narrative:
- positions and values (app.portfolio.holdings),
- top contributors / detractors by unrealized P&L and today's move,
- realized P&L for the current tax year (app.tax.insights),
- market regime and attention list (app.portfolio.signals).
Every sentence states a computed number; nothing is assumed when data is
missing.
"""

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, StateGraph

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


def synthesize_narrative_node(state: WeeklyReportState) -> dict:
    m = state.get("portfolio_metrics")
    if not m:
        return {"narrative": "No report: the account wasn't found.", "current_step": "complete"}
    if m["positions_count"] == 0:
        return {"narrative": f"{m['account_name']} has no open positions yet.", "current_step": "complete"}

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
    return {"narrative": " ".join(sentences), "current_step": "complete"}


def build_weekly_report_graph():
    builder = StateGraph(WeeklyReportState)
    builder.add_node("fetch_metrics", fetch_metrics_node)
    builder.add_node("synthesize_narrative", synthesize_narrative_node)
    builder.set_entry_point("fetch_metrics")
    builder.add_edge("fetch_metrics", "synthesize_narrative")
    builder.add_edge("synthesize_narrative", END)
    return builder.compile(checkpointer=InMemorySaver())


weekly_report_graph = build_weekly_report_graph()
