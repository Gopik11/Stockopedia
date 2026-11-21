"""Hidden Gems / Market Scanner Graph

Multi-node flow for transparent multi-factor screening:
- Universe filter (liquidity, sector)
- Multi-factor scoring
- Risk filter
- Ranked results with plain-English explanations

Results are descriptive and ranked by documented criteria only.

Integration notes:
- Reuse app.hidden_gems.scoring.score_universe and GemInputs / GemScore.
- Prefer latest stored scan results when available; otherwise run lightweight scoring.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver

from .state import HiddenGemsState


def universe_filter_node(state: HiddenGemsState) -> dict:
    """Apply liquidity / sector / market-cap filters."""
    # TODO: Load from hidden_gems.universe or latest scan candidates
    return {
        "candidates": [
            {"symbol": "EXAMPLE1", "sector": "IT", "liquidity_ok": True},
            {"symbol": "EXAMPLE2", "sector": "Banking", "liquidity_ok": True},
        ],
        "current_step": "universe_filtered",
    }


def score_node(state: HiddenGemsState) -> dict:
    """Multi-factor scoring via hidden_gems.scoring."""
    # TODO: Convert candidates to GemInputs and call score_universe
    # from app.hidden_gems.scoring import GemInputs, score_universe
    scored = []
    for c in state.get("candidates", []):
        scored.append({
            **c,
            "score": 72.5,
            "factors": {"relative_strength": 0.65, "volume_expansion": True},
            "note": "Ready for GemScore integration",
        })
    return {
        "scored_results": scored,
        "current_step": "scored",
    }


def rank_and_explain_node(state: HiddenGemsState) -> dict:
    """Rank results and generate explanations."""
    ranked = sorted(
        state.get("scored_results", []),
        key=lambda x: x.get("score", 0),
        reverse=True,
    )
    explanations = [
        f"{r['symbol']}: Score {r.get('score')} based on relative strength and volume factors. "
        "This is a statistical ranking only."
        for r in ranked
    ]
    return {
        "ranked_results": ranked,
        "explanations": explanations,
        "current_step": "complete",
    }


def build_hidden_gems_graph():
    builder = StateGraph(HiddenGemsState)

    builder.add_node("universe_filter", universe_filter_node)
    builder.add_node("score", score_node)
    builder.add_node("rank_and_explain", rank_and_explain_node)

    builder.set_entry_point("universe_filter")
    builder.add_edge("universe_filter", "score")
    builder.add_edge("score", "rank_and_explain")
    builder.add_edge("rank_and_explain", END)

    checkpointer = InMemorySaver()
    return builder.compile(checkpointer=checkpointer)


hidden_gems_graph = build_hidden_gems_graph()
