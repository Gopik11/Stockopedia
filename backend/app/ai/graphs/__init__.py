"""LangGraph analysis graphs for StockNova.

- holdings_analysis: deterministic multi-factor explanation of one holding
- focus_analysis: high-quality grounded narrative (LLM + strong fallback)
- weekly_report: portfolio-level weekly narrative
- hidden_gems: multi-factor scanner (Lab)
"""

from .focus_analysis import focus_analysis_graph
from .hidden_gems import hidden_gems_graph
from .holdings_analysis import holdings_analysis_graph
from .weekly_report import weekly_report_graph

__all__ = [
    "focus_analysis_graph",
    "holdings_analysis_graph",
    "weekly_report_graph",
    "hidden_gems_graph",
]
