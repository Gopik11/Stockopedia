"""Stage 1: the scan universe, from Yahoo's bulk equity screener.

~16 requests of 250 quotes cover every US-listed equity above the market-cap
floor, instead of one request per listed symbol (~13k raw listings, most of
them ETFs, warrants, units and illiquid micro-caps). A screener failure aborts
the scan rather than silently scoring a partial universe.
"""

import logging
import re
from dataclasses import dataclass

import yfinance as yf
from yfinance import EquityQuery

from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)

PAGE_SIZE = 250
MAX_PAGES = 60  # hard stop well above the ~16 pages the floor produces

# Yahoo exchange codes -> the exchange names shown to users.
EXCHANGES = {
    "NMS": "NASDAQ",
    "NGM": "NASDAQ",
    "NCM": "NASDAQ",
    "NYQ": "NYSE",
    "ASE": "NYSE American",
}

# Listed securities that aren't common stock of an operating company. ADRs
# ("American Depositary Shares") are deliberately not matched.
_NON_COMMON = re.compile(
    r"\b(warrants?|units?|rights?|preferred|pref\.?|notes? due|debentures?|depositary shares?,? each)\b",
    re.IGNORECASE,
)


@dataclass
class Candidate:
    symbol: str
    name: str
    exchange: str
    market_cap: float
    price: float
    avg_volume: float
    ma50: float | None
    ma200: float | None
    change_52w_pct: float | None


def _query(min_market_cap: float) -> EquityQuery:
    return EquityQuery(
        "and",
        [
            EquityQuery("eq", ["region", "us"]),
            EquityQuery("is-in", ["exchange", *EXCHANGES]),
            EquityQuery("gt", ["intradaymarketcap", min_market_cap]),
        ],
    )


def _to_candidate(quote: dict, min_price: float, min_dollar_volume: float) -> Candidate | None:
    if quote.get("quoteType") != "EQUITY":
        return None
    symbol = quote.get("symbol")
    name = quote.get("longName") or quote.get("shortName") or symbol
    exchange = EXCHANGES.get(quote.get("exchange", ""))
    price = quote.get("regularMarketPrice")
    avg_volume = quote.get("averageDailyVolume3Month")
    market_cap = quote.get("marketCap")
    if not symbol or exchange is None or not price or not avg_volume or not market_cap:
        return None
    if _NON_COMMON.search(name):
        return None
    if price < min_price or price * avg_volume < min_dollar_volume:
        return None
    return Candidate(
        symbol=symbol,
        name=name,
        exchange=exchange,
        market_cap=float(market_cap),
        price=float(price),
        avg_volume=float(avg_volume),
        ma50=quote.get("fiftyDayAverage"),
        ma200=quote.get("twoHundredDayAverage"),
        change_52w_pct=quote.get("fiftyTwoWeekChangePercent"),
    )


def screen_universe(
    min_market_cap: float,
    min_price: float,
    min_dollar_volume: float,
    limit: int | None = None,
) -> list[Candidate]:
    """Every screened US common stock that clears the floor, sorted by symbol.
    With `limit` (local test runs), an evenly spaced sample across market caps
    so small, mid and large caps are all represented."""
    query = _query(min_market_cap)
    quotes: list[dict] = []
    offset, total = 0, None
    for _ in range(MAX_PAGES):
        try:
            page = yf.screen(query, offset=offset, size=PAGE_SIZE, sortField="intradaymarketcap", sortAsc=True)
        except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors
            raise ExternalServiceError(f"Equity screener failed at offset {offset}: {exc}") from exc
        batch = (page or {}).get("quotes") or []
        total = (page or {}).get("total", total)
        quotes.extend(batch)
        offset += len(batch)
        if not batch or (total is not None and offset >= total):
            break
    if not quotes:
        raise ExternalServiceError("Equity screener returned no quotes")

    seen: set[str] = set()
    candidates: list[Candidate] = []
    for quote in quotes:  # ascending market cap, as requested from the screener
        candidate = _to_candidate(quote, min_price, min_dollar_volume)
        if candidate is None or candidate.symbol in seen:
            continue
        seen.add(candidate.symbol)
        candidates.append(candidate)
    logger.info("Hidden gems: screener returned %d quotes, %d pass the floor", len(quotes), len(candidates))

    if limit and len(candidates) > limit:
        step = len(candidates) / limit
        candidates = [candidates[int(i * step)] for i in range(limit)]
    return sorted(candidates, key=lambda c: c.symbol)
