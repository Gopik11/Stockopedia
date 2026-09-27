import csv
import io
from datetime import datetime

from app.db.models.trade import TradeType
from app.portfolio.schemas import CSVIngestRowError

REQUIRED_COLUMNS = {"account_id", "symbol", "trade_type", "quantity", "price", "trade_date"}

# Real broker/spreadsheet exports routinely use M/D/YYYY (Excel's US default),
# not ISO — reject only what's genuinely unparseable, not a reasonable date a
# real user's file is likely to contain.
_TRADE_DATE_FORMATS = ("%m/%d/%Y", "%m/%d/%y", "%Y/%m/%d")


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
    for fmt in _TRADE_DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    raise ValueError(f"trade_date '{raw}' isn't a recognized date — use YYYY-MM-DD or M/D/YYYY")


def parse_trades_csv(file_bytes: bytes) -> tuple[list[dict], list[CSVIngestRowError]]:
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    fieldnames = set(reader.fieldnames or [])
    if not REQUIRED_COLUMNS.issubset(fieldnames):
        missing = REQUIRED_COLUMNS - fieldnames
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    rows: list[dict] = []
    errors: list[CSVIngestRowError] = []

    for row_number, raw_row in enumerate(reader, start=2):
        try:
            rows.append(
                {
                    "row_number": row_number,
                    "account_id": _parse_account_id(raw_row["account_id"]),
                    "symbol": raw_row["symbol"].strip().upper(),
                    "trade_type": TradeType(raw_row["trade_type"].strip().upper()),
                    "quantity": float(raw_row["quantity"]),
                    "price": float(raw_row["price"]),
                    "fee": float(raw_row.get("fee") or 0.0),
                    "trade_date": _parse_trade_date(raw_row["trade_date"]),
                }
            )
        except (KeyError, ValueError) as exc:
            errors.append(CSVIngestRowError(row_number=row_number, error=str(exc)))

    return rows, errors
