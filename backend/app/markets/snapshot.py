"""Latest EOD snapshot for the Market Overview heatmap.

Fetches a short recent window from the deployment's EOD provider and computes
day-over-day percent change. Used by the public (or lightly authenticated)
market overview so the India and US heatmaps show real latest closes instead
of hard-coded illustrative numbers.
"""

from __future__ import annotations

from typing import Any

from app.markets.data import get_provider
from app.markets.registry import get_market

# Symbols the heatmap always shows. Indices use the provider's index tickers;
# sector/mover lists are the common liquid names for each market.
_INDIA_INDICES = [
    ("NIFTY50", "NIFTY 50"),
    ("SENSEX", "Sensex"),
    ("NIFTYBANK", "Bank Nifty"),
    ("NIFTYMIDCAP", "Nifty Midcap 100"),
    ("INDIAVIX", "India VIX"),
]
_INDIA_SECTORS = [
    ("NIFTYIT", "IT"),
    ("NIFTYBANK", "Bank"),
    ("NIFTYFMCG", "FMCG"),
    ("NIFTYPHARMA", "Pharma"),
    ("NIFTYAUTO", "Auto"),
    ("NIFTYMETAL", "Metal"),
    ("NIFTYENERGY", "Energy"),
    ("NIFTYREALTY", "Realty"),
]
# Canonical India listings (exchange-qualified). Bare tickers break stock
# detail + fundamentals because Yahoo and the price store use NSE:/BSE:.
_INDIA_MOVERS = [
    "NSE:RELIANCE", "NSE:TCS", "NSE:HDFCBANK", "NSE:INFY", "NSE:ICICIBANK", "NSE:SBIN",
    "NSE:BHARTIARTL", "NSE:ITC", "NSE:LT", "NSE:KOTAKBANK", "NSE:HINDUNILVR",
    "NSE:AXISBANK", "NSE:BAJFINANCE", "NSE:MARUTI", "NSE:TATAMOTORS",
    "NSE:ASIANPAINT", "NSE:SUNPHARMA", "NSE:TITAN", "NSE:WIPRO", "NSE:ULTRACEMCO",
    # Liquid India ETFs (Yahoo EOD; mutual-fund NAVs are a separate Phase-2 product)
    "NSE:NIFTYBEES", "NSE:BANKBEES", "NSE:GOLDBEES", "NSE:ITBEES",
]

# Yahoo Finance chart API uses caret symbols for major indices.
_US_INDICES = [
    ("^GSPC", "S&P 500"),
    ("^NDX", "Nasdaq 100"),
    ("^DJI", "Dow Jones"),
    ("^RUT", "Russell 2000"),
    ("^VIX", "VIX"),
]
_US_SECTORS = [
    ("XLK", "Technology"),
    ("XLF", "Financials"),
    ("XLV", "Health Care"),
    ("XLE", "Energy"),
    ("XLY", "Consumer Disc."),
    ("XLP", "Consumer Staples"),
    ("XLI", "Industrials"),
    ("XLB", "Materials"),
]
_US_MOVERS = [
    "NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "JPM", "UNH",
    "SPY", "QQQ", "IWM", "DIA", "VTI", "VOO",
]


def _pct_change(rows: list[dict[str, Any]]) -> float | None:
    if len(rows) < 2:
        return None
    prev, last = rows[-2]["close"], rows[-1]["close"]
    if not prev or not last:
        return None
    return (last / prev - 1) * 100


def _latest_level(rows: list[dict[str, Any]]) -> float | None:
    if not rows:
        return None
    return float(rows[-1]["close"])


def _latest_date(rows: list[dict[str, Any]]) -> str | None:
    """Best-effort session date from the provider row (ISO date string)."""
    if not rows:
        return None
    last = rows[-1]
    for key in ("date", "as_of", "session", "timestamp"):
        val = last.get(key)
        if val is None:
            continue
        text = str(val)
        # Prefer YYYY-MM-DD prefix when a full timestamp is present.
        if len(text) >= 10 and text[4] == "-" and text[7] == "-":
            return text[:10]
        return text
    return None


def build_snapshot() -> dict[str, Any]:
    market = get_market()
    is_india = market.code == "IN"
    provider = get_provider()

    if is_india:
        index_defs, sector_defs, mover_syms = _INDIA_INDICES, _INDIA_SECTORS, _INDIA_MOVERS
    else:
        index_defs, sector_defs, mover_syms = _US_INDICES, _US_SECTORS, _US_MOVERS

    as_of_dates: list[str] = []

    indices = []
    for symbol, name in index_defs:
        try:
            rows = provider.fetch_eod(symbol, range_="5d")
            d = _latest_date(rows)
            if d:
                as_of_dates.append(d)
            indices.append(
                {
                    "symbol": symbol,
                    "name": name,
                    "level": _latest_level(rows),
                    "change": _pct_change(rows),
                    "as_of": d,
                }
            )
        except Exception:
            indices.append({"symbol": symbol, "name": name, "level": None, "change": None, "as_of": None})

    sectors = []
    for symbol, name in sector_defs:
        try:
            rows = provider.fetch_eod(symbol, range_="5d")
            chg = _pct_change(rows)
            d = _latest_date(rows)
            if d:
                as_of_dates.append(d)
            sectors.append({"symbol": symbol, "name": name, "changePct": chg or 0.0, "sector": name, "as_of": d})
        except Exception:
            sectors.append({"symbol": symbol, "name": name, "changePct": 0.0, "sector": name, "as_of": None})

    movers = []
    for symbol in mover_syms:
        try:
            rows = provider.fetch_eod(symbol, range_="5d")
            chg = _pct_change(rows)
            d = _latest_date(rows)
            if d:
                as_of_dates.append(d)
            movers.append({"symbol": symbol, "name": symbol, "changePct": chg or 0.0, "as_of": d})
        except Exception:
            movers.append({"symbol": symbol, "name": symbol, "changePct": 0.0, "as_of": None})

    # Prefer the most recent concrete session date; fall back to a clear label.
    as_of = max(as_of_dates) if as_of_dates else "latest EOD"

    return {
        "market": market.code,
        "indices": indices,
        "sectors": sectors,
        "movers": movers,
        "as_of": as_of,
        "source": provider.name,
        "delay": "EOD — not live intraday",
    }
