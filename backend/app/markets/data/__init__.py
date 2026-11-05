from collections.abc import Callable

from app.core.exceptions import ExternalServiceError
from app.markets.data.base import EodProvider, EodRow
from app.markets.data.yahoo import YahooEodProvider
from app.markets.registry import get_market

# Provider key (MarketProfile.eod_provider) -> factory. India's licensed
# vendor adapter and the staging CSV loader register here when they land.
PROVIDERS: dict[str, Callable[[], EodProvider]] = {"yahoo": YahooEodProvider}


def get_provider() -> EodProvider:
    """The EOD provider for this deployment's market."""
    key = get_market().eod_provider
    factory = PROVIDERS.get(key)
    if factory is None:
        raise ExternalServiceError(
            f"No end-of-day data provider '{key}' is installed for market {get_market().code} yet"
        )
    return factory()


__all__ = ["EodProvider", "EodRow", "PROVIDERS", "YahooEodProvider", "get_provider"]
