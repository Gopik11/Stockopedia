from typing import Annotated, Any, Optional
from typing_extensions import TypedDict
from langgraph.graph.message import add_messages
from operator import add


class HoldingsAnalysisState(TypedDict):
    """State for per-holding or portfolio signal analysis."""
    messages: Annotated[list, add_messages]
    symbol: str
    account_id: Optional[int]
    price_history_summary: Optional[dict]
    technical_signals: Annotated[list, add]
    volatility_band: Optional[str]
    valuation_context: Optional[str]
    regime: Optional[str]
    regime_details: Optional[dict]
    sentiment_note: Optional[str]
    plain_english_summary: Optional[str]
    badges: Annotated[list, add]
    error: Optional[str]
    current_step: str


class FocusAnalysisState(TypedDict):
    """State for high-quality Focus Analysis (symbol-level multi-factor narrative)."""
    messages: Annotated[list, add_messages]
    symbol: str
    account_id: Optional[int]
    price_history_summary: Optional[dict]
    technical_signals: Annotated[list, add]
    volatility_band: Optional[str]
    valuation_context: Optional[str]
    regime: Optional[str]
    regime_details: Optional[dict]
    sentiment_note: Optional[str]
    portfolio_context: Optional[dict]
    structured_facts: Optional[dict]
    draft_narrative: Optional[str]
    final_narrative: Optional[str]
    badges: Annotated[list, add]
    confidence: Optional[float]
    limitations: Annotated[list, add]
    error: Optional[str]
    current_step: str


class HiddenGemsState(TypedDict):
    """State for multi-factor hidden gems / market scanner."""
    messages: Annotated[list, add_messages]
    universe_filters: Optional[dict]
    candidates: Annotated[list, add]
    scored_results: Annotated[list, add]
    ranked_results: Optional[list]
    explanations: Annotated[list, add]
    error: Optional[str]
    current_step: str


class WeeklyReportState(TypedDict):
    """State for weekly report narrative generation."""
    messages: Annotated[list, add_messages]
    account_id: int
    portfolio_metrics: Optional[dict]
    top_contributors: Optional[list]
    regime_summary: Optional[str]
    narrative: Optional[str]
    error: Optional[str]
    current_step: str
