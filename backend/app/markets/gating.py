"""Market-level gating: what a whole deployment may offer, whatever the plan.

A plan decides what an org bought; the market decides what this deployment
can legally or practically offer at all (see the flags in
app.markets.registry). On India, `research` stays off until a SEBI path
exists, so its APIs refuse even an Enterprise org and its background jobs
never start.
"""

import logging

from app.core.exceptions import ForbiddenError
from app.markets.registry import get_market

logger = logging.getLogger(__name__)


def market_allows(feature: str) -> bool:
    return bool(get_market().features.get(feature, False))


def require_market_feature(feature: str):
    """FastAPI dependency: 403 when this deployment's market has `feature`
    off. Put it on the router (or route) next to any plan check — both must
    pass."""

    def dependency() -> None:
        if not market_allows(feature):
            market = get_market()
            raise ForbiddenError(f"This feature is not available on {market.brand_name} ({market.name})")

    return dependency


def market_disabled_reason(feature: str, job_name: str) -> str | None:
    """None if the job may run; otherwise logs and returns why it won't."""
    if market_allows(feature):
        return None
    reason = f"{job_name} disabled: '{feature}' is off for market {get_market().code}"
    logger.info(reason, extra={"job": job_name, "market": get_market().code, "feature": feature})
    return reason
