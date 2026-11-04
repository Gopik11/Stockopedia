from fastapi import APIRouter

from app.markets.registry import get_market

router = APIRouter(tags=["market"])


@router.get("/market")
def get_market_profile() -> dict:
    """Public (no auth): the frontend loads this before sign-in to know its
    currency, locale, timezone, benchmark, brand, disclaimer and which
    features this deployment can offer at all."""
    return get_market().public_dict()
