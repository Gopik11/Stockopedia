"""Weekly Report Narrative Graph

Pulls real portfolio metrics and synthesizes a grounded, non-advisory narrative.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver

from .state import WeeklyReportState


def fetch_metrics_node(state: WeeklyReportState) -> dict:
    """Fetch portfolio metrics. Wire to portfolio summary / performance services."""
    account_id = state.get("account_id")
    # TODO: Query positions summary, performance attribution, realized P&L for account_id
    # from app.portfolio... and app.performance...
    metrics = {
        "account_id": account_id,
        "total_value": 0.0,
        "note": "Full metrics integration pending — using structured placeholder",
        "positions_count": 0,
    }
    return {
        "portfolio_metrics": metrics,
        "top_contributors": [],
        "regime_summary": "Neutral",
        "current_step": "metrics_fetched",
    }


def synthesize_narrative_node(state: WeeklyReportState) -> dict:
    """Generate grounded narrative from metrics."""
    metrics = state.get("portfolio_metrics") or {}
    regime = state.get("regime_summary", "Neutral")
    narrative = (
        f"Weekly portfolio review for account {metrics.get('account_id', 'N/A')} (descriptive only). "
        f"Current regime assessment: {regime}. "
        f"Available metrics: {', '.join(metrics.keys())}. "
        "No recommendations are provided. Full performance and tax details should be reviewed in the main reports."
    )
    return {
        "narrative": narrative,
        "current_step": "complete",
    }


def build_weekly_report_graph():
    builder = StateGraph(WeeklyReportState)

    builder.add_node("fetch_metrics", fetch_metrics_node)
    builder.add_node("synthesize_narrative", synthesize_narrative_node)

    builder.set_entry_point("fetch_metrics")
    builder.add_edge("fetch_metrics", "synthesize_narrative")
    builder.add_edge("synthesize_narrative", END)

    checkpointer = InMemorySaver()
    return builder.compile(checkpointer=checkpointer)


weekly_report_graph = build_weekly_report_graph()
