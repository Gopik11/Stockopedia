"""Exchange listings and each market's default ticker universe.

India lists most companies on both NSE and BSE, and the two prices differ
slightly, so each listing is its own instrument with its own price history:
`NSE:RELIANCE` and `BSE:RELIANCE`, the same security, linked by their shared
ISIN once one is known. US symbols stay bare (`AAPL`), exactly as before.
Indexes are bare too (`NIFTY50`, the market's benchmark symbol).
"""

from app.live_data.tickers import TICKER_UNIVERSE
from app.markets.registry import get_market

INDIA_EXCHANGES = ("NSE", "BSE")

# Large, liquid NIFTY 50 names across sectors (energy, IT, banks, FMCG,
# telecom, infrastructure, autos), plus BSE listings of three of the same
# companies so the two exchanges' prices can be compared side by side, and
# the benchmark. The BSE examples are ones the free test feed (Yahoo `.BO`)
# carries full history for; it returns only the latest session for many BSE
# scrips (e.g. RELIANCE.BO), which Data Validation then flags.
INDIA_UNIVERSE: list[str] = [
    "NIFTY50",
    "NSE:RELIANCE", "NSE:TCS", "NSE:INFY", "NSE:HDFCBANK", "NSE:ICICIBANK", "NSE:SBIN",
    "NSE:HINDUNILVR", "NSE:ITC", "NSE:BHARTIARTL", "NSE:LT", "NSE:MARUTI",
    "BSE:TCS", "BSE:BHARTIARTL", "BSE:MARUTI",
]


def split_listing(symbol: str) -> tuple[str | None, str]:
    """`"NSE:RELIANCE"` -> `("NSE", "RELIANCE")`; a bare symbol -> `(None, symbol)`."""
    prefix, sep, code = symbol.partition(":")
    if sep and prefix.upper() in INDIA_EXCHANGES and code:
        return prefix.upper(), code
    return None, symbol


def default_universe() -> list[str]:
    """The symbols ingestion and Data Validation cover by default (each org's
    own holdings are added on top)."""
    return list(INDIA_UNIVERSE) if get_market().code == "IN" else list(TICKER_UNIVERSE)
