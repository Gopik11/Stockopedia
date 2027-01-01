"""Stages 2 and 3: per-symbol Yahoo data for the scan.

Every function returns plain dicts of floats (or None) and raises
ExternalServiceError on a fetch failure; the pipeline turns that into a
recorded assumption for the symbol, never an aborted scan. Prices are used in
memory only — not written to price_history, which would grow by ~1M rows per
weekly scan of ~3,500 symbols.
"""

import math
from datetime import date, datetime, timedelta, timezone
from statistics import mean

import yfinance as yf

from app.core.exceptions import ExternalServiceError
from app.live_data.fetch_market_data import fetch_ohlcv
from app.live_data.fetch_news import get_news
from app.market_data.cache import cache_get, cache_set

INFO_CACHE_TTL_SECONDS = 12 * 3600
TEXT_FIELDS = {"sector", "industry"}
INSIDER_LOOKBACK_DAYS = 182

# Yahoo `get_info` key -> our name. Fractions stay fractions (0.34 = 34%);
# debt_to_equity is Yahoo's percentage-style figure (150.0 = 1.5x).
INFO_FIELDS = {
    "sector": "sector",
    "industry": "industry",
    "marketCap": "market_cap",
    "revenueGrowth": "revenue_growth",
    "earningsGrowth": "earnings_growth",
    "returnOnEquity": "roe",
    "returnOnAssets": "roa",
    "profitMargins": "profit_margin",
    "operatingMargins": "operating_margin",
    "debtToEquity": "debt_to_equity",
    "freeCashflow": "free_cash_flow",
    "trailingPE": "trailing_pe",
    "priceToSalesTrailing12Months": "price_to_sales",
    "priceToBook": "price_to_book",
    "enterpriseToEbitda": "ev_to_ebitda",
    "enterpriseToRevenue": "ev_to_revenue",
    "beta": "beta",
    "heldPercentInstitutions": "institutional_pct",
    "heldPercentInsiders": "insider_pct",
}


def _number(value) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(number) or math.isinf(number) else number


def fetch_info(symbol: str, scan_key: str) -> dict:
    cache_key = f"hidden_gems:info:{symbol}:{scan_key}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached
    try:
        info = yf.Ticker(symbol).get_info()
    except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors
        raise ExternalServiceError(f"Fundamentals unavailable for {symbol}: {exc}") from exc
    result: dict = {
        "company_name": info.get("longName") or info.get("shortName") or symbol,
        # Provider-reported listing metadata; absence remains explicit.
        "provider_symbol": info.get("symbol") or symbol,
        "exchange": info.get("fullExchangeName") or info.get("exchange"),
        "currency": info.get("currency"),
        "quote_type": info.get("quoteType"),
        "isin": info.get("isin"),
        "provider": "Yahoo Finance via yfinance adapter",
    }
    for source, target in INFO_FIELDS.items():
        value = info.get(source)
        if target in TEXT_FIELDS:
            result[target] = (value.strip() or None) if isinstance(value, str) else None
        else:
            # Yahoo sometimes sends numbers as text (e.g. trailingPE "Infinity");
            # anything that isn't a finite number becomes None, never a string.
            result[target] = _number(value)
    peg = _number(info.get("pegRatio"))
    result["peg_ratio"] = peg if peg is not None else _number(info.get("trailingPegRatio"))
    cache_set(cache_key, result, ttl_seconds=INFO_CACHE_TTL_SECONDS)
    return result


def _trailing_return(closes: list[float], days: int) -> float | None:
    if len(closes) <= days or not closes[-1 - days]:
        return None
    return closes[-1] / closes[-1 - days] - 1.0


def price_metrics(rows: list[dict]) -> dict:
    """Returns/averages/volatility from daily OHLCV rows (oldest first)."""
    closes = [row["close"] for row in rows if row.get("close")]
    volumes = [row.get("volume") or 0 for row in rows]
    metrics: dict = {
        "price_points": len(closes),
        "return_1m": _trailing_return(closes, 21),
        "return_3m": _trailing_return(closes, 63),
        "return_6m": _trailing_return(closes, 126),
        "return_1y": (closes[-1] / closes[0] - 1.0) if len(closes) >= 240 and closes[0] else None,
        "ma20": mean(closes[-20:]) if len(closes) >= 20 else None,
        "last_close": closes[-1] if closes else None,
    }
    true_ranges = []
    for previous, current in zip(rows[-15:-1], rows[-14:]):
        high, low, prev_close = current.get("high"), current.get("low"), previous.get("close")
        if high is None or low is None or prev_close is None:
            continue
        true_ranges.append(max(high - low, abs(high - prev_close), abs(low - prev_close)))
    metrics["atr_pct"] = (mean(true_ranges) / closes[-1]) if len(true_ranges) >= 10 and closes else None
    if len(volumes) >= 63 and mean(volumes[-63:]) > 0:
        metrics["volume_ratio"] = mean(volumes[-10:]) / mean(volumes[-63:])
    else:
        metrics["volume_ratio"] = None
    return metrics


