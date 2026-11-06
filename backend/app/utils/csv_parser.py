"""Trades CSV parsing: StockNova's own template and common broker/spreadsheet
layouts, e.g.

    account_id,symbol,trade_type,quantity,price,fee,trade_date
    Transaction_Date,Transaction_Type,Stock_Symbol,Company_Name,Sector,Quantity,Price_INR,Exchange,Broker,Account

Headers are matched case-insensitively, ignoring spaces/underscores, through
the aliases below. Required: a date, a BUY/SELL type, a symbol, a quantity, a
price, and either an account_id or an Account name (resolved, or created, by
app.portfolio.service.ingest_trades_csv). Everything else is optional.
"""

import csv
import io
import re
from datetime import datetime

from app.db.models.trade import TradeType
from app.markets.registry import get_market
from app.portfolio.schemas import CSVIngestRowError

# Canonical field -> accepted header spellings (normalized: lowercase, no
# spaces/underscores/dashes).
HEADER_ALIASES: dict[str, tuple[str, ...]] = {
    "trade_date": ("tradedate", "transactiondate", "date", "orderdate", "executiondate"),
    "trade_type": ("tradetype", "transactiontype", "type", "side", "buysell", "action"),
    "symbol": ("symbol", "stocksymbol", "ticker", "tradingsymbol", "scrip"),
    "quantity": ("quantity", "qty", "shares", "units"),
    "price": ("price", "priceinr", "priceusd", "rate", "tradeprice", "averageprice"),
    "fee": ("fee", "fees", "charges", "brokerage", "commission"),
    "account_id": ("accountid",),
    "account_name": ("account", "accountname", "portfolio"),
    "company_name": ("companyname", "company", "name", "securityname", "stockname"),
    "sector": ("sector", "industry"),
    "exchange": ("exchange", "exch"),
    "broker": ("broker", "brokername"),
}
REQUIRED_FIELDS = ("trade_date", "trade_type", "symbol", "quantity", "price")

_TYPE_VALUES = {"BUY": TradeType.BUY, "B": TradeType.BUY, "PURCHASE": TradeType.BUY,
                "SELL": TradeType.SELL, "S": TradeType.SELL, "SALE": TradeType.SELL}

# Real exports use the local day-first or month-first convention, not ISO:
# India writes 05-11-2026 / 05/11/2026 / 05-Nov-2026 (day first), US Excel
# writes 11/5/2026 (month first). ISO (2026-11-05) always works.
_US_DATE_FORMATS = ("%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y")
_INDIA_DATE_FORMATS = ("%d-%m-%Y", "%d/%m/%Y", "%d-%m-%y", "%d/%m/%y", "%d-%b-%Y", "%d %b %Y", "%d-%b-%y", "%Y/%m/%d")


def _normalize_header(header: str) -> str:
    return re.sub(r"[\s_\-]", "", header.strip().lower())


def _map_headers(fieldnames: list[str]) -> dict[str, str]:
    """Canonical field -> the file's own header for it."""
    by_normalized = {_normalize_header(name): name for name in fieldnames if name}
    mapping: dict[str, str] = {}
    for field, aliases in HEADER_ALIASES.items():
        for alias in aliases:
            if alias in by_normalized:
                mapping[field] = by_normalized[alias]
                break
    return mapping


def _parse_account_id(raw: str) -> int:
    raw = raw.strip()
    try:
        return int(raw)
    except ValueError as exc:
        raise ValueError(
            f"account_id '{raw}' isn't a number — use the numeric ID shown on the Holdings page's Accounts list"
        ) from exc


def _parse_trade_date(raw: str) -> datetime:
    raw = raw.strip()
    try:
        return datetime.fromisoformat(raw)
    except ValueError:
        pass
    india = get_market().code == "IN"
    for fmt in _INDIA_DATE_FORMATS if india else _US_DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    example = "DD-MM-YYYY or DD-Mon-YYYY" if india else "M/D/YYYY"
    raise ValueError(f"trade_date '{raw}' isn't a recognized date — use YYYY-MM-DD or {example}")


def _parse_trade_type(raw: str) -> TradeType:
    value = raw.strip().upper()
    if value not in _TYPE_VALUES:
        raise ValueError(f"transaction type '{raw.strip()}' isn't BUY or SELL")
    return _TYPE_VALUES[value]


def _parse_number(raw: str, field: str) -> float:
    cleaned = re.sub(r"[₹$,\s]", "", raw or "")
    try:
        return float(cleaned)
    except ValueError as exc:
        raise ValueError(f"{field} '{(raw or '').strip()}' isn't a number") from exc


def _optional(raw_row: dict, mapping: dict[str, str], field: str) -> str | None:
    header = mapping.get(field)
    value = (raw_row.get(header) or "").strip() if header else ""
    return value or None


def parse_trades_csv(file_bytes: bytes) -> tuple[list[dict], list[CSVIngestRowError]]:
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    mapping = _map_headers(list(reader.fieldnames or []))

    missing = [field for field in REQUIRED_FIELDS if field not in mapping]
    if "account_id" not in mapping and "account_name" not in mapping:
        missing.append("account_id or account")
    if missing:
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    rows: list[dict] = []
    errors: list[CSVIngestRowError] = []

    for row_number, raw_row in enumerate(reader, start=2):
        if not any((value or "").strip() for value in raw_row.values()):
            continue  # blank line
        try:
            account_id_raw = _optional(raw_row, mapping, "account_id")
            account_name = _optional(raw_row, mapping, "account_name")
            if not account_id_raw and not account_name:
                raise ValueError("no account_id or account name on this row")
            fee_raw = _optional(raw_row, mapping, "fee")
            rows.append(
                {
                    "row_number": row_number,
                    "account_id": _parse_account_id(account_id_raw) if account_id_raw else None,
                    "account_name": account_name,
                    "symbol": raw_row[mapping["symbol"]].strip().upper(),
                    "trade_type": _parse_trade_type(raw_row[mapping["trade_type"]]),
                    "quantity": _parse_number(raw_row[mapping["quantity"]], "quantity"),
                    "price": _parse_number(raw_row[mapping["price"]], "price"),
                    "fee": _parse_number(fee_raw, "fee") if fee_raw else 0.0,
                    "trade_date": _parse_trade_date(raw_row[mapping["trade_date"]]),
                    "company_name": _optional(raw_row, mapping, "company_name"),
                    "sector": _optional(raw_row, mapping, "sector"),
                    "exchange": _optional(raw_row, mapping, "exchange"),
                    "broker": _optional(raw_row, mapping, "broker"),
                }
            )
        except (KeyError, ValueError) as exc:
            errors.append(CSVIngestRowError(row_number=row_number, error=str(exc)))

    return rows, errors
