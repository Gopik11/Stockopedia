import csv
import io
from datetime import datetime

from app.db.models.trade import TradeType
from app.portfolio.schemas import CSVIngestRowError

REQUIRED_COLUMNS = {"account_id", "symbol", "trade_type", "quantity", "price", "trade_date"}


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
                    "account_id": int(raw_row["account_id"]),
                    "symbol": raw_row["symbol"].strip().upper(),
                    "trade_type": TradeType(raw_row["trade_type"].strip().upper()),
                    "quantity": float(raw_row["quantity"]),
                    "price": float(raw_row["price"]),
                    "fee": float(raw_row.get("fee") or 0.0),
                    "trade_date": datetime.fromisoformat(raw_row["trade_date"].strip()),
                }
            )
        except (KeyError, ValueError) as exc:
            errors.append(CSVIngestRowError(row_number=row_number, error=str(exc)))

    return rows, errors