def fetch_price_metrics(symbol: str) -> dict:
    rows = fetch_ohlcv(symbol, range_="1y")
    metrics = price_metrics(rows)
    metrics["observed_at"] = rows[-1]["date"].isoformat() if rows else None
    metrics["first_observed_at"] = rows[0]["date"].isoformat() if rows else None
    return metrics


def _row(frame, name: str) -> list[float | None]:
    """A statement row, newest year first; missing rows come back empty."""
    if frame is None or getattr(frame, "empty", True) or name not in frame.index:
        return []
    return [_number(value) for value in frame.loc[name].tolist()]



def _statement_period_ends(frame) -> list[str]:
    """Return unique, valid provider statement period-end dates in descending order."""
    if frame is None or getattr(frame, "empty", True):
        return []
    dates: set[date] = set()
    for value in getattr(frame, "columns", []):
        try:
            if isinstance(value, datetime):
                parsed = value.date()
            elif isinstance(value, date):
                parsed = value
            else:
                parsed = date.fromisoformat(str(value)[:10])
            dates.add(parsed)
        except (TypeError, ValueError, OverflowError):
            continue
    return [value.isoformat() for value in sorted(dates, reverse=True)]


def _cagr(values: list[float | None], years: int) -> float | None:
    if len(values) <= years:
        return None
    latest, base = values[0], values[years]
    if latest is None or base is None or latest <= 0 or base <= 0:
        return None
    return (latest / base) ** (1 / years) - 1.0


def fetch_statements(symbol: str) -> dict:
    """3-year revenue CAGR, 3-year EPS change, FCF growth and ROCE from annual
    statements (income, balance sheet, cash flow)."""
    try:
        ticker = yf.Ticker(symbol)
        income = ticker.get_income_stmt(freq="yearly")
        balance = ticker.get_balance_sheet(freq="yearly")
        cashflow = ticker.get_cashflow(freq="yearly")
    except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors
        raise ExternalServiceError(f"Financial statements unavailable for {symbol}: {exc}") from exc

    revenue = _row(income, "TotalRevenue")
    eps = _row(income, "DilutedEPS")
    ebit = _row(income, "EBIT")
    assets = _row(balance, "TotalAssets")
    current_liabilities = _row(balance, "CurrentLiabilities")
    fcf = _row(cashflow, "FreeCashFlow")

    revenue_cagr = _cagr(revenue, 3)
    if revenue_cagr is None:
        revenue_cagr = _cagr(revenue, 2)
    eps_change_3y = None
    if len(eps) > 3 and eps[0] is not None and eps[3] not in (None, 0):
        eps_change_3y = (eps[0] - eps[3]) / abs(eps[3])
    fcf_growth = None
    if len(fcf) > 1 and fcf[0] is not None and fcf[1] not in (None, 0):
        fcf_growth = (fcf[0] - fcf[1]) / abs(fcf[1])
    roce = None
    if ebit and assets and current_liabilities and None not in (ebit[0], assets[0], current_liabilities[0]):
        capital_employed = assets[0] - current_liabilities[0]
        if capital_employed > 0:
            roce = ebit[0] / capital_employed
    return {
        "revenue_cagr_3y": revenue_cagr,
        "eps_change_3y": eps_change_3y,
        "fcf_growth": fcf_growth,
        "roce": roce,
        "statement_years": len([value for value in revenue if value is not None]),
        "financial_period_ends": _statement_period_ends(income),
        "financial_period_basis": "provider_statement_period_end",
    }


def fetch_insider_activity(symbol: str, now: datetime | None = None) -> dict:
    """Open-market purchases vs sales by insiders over the last ~6 months.
    Grants, awards and option exercises are neither."""
    try:
        frame = yf.Ticker(symbol).get_insider_transactions()
    except Exception as exc:  # yfinance raises a mix of requests/JSON/internal errors
        raise ExternalServiceError(f"Insider transactions unavailable for {symbol}: {exc}") from exc
    cutoff = (now or datetime.now(timezone.utc)).replace(tzinfo=None) - timedelta(days=INSIDER_LOOKBACK_DAYS)
    buys = sells = 0
    if frame is not None and not getattr(frame, "empty", True):
        for _, row in frame.iterrows():
            started = row.get("Start Date")
            try:
                started = started.to_pydatetime() if hasattr(started, "to_pydatetime") else started
            except Exception:
                started = None
            if started is None or started < cutoff:
                continue
            text = str(row.get("Text") or "").lower()
            if text.startswith("purchase"):
                buys += 1
            elif text.startswith("sale"):
                sells += 1
    return {"insider_buys_6m": buys, "insider_sells_6m": sells}


def fetch_headlines(symbol: str, limit: int) -> list[str]:
    return [item["title"] for item in get_news(symbol, limit=limit) if item.get("title")]
