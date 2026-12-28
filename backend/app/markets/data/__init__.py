import logging
from collections.abc import Callable

from app.core.config import settings
from app.core.exceptions import ExternalServiceError
from app.markets.data.base import EodProvider, EodRow
from app.markets.data.yahoo import YahooEodProvider
from app.markets.data.yahoo_india import YahooIndiaEodProvider
from app.markets.data.synthetic_provider import SyntheticEodProvider
from app.markets.registry import get_market

logger = logging.getLogger(__name__)

# Provider key -> factory. A market's default is MarketProfile.eod_provider;
# settings.EOD_PROVIDER overrides it (e.g. `yahoo_india` to test India with
# free data). India's licensed vendor adapter registers here when signed.
PROVIDERS: dict[str, Callable[[], EodProvider]] = {
    "yahoo": YahooEodProvider,
    "yahoo_india": YahooIndiaEodProvider,
    "synthetic": SyntheticEodProvider,
}


def get_provider() -> EodProvider:
    """The EOD provider for this deployment: the EOD_PROVIDER override if set,
    otherwise the market's default."""
    market = get_market()
    key = (settings.EOD_PROVIDER or market.eod_provider).strip().lower()
    factory = PROVIDERS.get(key)
    if factory is None:
        raise ExternalServiceError(f"No end-of-day data provider '{key}' is installed for market {market.code} yet")
    provider = factory()
    if key == "synthetic" and not settings.SYNTHETIC_DATA_ENABLED:
        raise ExternalServiceError("Synthetic data is disabled; set SYNTHETIC_DATA_ENABLED=true only in an isolated development environment")
    if getattr(provider, "test_only", False):
        if settings.ENV == "production":
            # Free sources aren't licensed for showing data to app users.
            raise ExternalServiceError(f"EOD provider '{key}' is for testing only and is disabled in production")
        logger.warning("Using test-only EOD provider '%s' (not licensed for production)", key)
    return provider


__all__ = ["EodProvider", "EodRow", "PROVIDERS", "YahooEodProvider", "YahooIndiaEodProvider", "SyntheticEodProvider", "get_provider"]
