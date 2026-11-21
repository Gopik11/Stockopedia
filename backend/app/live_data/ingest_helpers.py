"""Pure helper functions shared by the standalone CLI (`ingest_runner.py`, over
HTTP) and the in-process `/live_data` API router (direct DB calls) — kept
provider/transport-agnostic so both call sites build/validate data the same way."""

import csv
import io
from datetime import date
from typing import Any

import pandas as pd

from app.live_data.tickers import is_continuously_traded
from app.markets.calendars import calendar_for


def build_ingest_csv(rows: list[dict[str, Any]]) -> str:
    """The `symbol,date,open,high,low,close,volume` CSV that
    `/market_data/price_history/ingest` accepts (open/high/low/volume are
    optional there; blank when a source doesn't provide them)."""
    def cell(value: Any) -> Any:
        return "" if value is None else value

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["symbol", "date", "open", "high", "low", "close", "volume"])
    for row in rows:
        writer.writerow([
            row["symbol"], row["date"].isoformat(), cell(row.get("open")), cell(row.get("high")),
            cell(row.get("low")), row["close"], cell(row.get("volume")),
        ])
    return buffer.getvalue()


def compute_missing_days(symbol: str, dates: list[date]) -> list[date]:
    """Trading days expected between the earliest and latest date actually
    present, that aren't. Crypto (see `tickers.is_continuously_traded`) is
    expected every calendar day; everything else only on the market's trading
    days (app.markets.calendars: weekdays minus exchange holidays, plus special
    weekend sessions) — treating a weekend or an exchange holiday as "missing"
    for an equity would be noise, and
    treating a real gap in BTC-USD's daily-always data as "expected" would hide
    a genuine problem."""
    if len(dates) < 2:
        return []

    sorted_dates = sorted(dates)
    if is_continuously_traded(symbol):
        expected = pd.date_range(sorted_dates[0], sorted_dates[-1], freq="D")
    else:
        expected = calendar_for().sessions(sorted_dates[0], sorted_dates[-1])
        return sorted(set(expected) - set(sorted_dates))

    expected_dates = {ts.date() for ts in expected}
    return sorted(expected_dates - set(sorted_dates))


def summarize_ingestion(symbol: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    dates = [row["date"] for row in rows]
    missing = compute_missing_days(symbol, dates)
    return {
        "symbol": symbol,
        "days_ingested": len(rows),
        "earliest_date": min(dates).isoformat() if dates else None,
        "latest_date": max(dates).isoformat() if dates else None,
        "missing_days": [day.isoformat() for day in missing],
        "missing_day_count": len(missing),
    }
