"""Fetches real daily OHLCV data from Yahoo Finance's public chart API — no API
key required, unlike AlphaVantage. This is an unofficial, undocumented endpoint
Yahoo could change or rate-limit without notice; if it ever breaks, the fix is
contained entirely to this one file — everything downstream (`ingest_helpers.py`,
`ingest_runner.py`, `router.py`) consumes the same normalized row shape
regardless of provider, so swapping in an AlphaVantage client only means
rewriting `fetch_ohlcv`'s body, not any of its callers."""

import logging
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError
from app.live_data.tickers import is_continuously_traded

logger = logging.getLogger(__name__)

YAHOO_CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
DEFAULT_RANGE = "1y"
DEFAULT_INTERVAL = "1d"
REQUEST_TIMEOUT_SECONDS = 15.0
RATE_LIMIT_SECONDS = 0.5
USER_AGENT = "Mozilla/5.0 (compatible; StockNovaIngestion/1.0)"


def fetch_ohlcv(symbol: str, range_: str = DEFAULT_RANGE, interval: str = DEFAULT_INTERVAL) -> list[dict[str, Any]]:
    """Fetches daily OHLCV rows for `symbol` and normalizes them into
    `[{"symbol", "date" (a `date`), "open", "high", "low", "close", "volume"}, ...]`,
    oldest first.

    Weekends/holidays need no special handling on the way in for normal
    equities/ETFs — Yahoo's chart API only returns actual trading sessions in the
    first place — but the raw response can still contain a session with a `null`
    close (a genuine partial-data gap, not a non-trading day); those rows are
    dropped and logged rather than passed through with a fabricated value.

    Timezone normalization: each entry's timestamp is a UTC instant, but the
    correct *trading date* is the exchange's own local calendar day, not
    whatever day that UTC instant happens to fall on — this shifts by the
    exchange's own UTC offset (`meta.gmtoffset`, in seconds) before taking the
    date, so a 9:30am ET session lands on the right calendar day even when UTC
    would disagree near a date boundary.
    """
    url = YAHOO_CHART_URL.format(symbol=symbol)
    params = {"interval": interval, "range": range_}

    try:
        response = httpx.get(url, params=params, headers={"User-Agent": USER_AGENT}, timeout=REQUEST_TIMEOUT_SECONDS)
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        raise ExternalServiceError(f"Failed to fetch market data for {symbol}: {exc}") from exc
    except ValueError as exc:
        raise ExternalServiceError(f"Malformed response fetching market data for {symbol}: {exc}") from exc

    chart = payload.get("chart", {})
    error = chart.get("error")
    if error:
        raise ExternalServiceError(f"Yahoo Finance returned an error for {symbol}: {error}")

    results = chart.get("result") or []
    if not results:
        raise ExternalServiceError(f"No chart data returned for {symbol}")

    result = results[0]
    timestamps = result.get("timestamp") or []
    quote = (result.get("indicators", {}).get("quote") or [{}])[0]
    gmtoffset = result.get("meta", {}).get("gmtoffset", 0) or 0

    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    volumes = quote.get("volume") or []

    rows: list[dict[str, Any]] = []
    skipped = 0
    for i, ts in enumerate(timestamps):
        close = closes[i] if i < len(closes) else None
        if close is None:
            skipped += 1
            continue

        local_dt = datetime.fromtimestamp(ts + gmtoffset, tz=timezone.utc)
        trading_date = local_dt.date()

        rows.append(
            {
                "symbol": symbol,
                "date": trading_date,
                "open": opens[i] if i < len(opens) else None,
                "high": highs[i] if i < len(highs) else None,
                "low": lows[i] if i < len(lows) else None,
                "close": float(close),
                "volume": int(volumes[i]) if i < len(volumes) and volumes[i] is not None else None,
            }
        )

    if skipped:
        logger.warning("Skipped %d incomplete session(s) with no close price for %s", skipped, symbol)

    if not is_continuously_traded(symbol):
        # Defensive: Yahoo shouldn't return weekend sessions for a normal
        # equity/ETF, but this guards against it rather than trusting the
        # upstream provider's own filtering unconditionally.
        before = len(rows)
        rows = [row for row in rows if row["date"].weekday() < 5]
        if len(rows) != before:
            logger.warning("Filtered %d weekend row(s) for non-continuously-traded symbol %s", before - len(rows), symbol)

    rows.sort(key=lambda row: row["date"])
    return rows


def fetch_all(
    symbols: list[str], range_: str = DEFAULT_RANGE, rate_limit_seconds: float = RATE_LIMIT_SECONDS
) -> dict[str, list[dict[str, Any]]]:
    """Fetches every symbol in `symbols`, sleeping `rate_limit_seconds` between
    requests — simple, sufficient etiquette for a handful of symbols against an
    unauthenticated public endpoint. A failure on one symbol is logged and
    yields an empty list for that symbol rather than aborting the whole batch."""
    results: dict[str, list[dict[str, Any]]] = {}
    for i, symbol in enumerate(symbols):
        if i > 0:
            time.sleep(rate_limit_seconds)
        try:
            results[symbol] = fetch_ohlcv(symbol, range_=range_)
        except ExternalServiceError:
            logger.exception("Failed to fetch market data for %s", symbol)
            results[symbol] = []
    return results
