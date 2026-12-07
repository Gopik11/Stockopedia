"""FREE TEST DATA ONLY — Yahoo Finance's NSE (`.NS`) and BSE (`.BO`) feeds.

For local and staging testing of the India deployment before the licensed
NSE/BSE vendor is signed. Yahoo's data is not licensed for display to app
users, so `get_provider` refuses this provider when ENV=production.

Each listing is fetched from its own exchange: `NSE:RELIANCE` ->
`RELIANCE.NS`, `BSE:RELIANCE` -> `RELIANCE.BO` (separate price histories).

Known gap: Yahoo has full NSE history, but for many BSE scrips (RELIANCE,
INFY, HDFCBANK...) it returns only the latest session. Those listings show
up as short on Data Validation; the licensed vendor closes the gap.
"""

from app.live_data import fetch_market_data
from app.markets.calendars import CALENDARS
from app.markets.data.base import EodRow
from app.markets.listings import split_listing

YAHOO_SUFFIX = {"NSE": ".NS", "BSE": ".BO"}
INDEX_SYMBOLS = {
    "NIFTY50": "^NSEI",
    "SENSEX": "^BSESN",
    "NIFTYBANK": "^NSEBANK",
    "NIFTYMIDCAP": "^NSEMDCP50",
    "INDIAVIX": "^INDIAVIX",
    "NIFTYIT": "^CNXIT",
    "NIFTYFMCG": "^CNXFMCG",
    "NIFTYPHARMA": "^CNXPHARMA",
    "NIFTYAUTO": "^CNXAUTO",
    "NIFTYMETAL": "^CNXMETAL",
    "NIFTYENERGY": "^CNXENERGY",
    "NIFTYREALTY": "^CNXREALTY",
}


def to_yahoo_symbol(symbol: str) -> str:
    if symbol in INDEX_SYMBOLS:
        return INDEX_SYMBOLS[symbol]
    exchange, code = split_listing(symbol)
    # A bare Indian symbol is read as its NSE listing (the primary exchange).
    return f"{code}{YAHOO_SUFFIX[exchange or 'NSE']}"


class YahooIndiaEodProvider:
    name = "yahoo_india"
    test_only = True
    rate_limit_seconds = fetch_market_data.RATE_LIMIT_SECONDS

    def fetch_eod(self, symbol: str, range_: str = fetch_market_data.DEFAULT_RANGE) -> list[EodRow]:
        rows = fetch_market_data.fetch_ohlcv(to_yahoo_symbol(symbol), range_=range_)
        # Yahoo emits a flat zero-volume placeholder on some exchange holidays
        # (e.g. 2026-01-15); drop rows on days the exchange didn't trade.
        calendar = CALENDARS["XNSE"]
        # Stored under our symbol, not Yahoo's.
        return [{**row, "symbol": symbol} for row in rows if calendar.is_trading_day(row["date"])]
