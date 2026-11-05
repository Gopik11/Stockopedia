"""In-process API for the frontend's Data Validation page — reuses the exact
same pure validation/ingestion-shaping logic as the standalone CLI
(`ingest_helpers.py`, `validation.py`) but talks to the DB directly instead of
looping back over HTTP to its own server, since it already has a `db` session
and an authenticated `current_user` from FastAPI's own dependency injection.

`PriceHistory` is global, shared market reference data (keyed by instrument, not
by user or account — see `db/models/price_history.py`), unlike every other
table this app scopes per-tenant. Every route below still requires a valid
login (`dependencies=[Depends(get_current_user)]`), but deliberately does not
filter by `current_user.id` — two different authenticated users see and trigger
ingestion against the exact same shared rows, by design.

The *default* symbol set (when a caller doesn't pass an explicit `symbols`
list) is the market's default universe (`app.markets.listings`) unioned with whatever the calling org actually,
currently holds (`crud.list_distinct_held_symbols`) — real holdings a user
adds are never left permanently uncovered by a small, fixed demo list. This
is the only place `org_id` matters here: it decides what counts as "your
holdings" for that union, not who can see or write the shared `PriceHistory`
rows themselves."""

import time
import uuid
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_org_id, get_current_user, require_write_access
from app.core.exceptions import ExternalServiceError
from app.db.session import get_db
from app.live_data.fetch_market_data import DEFAULT_RANGE
from app.live_data.ingest_helpers import build_ingest_csv
from app.live_data.validation import validate_price_rows
from app.market_data import price_history_service
from app.markets.data import get_provider
from app.markets.listings import default_universe
from app.portfolio import crud

router = APIRouter(prefix="/live_data", tags=["live_data"], dependencies=[Depends(get_current_user)])


def _default_symbols(db: Session, org_id: uuid.UUID) -> list[str]:
    held = crud.list_distinct_held_symbols(db, org_id)
    return sorted(set(default_universe()) | set(held))


class TickerStatus(BaseModel):
    symbol: str
    row_count: int
    earliest_date: str | None
    latest_date: str | None
    missing_days: list[str]
    missing_day_count: int
    errors: list[str]
    is_valid: bool


class LiveDataStatusResponse(BaseModel):
    tickers: list[TickerStatus]


class RunIngestionRequest(BaseModel):
    symbols: list[str] | None = None
    range_: str = DEFAULT_RANGE


def _status_for_symbol(db: Session, symbol: str) -> TickerStatus:
    series = price_history_service.get_price_series(db, symbol)
    rows: list[dict[str, Any]] = [{"date": point.price_date, "close": point.close_price} for point in series.points]
    report = validate_price_rows(symbol, rows)
    return TickerStatus(**report)


@router.get("/status", response_model=LiveDataStatusResponse)
def get_status(
    db: Session = Depends(get_db), org_id: uuid.UUID = Depends(get_current_org_id)
) -> LiveDataStatusResponse:
    symbols = _default_symbols(db, org_id)
    return LiveDataStatusResponse(tickers=[_status_for_symbol(db, symbol) for symbol in symbols])


@router.post("/run_ingestion", response_model=LiveDataStatusResponse)
def run_ingestion(
    payload: RunIngestionRequest, db: Session = Depends(get_db), org_id: uuid.UUID = Depends(require_write_access)
) -> LiveDataStatusResponse:
    symbols = payload.symbols if payload.symbols is not None else _default_symbols(db, org_id)
    provider = get_provider()

    for i, symbol in enumerate(symbols):
        if i > 0:
            time.sleep(provider.rate_limit_seconds)
        try:
            rows = provider.fetch_eod(symbol, range_=payload.range_)
        except ExternalServiceError:
            # This symbol's status below will simply reflect whatever (if
            # anything) was already ingested before this run — a fetch failure
            # for one symbol never aborts the rest of the batch.
            continue
        if not rows:
            continue
        csv_content = build_ingest_csv(rows)
        price_history_service.ingest_price_history_csv(db, csv_content.encode("utf-8"))

    return LiveDataStatusResponse(tickers=[_status_for_symbol(db, symbol) for symbol in symbols])
