"""The Phase 0 default ticker universe — the set of symbols the ingestion CLI and
the `/live_data` API operate on unless a caller explicitly passes a different
list. Add or remove symbols here to extend the universe; nothing else needs to
change, since every ingestion/validation function in this package takes
`symbols` as a parameter rather than hardcoding this list internally.

Deliberately spans four of the five sectors `live_data.sector_classification`
already knows how to classify (two real, well-known symbols each), plus the
original tech/index/crypto set — so an ordinary "Run Ingestion" click (not
just the separate 50-stock `seed_portfolio.py` script) produces a genuinely
multi-sector universe real enough for sector-filtered features (Model
Portfolio Builder's screening, correlation/diversification checks) to have
more than one sector to actually work with. `TSLA` is deliberately left
unclassified rather than force-fit into an existing bucket — this taxonomy
has no real "automotive" sector, and there's no honest place to put it.
"""

TICKER_UNIVERSE: list[str] = [
    "AAPL", "MSFT", "TSLA", "SPY", "QQQ", "NVDA", "BTC-USD",  # original set
    "JPM", "V",  # Financials
    "CAT", "BA",  # Industrials/Manufacturing
    "PG", "KO",  # Consumer Staples/FMCG
    "ETSY", "CHWY",  # Smaller-Cap
]

# Yahoo Finance (this package's data source) has no notion of "weekend" for
# always-on markets — crypto trades every calendar day, not just business days.
# Symbols matched here are validated against calendar-day continuity instead of
# business-day continuity (see `ingest_helpers.compute_missing_days`), and are
# not filtered to weekdays when fetched (see `fetch_market_data.fetch_ohlcv`).
CONTINUOUSLY_TRADED_SUFFIXES: tuple[str, ...] = ("-USD",)


def is_continuously_traded(symbol: str) -> bool:
    return symbol.upper().endswith(CONTINUOUSLY_TRADED_SUFFIXES)
