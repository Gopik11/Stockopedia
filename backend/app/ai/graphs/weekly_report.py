"""Weekly Report Narrative Graph

Pulls real portfolio metrics and synthesizes a grounded, non-advisory narrative.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver

from .state import WeeklyReportState


def fetch_metrics_node(state: WeeklyReportState) -> dict:
    """Placeholder: integrate with portfolio, performance, and tax services."""
    # TODO: call existing portfolio summary, performance attribution, tax realized P&L
    return {
        "portfolio_metrics": {
            "total_value": 0.0,
            "note": "Wire to real portfolio metrics",
        },
        "top_contributors": [],
        "current_step": "metrics_fetched",
    }


def synthesize_narrative_node(state: WeeklyReportState) -> dict:
    """Generate grounded narrative from metrics."""
    metrics = state.get("portfolio_metrics") or {}
    narrative = (
        "Weekly portfolio review (descriptive only). "
        f"Metrics available: {list(metrics.keys())}. "
        "No recommendations are provided."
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
