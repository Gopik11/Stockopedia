"""Basic tests for LangGraph analysis workflows."""

from app.ai.graphs.holdings_analysis import holdings_analysis_graph
from app.ai.graphs.hidden_gems import hidden_gems_graph
from app.ai.graphs.weekly_report import weekly_report_graph


def test_holdings_analysis_graph_invokes():
    result = holdings_analysis_graph.invoke(
        {
            "symbol": "AAPL",
            "current_step": "start",
            "messages": [],
            "technical_signals": [],
            "badges": [],
        }
    )
    assert result.get("current_step") == "complete"
    assert "plain_english_summary" in result
    assert isinstance(result.get("badges"), list)


def test_hidden_gems_graph_invokes():
    result = hidden_gems_graph.invoke(
        {
            "current_step": "start",
            "messages": [],
            "candidates": [],
            "scored_results": [],
            "explanations": [],
        }
    )
    assert result.get("current_step") == "complete"
    assert isinstance(result.get("ranked_results"), list)
    assert isinstance(result.get("explanations"), list)


def test_weekly_report_graph_invokes():
    result = weekly_report_graph.invoke(
        {
            "account_id": 1,
            "current_step": "start",
            "messages": [],
        }
    )
    assert result.get("current_step") == "complete"
    assert "narrative" in result
