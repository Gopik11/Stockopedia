from fastapi import APIRouter

from app.core.config import settings
from app.markets.registry import get_market
from app.markets.snapshot import build_snapshot

router = APIRouter(tags=["market"])


@router.get("/market")
def get_market_profile() -> dict:
    """Public (no auth): the frontend loads this before sign-in to know its
    currency, locale, timezone, benchmark, brand, disclaimer and which
    features this deployment can offer at all. `capabilities` are the
    deployment's own opt-in switches (not market facts), so the UI only shows
    what this server will actually serve.

    Capabilities are AND-gated with the market profile: a mis-set
    ENABLE_RECOMMENDATIONS=true on India must not advertise Buy/Hold/Sell or
    research-style graphs when `features.research` is off (SEBI)."""
    market = get_market()
    research_allowed = bool(market.features.get("research", False))
    return {
        **market.public_dict(),
        "simulated_data": (settings.EOD_PROVIDER or "").strip().lower() == "synthetic",
        "data_source": "SYNTHETIC" if (settings.EOD_PROVIDER or "").strip().lower() == "synthetic" else "CONFIGURED_PROVIDER",
        "capabilities": {
            # Graphs that imply analysis/advice stay off with research.
            "langgraph": bool(settings.ENABLE_LANGGRAPH_GRAPHS) and research_allowed,
            "recommendations": bool(settings.ENABLE_RECOMMENDATIONS) and research_allowed,
        },
    }


@router.get("/market/snapshot")
def get_market_snapshot() -> dict:
    """Latest EOD snapshot (indices, sector themes, liquid movers) for the
    Market Overview heatmap. Uses the deployment's EOD provider. Public so
    the overview can render before sign-in; results are cached briefly by
    the provider's own rate limiting."""
    return build_snapshot()
