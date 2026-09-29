"""Real company fundamentals (market cap, trailing P/E, dividend yield) for the
Model Portfolio Builder's cap-bucket/dividend/valuation screening — via
`yfinance`, not this codebase's usual bare-`httpx`-to-Yahoo pattern used in
`fetch_market_data.py`.

Yahoo locked its fundamentals endpoints behind cookie+crumb auth at some point
after `fetch_market_data.py` was written: confirmed live while building this,
both `query{1,2}.finance.yahoo.com/v10/finance/quoteSummary` and
`.../v7/finance/quote` now return a bare 401, and the `fc.yahoo.com`
cookie-priming step older scraping tools relied on now 404s. The OHLCV chart
endpoint `fetch_market_data.py` uses is unaffected — only fundamentals needed
a different approach. `yfinance` is a maintained OSS wrapper that absorbs
exactly this kind of Yahoo API churn (its own crumb/cookie handling gets fixed
upstream as Yahoo changes things), which is why it's used here instead of
re-implementing and re-breaking that dance by hand.

Confirmed live, also while building this: Yahoo's ESG/sustainability feed
(`yfinance.Ticker(...).sustainability`) returns an empty result for every
symbol tried, including AAPL — that data has been discontinued on the free
feed. That's why this app still has no ethical/ESG signal (see
`app.model_portfolio`'s design notes) — not an oversight, a confirmed real
data-availability gap. Real news headlines are available, though, via
`yfinance.Ticker(...).news` (see `app.live_data.fetch_news`) — a genuinely
different endpoint from the ones above, unaffected by the same cookie+crumb
lockdown. That's raw headlines only, not sentiment/impact scoring: Yahoo's
free feed doesn't return a sentiment score per article, so a sentiment
preference or signal still stays unsupported.

`dividend_yield_pct` is named with an explicit `_pct` suffix (already a
percentage number, e.g. `0.32` means 0.32%, not a `0.0032` fraction) —
`yfinance`'s `dividendYield` field's scale has changed across versions
before, so this is spelled out rather than left ambiguous, the same lesson as
this codebase's GARCH/EGARCH annualization bug.
"""

import yfinance as yf

from app.core.exceptions import ExternalServiceError
from app.market_data.cache import cache_get, cache_set

FUNDAMENTALS_CACHE_TTL_SECONDS = 21600  # 6h — fundamentals move slowly, but not never.


def get_fundamentals(symbol: str) -> dict:
    """`roe`/`roa`/`profit_margin` are fractions as Yahoo reports them (0.34
    means 34%); `debt_to_equity` is Yahoo's percentage-style figure (150.0
    means D/E of 1.5). Every field may be None — Yahoo omits what it doesn't
    have, and nothing here fills gaps in."""
    symbol = symbol.upper().strip()
    # v2: the ratio fields below were added later; a versioned key keeps an
    # old-shape cached entry from being read back without them.
    cache_key = f"fundamentals:v2:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    try:
        info = yf.Ticker(symbol).get_info()
    except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors, not one type
        raise ExternalServiceError(f"Failed to fetch fundamentals for {symbol}: {exc}") from exc

    result = {
        "symbol": symbol,
        "market_cap": info.get("marketCap"),
        "trailing_pe": info.get("trailingPE"),
        "dividend_yield_pct": info.get("dividendYield"),
        "price_to_book": info.get("priceToBook"),
        "trailing_eps": info.get("trailingEps"),
        "roe": info.get("returnOnEquity"),
        "roa": info.get("returnOnAssets"),
        "profit_margin": info.get("profitMargins"),
        "debt_to_equity": info.get("debtToEquity"),
        "peg_ratio": info.get("pegRatio") if info.get("pegRatio") is not None else info.get("trailingPegRatio"),
        "beta": info.get("beta"),
    }
    cache_set(cache_key, result, ttl_seconds=FUNDAMENTALS_CACHE_TTL_SECONDS)
    return result
