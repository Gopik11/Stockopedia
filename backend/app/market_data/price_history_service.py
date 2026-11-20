import csv
import io
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.db.models.price_history import PriceHistory
from app.market_data.price_history_schemas import (
    PriceHistoryIngestResult,
    PriceHistoryIngestRowError,
    PriceHistoryPoint,
    PriceHistorySeries,
)
from app.portfolio.crud import get_or_create_instrument

REQUIRED_COLUMNS = {"symbol", "date", "close"}


def _optional_float(raw: str | None) -> float | None:
    raw = (raw or "").strip()
    return float(raw) if raw else None


def _optional_int(raw: str | None) -> int | None:
    raw = (raw or "").strip()
    return int(float(raw)) if raw else None


OHLV_FIELDS = ("open_price", "high_price", "low_price", "volume")


def _parse_rows(file_bytes: bytes) -> tuple[list[dict], list[PriceHistoryIngestRowError]]:
    text = file_bytes.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    fieldnames = set(reader.fieldnames or [])
    if not REQUIRED_COLUMNS.issubset(fieldnames):
        missing = REQUIRED_COLUMNS - fieldnames
        raise ValueError(f"CSV is missing required columns: {sorted(missing)}")

    rows: list[dict] = []
    errors: list[PriceHistoryIngestRowError] = []

    for row_number, raw_row in enumerate(reader, start=2):
        try:
            rows.append(
                {
                    "row_number": row_number,
                    "symbol": raw_row["symbol"].strip().upper(),
                    "price_date": date.fromisoformat(raw_row["date"].strip()),
                    "close_price": float(raw_row["close"]),
                    # Optional OHLV columns: blank or absent -> unknown.
                    "open_price": _optional_float(raw_row.get("open")),
                    "high_price": _optional_float(raw_row.get("high")),
                    "low_price": _optional_float(raw_row.get("low")),
                    "volume": _optional_int(raw_row.get("volume")),
                }
            )
        except (KeyError, ValueError) as exc:
            errors.append(PriceHistoryIngestRowError(row_number=row_number, error=str(exc)))

    return rows, errors


def ingest_price_history_csv(db: Session, file_bytes: bytes) -> PriceHistoryIngestResult:
    try:
        rows, errors = _parse_rows(file_bytes)
    except ValueError as exc:
        raise ValidationAppError(str(exc)) from exc

    successful = 0
    for row in rows:
        try:
            instrument = get_or_create_instrument(db, row["symbol"])
            existing = db.scalar(
                select(PriceHistory).where(
                    PriceHistory.instrument_id == instrument.id,
                    PriceHistory.price_date == row["price_date"],
                )
            )
            if existing is not None:
                existing.close_price = row["close_price"]
                for field in OHLV_FIELDS:
                    # Fill in what a fuller source now provides; never blank out
                    # known values with a close-only re-ingest.
                    if row[field] is not None:
                        setattr(existing, field, row[field])
            else:
                db.add(
                    PriceHistory(
                        instrument_id=instrument.id,
                        price_date=row["price_date"],
                        close_price=row["close_price"],
                        **{field: row[field] for field in OHLV_FIELDS},
                    )
                )
            db.commit()
            successful += 1
        except Exception as exc:
            db.rollback()
            errors.append(PriceHistoryIngestRowError(row_number=row["row_number"], error=str(exc)))

    total_rows = successful + len(errors)
    return PriceHistoryIngestResult(total_rows=total_rows, successful=successful, failed=len(errors), errors=errors)


def get_price_series(db: Session, symbol: str, start: date | None = None, end: date | None = None) -> PriceHistorySeries:
    symbol = symbol.upper().strip()
    instrument = get_or_create_instrument(db, symbol)

    stmt = select(PriceHistory).where(PriceHistory.instrument_id == instrument.id)
    if start is not None:
        stmt = stmt.where(PriceHistory.price_date >= start)
    if end is not None:
        stmt = stmt.where(PriceHistory.price_date <= end)
    stmt = stmt.order_by(PriceHistory.price_date)

    rows = db.scalars(stmt).all()
    points = [PriceHistoryPoint(price_date=row.price_date, close_price=row.close_price) for row in rows]
    return PriceHistorySeries(symbol=symbol, points=points)
