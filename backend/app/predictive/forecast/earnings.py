"""Next earnings date per symbol, for the live-score earnings blackout only.

There is no point-in-time earnings history, so earnings never enter training;
a live score whose horizon contains the next earnings date is stored with
in_score=False instead of being ranked. Unknown dates (no calendar, fetch
failure) return None, which the scorer flags but does not suppress.
"""

from datetime import date, datetime

import numpy as np
import yfinance as yf

from app.market_data.cache import cache_get, cache_set

CACHE_TTL_SECONDS = 7 * 24 * 3600
_NONE = "none"


def next_earnings_date(symbol: str, today: date) -> date | None:
    cache_key = f"forecast:earnings:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        found = None if cached == _NONE else date.fromisoformat(cached)
        if found is None or found >= today:
            return found
    try:
        calendar = yf.Ticker(symbol).calendar or {}
    except Exception:  # yfinance raises a mix of requests/JSON/internal errors
        return None
    raw = calendar.get("Earnings Date") if isinstance(calendar, dict) else None
    candidates = raw if isinstance(raw, (list, tuple)) else [raw] if raw else []
    upcoming = sorted(
        d.date() if isinstance(d, datetime) else d
        for d in candidates
        if isinstance(d, (date, datetime)) and (d.date() if isinstance(d, datetime) else d) >= today
    )
    found = upcoming[0] if upcoming else None
    cache_set(cache_key, found.isoformat() if found else _NONE, ttl_seconds=CACHE_TTL_SECONDS)
    return found


def earnings_inside_horizon(earnings: date | None, as_of: date, horizon: int) -> bool:
    """True when the earnings date falls after `as_of` and within `horizon`
    trading days (weekdays) of it."""
    if earnings is None or earnings <= as_of:
        return False
    horizon_end = np.busday_offset(np.datetime64(as_of), horizon, roll="forward").astype(date)
    return earnings <= horizon_end
