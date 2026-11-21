from fastapi import APIRouter

from app.core.config import settings
from app.markets.registry import get_market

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
