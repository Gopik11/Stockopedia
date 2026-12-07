"""Real, current news headlines for a symbol, via `yfinance.Ticker(...).news`
— see `fetch_fundamentals.py`'s docstring for why this specific yfinance
endpoint is used and confirmed still open (unlike the cookie+crumb-locked
quoteSummary/quote endpoints).

Raw headlines only: title, publisher, link, and publish time, exactly as
Yahoo reports them — no sentiment score, no summarization, no impact
classification, since Yahoo's free feed doesn't provide one and this
codebase doesn't fabricate one. Used both for the Stock Detail page's
on-demand "News" panel and, via `app.alerts.notifier`, to raise a real
"info" alert the first time a headline appears for a symbol a user actually
holds.

Cached for a much shorter window than fundamentals (30 minutes, not 6 hours)
since news is time-sensitive in a way P/E ratios aren't.
"""

import yfinance as yf

from app.core.exceptions import ExternalServiceError
from app.market_data.cache import cache_get, cache_set
from app.markets.registry import get_market


def _vendor_symbol(symbol: str) -> str:
    symbol = symbol.upper().strip()
    if get_market().code == "IN":
        from app.markets.data.yahoo_india import to_yahoo_symbol

        return to_yahoo_symbol(symbol)
    return symbol


NEWS_CACHE_TTL_SECONDS = 1800  # 30m


def get_news(symbol: str, limit: int = 10) -> list[dict]:
    symbol = symbol.upper().strip()
    cache_key = f"news:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached[:limit]

    vendor = _vendor_symbol(symbol)
    try:
        raw_items = yf.Ticker(vendor).news
    except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors, not one type
        raise ExternalServiceError(f"Failed to fetch news for {symbol}: {exc}") from exc

    items: list[dict] = []
    for raw in raw_items or []:
        content = raw.get("content") or {}
        title = content.get("title")
        canonical_url = (content.get("canonicalUrl") or {}).get("url")
        if not title or not canonical_url:
            # A minority of entries are ads/videos with no real article behind
            # them — skip rather than show a headline that links nowhere.
            continue
        provider = content.get("provider") or {}
        items.append(
            {
                "id": raw.get("id") or canonical_url,
                "title": title,
                "summary": content.get("summary") or None,
                "publisher": provider.get("displayName"),
                "url": canonical_url,
                "published_at": content.get("pubDate"),
            }
        )

    cache_set(cache_key, items, ttl_seconds=NEWS_CACHE_TTL_SECONDS)
    return items[:limit]
