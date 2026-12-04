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
    what this server will actually serve."""
    return {
        **get_market().public_dict(),
        "capabilities": {
            "langgraph": settings.ENABLE_LANGGRAPH_GRAPHS,
            "recommendations": settings.ENABLE_RECOMMENDATIONS,
        },
    }


@router.get("/market/snapshot")
def get_market_snapshot() -> dict:
    """Latest EOD snapshot (indices, sector themes, liquid movers) for the
    Market Overview heatmap. Uses the deployment's EOD provider. Public so
    the overview can render before sign-in; results are cached briefly by
    the provider's own rate limiting."""
    return build_snapshot()
