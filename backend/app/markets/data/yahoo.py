from app.live_data import fetch_market_data
from app.markets.data.base import EodRow


class YahooEodProvider:
    """Yahoo Finance's public chart API (see app.live_data.fetch_market_data).
    Looks `fetch_ohlcv` up at call time so existing tests that patch it keep
    working."""

    name = "yahoo"
    rate_limit_seconds = fetch_market_data.RATE_LIMIT_SECONDS

    def fetch_eod(self, symbol: str, range_: str = fetch_market_data.DEFAULT_RANGE) -> list[EodRow]:
        return fetch_market_data.fetch_ohlcv(symbol, range_=range_)
