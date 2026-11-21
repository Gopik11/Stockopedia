"""Hidden Gems / Market Scanner Graph

Loads the latest complete HiddenGemScan and returns ranked results with explanations.
All outputs are descriptive only.
"""

from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver
from sqlalchemy import select

from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from .db import node_session
from .state import HiddenGemsState


def load_latest_scan_node(state: HiddenGemsState, config: RunnableConfig) -> dict:
    """Load the most recent complete scan and its top results."""
    ranked = []
    explanations = []

    with node_session(config) as db:
        latest_scan = db.scalars(
            select(HiddenGemScan)
            .where(HiddenGemScan.status == "complete")
            .order_by(HiddenGemScan.scan_date.desc())
            .limit(1)
        ).first()

        if latest_scan:
            gems = db.scalars(
                select(HiddenGem)
                .where(HiddenGem.scan_id == latest_scan.id)
                .order_by(HiddenGem.rank)
                .limit(20)
            ).all()

            for gem in gems:
                ranked.append({
                    "symbol": gem.ticker,
                    "name": gem.company_name,
                    "sector": gem.sector,
                    "score": round(gem.hidden_gem_score, 1),
                    "label": gem.label,
                    "rank": gem.rank,
                    "key_drivers": gem.key_drivers,
                })
                drivers = ", ".join(gem.key_drivers[:2]) if gem.key_drivers else "multiple factors"
                explanations.append(
                    f"{gem.ticker} (rank {gem.rank}, scan of {latest_scan.scan_date}): {gem.label}, score {gem.hidden_gem_score:.1f}/100. "
                    f"Key drivers: {drivers}. Statistical ranking only."
                )

    return {
        "ranked_results": ranked,
        "explanations": explanations,
        "scored_results": ranked,
        "current_step": "complete",
    }


def build_hidden_gems_graph():
    builder = StateGraph(HiddenGemsState)

    builder.add_node("load_latest_scan", load_latest_scan_node)

    builder.set_entry_point("load_latest_scan")
    builder.add_edge("load_latest_scan", END)

    checkpointer = InMemorySaver()
    return builder.compile(checkpointer=checkpointer)


hidden_gems_graph = build_hidden_gems_graph()
