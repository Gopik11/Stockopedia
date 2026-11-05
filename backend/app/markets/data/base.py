"""The end-of-day (EOD) price source behind the core holdings ingest path.

Each market picks one provider (MarketProfile.eod_provider): Yahoo for the US
today, a licensed NSE/BSE vendor (or a CSV loader for staging) for India.
Everything downstream (`live_data.ingest_helpers.build_ingest_csv`, price
history ingestion) consumes the same normalized row shape whatever the
provider, so adding a market means adding one adapter, not touching callers.

US-only research pipelines (stock signals, hidden gems, forecasts) still call
Yahoo directly: they're market-gated off wherever Yahoo isn't the provider.
"""

from typing import Any, Protocol

# One row per trading session, oldest first:
#   {"symbol": str, "date": datetime.date, "open": float, "high": float,
#    "low": float, "close": float, "volume": int | None}
EodRow = dict[str, Any]


class EodProvider(Protocol):
    name: str
    # Minimum pause between per-symbol requests in a batch, to respect the
    # source's rate limits.
    rate_limit_seconds: float

    def fetch_eod(self, symbol: str, range_: str = "1y") -> list[EodRow]:
        """Daily rows for `symbol` covering `range_` ("1mo", "6mo", "1y", "5y",
        "max"). Raises ExternalServiceError on a failed fetch; returns [] when
        the source has no data for the symbol."""
        ...
