"""Real company fundamentals for screening and the stock detail Financials tab
— via `yfinance`.

`dividend_yield_pct` is already a percentage (0.32 means 0.32%).
Every field may be None when Yahoo does not report it.
"""

from datetime import datetime

import yfinance as yf

from app.core.exceptions import ExternalServiceError
from app.market_data.cache import cache_get, cache_set
from app.markets.registry import get_market


def _vendor_symbol(symbol: str) -> str:
    """Yahoo chart/info symbol for this deployment (NSE:TCS -> TCS.NS on India)."""
    symbol = symbol.upper().strip()
    if get_market().code == "IN":
        from app.markets.data.yahoo_india import to_yahoo_symbol

        return to_yahoo_symbol(symbol)
    return symbol


FUNDAMENTALS_CACHE_TTL_SECONDS = 21600
RECENT_DIVIDENDS_LIMIT = 8
RECENT_SPLITS_LIMIT = 5


def _finite(value):
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        if value != value:
            return None
        return float(value)
    return None


def _date_str(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if hasattr(value, "to_pydatetime"):
        try:
            return value.to_pydatetime().date().isoformat()
        except Exception:
            return None
    if isinstance(value, (int, float)) and value > 1e9:
        try:
            return datetime.utcfromtimestamp(value).date().isoformat()
        except (OverflowError, OSError, ValueError):
            return None
    if isinstance(value, str) and value.strip():
        return value.strip()[:10]
    return None


def _recent_series(series, limit: int) -> list[dict]:
    if series is None or getattr(series, "empty", True):
        return []
    rows: list[dict] = []
    try:
        tail = series.dropna().sort_index(ascending=False).head(limit)
    except Exception:
        return []
    for index, amount in tail.items():
        date = _date_str(index)
        number = _finite(amount)
        if date is None or number is None:
            continue
        rows.append({"date": date, "amount": number})
    return rows


def get_fundamentals(symbol: str) -> dict:
    symbol = symbol.upper().strip()
    cache_key = f"fundamentals:v3:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    vendor = _vendor_symbol(symbol)
    try:
        ticker = yf.Ticker(vendor)
        info = ticker.get_info()
        try:
            dividends = ticker.dividends
        except Exception:
            dividends = None
        try:
            splits = ticker.splits
        except Exception:
            splits = None
    except Exception as exc:
        raise ExternalServiceError(f"Failed to fetch fundamentals for {symbol}: {exc}") from exc

    recent_dividends = [{"date": row["date"], "amount": row["amount"]} for row in _recent_series(dividends, RECENT_DIVIDENDS_LIMIT)]
    recent_splits = [{"date": row["date"], "ratio": row["amount"]} for row in _recent_series(splits, RECENT_SPLITS_LIMIT)]

    peg = info.get("pegRatio")
    if peg is None:
        peg = info.get("trailingPegRatio")

    result = {
        "symbol": symbol,
        "market_cap": _finite(info.get("marketCap")),
        "enterprise_value": _finite(info.get("enterpriseValue")),
        "trailing_pe": _finite(info.get("trailingPE")),
        "forward_pe": _finite(info.get("forwardPE")),
        "peg_ratio": _finite(peg),
        "price_to_book": _finite(info.get("priceToBook")),
        "price_to_sales": _finite(info.get("priceToSalesTrailing12Months")),
        "ev_to_ebitda": _finite(info.get("enterpriseToEbitda")),
        "trailing_eps": _finite(info.get("trailingEps")),
        "book_value": _finite(info.get("bookValue")),
        "roe": _finite(info.get("returnOnEquity")),
        "roa": _finite(info.get("returnOnAssets")),
        "profit_margin": _finite(info.get("profitMargins")),
        "operating_margin": _finite(info.get("operatingMargins")),
        "gross_margin": _finite(info.get("grossMargins")),
        "revenue_growth": _finite(info.get("revenueGrowth")),
        "earnings_growth": _finite(info.get("earningsGrowth")),
        "free_cash_flow": _finite(info.get("freeCashflow")),
        "debt_to_equity": _finite(info.get("debtToEquity")),
        "current_ratio": _finite(info.get("currentRatio")),
        "quick_ratio": _finite(info.get("quickRatio")),
        "total_cash": _finite(info.get("totalCash")),
        "total_debt": _finite(info.get("totalDebt")),
        "beta": _finite(info.get("beta")),
        "shares_outstanding": _finite(info.get("sharesOutstanding")),
        "float_shares": _finite(info.get("floatShares")),
        "institutional_pct": _finite(info.get("heldPercentInstitutions")),
        "insider_pct": _finite(info.get("heldPercentInsiders")),
        "dividend_yield_pct": _finite(info.get("dividendYield")),
        "dividend_rate": _finite(info.get("dividendRate")),
        "payout_ratio": _finite(info.get("payoutRatio")),
        "five_year_avg_dividend_yield": _finite(info.get("fiveYearAvgDividendYield")),
        "ex_dividend_date": _date_str(info.get("exDividendDate")),
        "last_split_factor": (str(info.get("lastSplitFactor")).strip() if info.get("lastSplitFactor") else None),
        "last_split_date": _date_str(info.get("lastSplitDate")),
        "recent_dividends": recent_dividends,
        "recent_splits": recent_splits,
        "source": "yfinance",
    }
    cache_set(cache_key, result, ttl_seconds=FUNDAMENTALS_CACHE_TTL_SECONDS)
    return result
