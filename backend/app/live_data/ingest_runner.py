"""Standalone ingestion orchestration for the CLI — fetches each ticker's OHLCV
from the market's EOD provider (`app.markets.data`), submits it to the running backend's
`/market_data/price_history/ingest` over HTTP (via `AuthenticatedSession`), and
returns a per-symbol summary (days ingested, earliest/latest date, missing
days). Retries each symbol's network call independently so one bad symbol
doesn't abort the whole batch."""

import logging
import time

from app.live_data.auth_session import AuthenticatedSession
from app.live_data.fetch_market_data import DEFAULT_RANGE
from app.live_data.ingest_helpers import build_ingest_csv, summarize_ingestion
from app.markets.data import get_provider
from app.markets.listings import default_universe

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 2.0
INGEST_PATH = "/market_data/price_history/ingest"


def _empty_summary(symbol: str, errors: list[str]) -> dict:
    return {
        "symbol": symbol,
        "days_ingested": 0,
        "earliest_date": None,
        "latest_date": None,
        "missing_days": [],
        "missing_day_count": 0,
        "successful": 0,
        "failed": 0,
        "errors": errors,
    }


def run_ingestion_for_symbol(session: AuthenticatedSession, symbol: str, range_: str = DEFAULT_RANGE) -> dict:
    """Fetches and ingests one symbol, retrying up to `MAX_ATTEMPTS` times (with
    a linear backoff) on any network/parsing failure before giving up."""
    last_error: Exception | None = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            rows = get_provider().fetch_eod(symbol, range_=range_)
            if not rows:
                return _empty_summary(symbol, ["No rows fetched"])

            csv_content = build_ingest_csv(rows)
            response = session.post_csv(INGEST_PATH, f"{symbol}.csv", csv_content)
            response.raise_for_status()
            ingest_result = response.json()

            summary = summarize_ingestion(symbol, rows)
            summary.update(
                successful=ingest_result.get("successful", 0),
                failed=ingest_result.get("failed", 0),
                errors=[row_error["error"] for row_error in ingest_result.get("errors", [])],
            )
            return summary
        except Exception as exc:  # noqa: BLE001 - any transient failure is worth retrying here
            last_error = exc
            logger.warning("Attempt %d/%d failed for %s: %s", attempt, MAX_ATTEMPTS, symbol, exc)
            if attempt < MAX_ATTEMPTS:
                time.sleep(RETRY_BACKOFF_SECONDS * attempt)

    logger.error("Giving up on %s after %d attempts: %s", symbol, MAX_ATTEMPTS, last_error)
    return _empty_summary(symbol, [f"Failed after {MAX_ATTEMPTS} attempts: {last_error}"])


def run_ingestion_for_all(
    session: AuthenticatedSession, symbols: list[str] | None = None, range_: str = DEFAULT_RANGE
) -> list[dict]:
    symbols = symbols if symbols is not None else default_universe()
    summaries = []
    for i, symbol in enumerate(symbols):
        if i > 0:
            time.sleep(get_provider().rate_limit_seconds)
        logger.info("Ingesting %s...", symbol)
        summary = run_ingestion_for_symbol(session, symbol, range_=range_)
        summaries.append(summary)
        logger.info(
            "%s: %d day(s) ingested (%s -> %s), %d missing day(s), %d successful, %d failed",
            symbol,
            summary["days_ingested"],
            summary["earliest_date"],
            summary["latest_date"],
            summary["missing_day_count"],
            summary["successful"],
            summary["failed"],
        )
    return summaries
