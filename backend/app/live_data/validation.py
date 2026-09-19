"""Validates ingested price history — both the pure row-level checks (shared by
the CLI's HTTP-based validator and the in-process `/live_data` API router) and
the CLI's own HTTP-fetching wrapper."""

from datetime import date
from typing import Any

from app.live_data.auth_session import AuthenticatedSession
from app.live_data.ingest_helpers import compute_missing_days

PRICE_HISTORY_PATH = "/market_data/price_history/{symbol}"


def validate_price_rows(symbol: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
    """`rows` is `[{"date": a `date`, "close": float}, ...]` — the shape both the
    CLI's API-fetched rows and the router's DB-fetched rows are normalized to
    before calling this. Only validates the fields actually persisted
    (`PriceHistory` stores `close_price` only — see
    `ingest_helpers.build_ingest_csv`'s docstring for why "OHLCV structure"
    validation here means date+close, not full OHLCV)."""
    errors: list[str] = []

    for row in rows:
        row_date = row.get("date")
        close = row.get("close")
        if row_date is None:
            errors.append("A row is missing its date field.")
        if close is None:
            errors.append(f"Row for {row_date} is missing its close price.")
        elif close < 0:
            errors.append(f"Row for {row_date} has a negative close price: {close}.")
        elif close == 0:
            errors.append(f"Row for {row_date} has a zero close price.")

    dates = [row["date"] for row in rows if row.get("date") is not None]
    missing_days = compute_missing_days(symbol, dates) if dates else []

    return {
        "symbol": symbol,
        "row_count": len(rows),
        "earliest_date": min(dates).isoformat() if dates else None,
        "latest_date": max(dates).isoformat() if dates else None,
        "missing_days": [day.isoformat() for day in missing_days],
        "missing_day_count": len(missing_days),
        "errors": errors,
        "is_valid": len(errors) == 0,
    }


def fetch_and_validate_via_api(session: AuthenticatedSession, symbol: str) -> dict[str, Any]:
    response = session.get(PRICE_HISTORY_PATH.format(symbol=symbol))
    response.raise_for_status()
    payload = response.json()

    rows = [
        {"date": date.fromisoformat(point["price_date"]), "close": point["close_price"]}
        for point in payload.get("points", [])
    ]
    return validate_price_rows(symbol, rows)


def print_validation_report(report: dict[str, Any]) -> None:
    status_label = "OK" if report["is_valid"] else "ISSUES FOUND"
    print(f"\n=== {report['symbol']} — {status_label} ===")
    print(f"  Rows: {report['row_count']}")
    print(f"  Range: {report['earliest_date']} -> {report['latest_date']}")
    print(f"  Missing days: {report['missing_day_count']}")
    if report["missing_days"]:
        preview = ", ".join(report["missing_days"][:10])
        suffix = " ..." if len(report["missing_days"]) > 10 else ""
        print(f"    {preview}{suffix}")
    if report["errors"]:
        print(f"  Errors ({len(report['errors'])}):")
        for error in report["errors"][:10]:
            print(f"    - {error}")
    else:
        print("  No validation errors.")
