"""The Phase 0 default ticker universe — the set of symbols the ingestion CLI and
the `/live_data` API operate on unless a caller explicitly passes a different
list. Add or remove symbols here to extend the universe; nothing else needs to
change, since every ingestion/validation function in this package takes
`symbols` as a parameter rather than hardcoding this list internally."""

TICKER_UNIVERSE: list[str] = ["AAPL", "MSFT", "TSLA", "SPY", "QQQ", "NVDA", "BTC-USD"]

# Yahoo Finance (this package's data source) has no notion of "weekend" for
# always-on markets — crypto trades every calendar day, not just business days.
# Symbols matched here are validated against calendar-day continuity instead of
# business-day continuity (see `ingest_helpers.compute_missing_days`), and are
# not filtered to weekdays when fetched (see `fetch_market_data.fetch_ohlcv`).
CONTINUOUSLY_TRADED_SUFFIXES: tuple[str, ...] = ("-USD",)


def is_continuously_traded(symbol: str) -> bool:
    return symbol.upper().endswith(CONTINUOUSLY_TRADED_SUFFIXES)
