"""Standalone Phase 0 ingestion CLI. Usage (run from the `backend/` directory):

    python -m app.live_data.cli fetch_all
    python -m app.live_data.cli ingest_all
    python -m app.live_data.cli validate_all

or equivalently, as a plain script from anywhere (a sys.path shim below makes
`app` importable regardless of the current working directory):

    python app/live_data/cli.py fetch_all

`fetch_all` only talks to Yahoo Finance — no running backend required.
`ingest_all` and `validate_all` need a running backend (`uvicorn app.main:app`)
and a real login, configured via environment variables:

    STOCKNOVA_API_BASE_URL   default: http://127.0.0.1:8000
    STOCKNOVA_EMAIL          required for ingest_all / validate_all
    STOCKNOVA_PASSWORD       required for ingest_all / validate_all

Add `--range 2y` (or `5y`, `max`, ...) to `fetch_all`/`ingest_all` to change how
much history is pulled per symbol (default `1y`).
"""

import pathlib
import sys

_BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

import argparse  # noqa: E402
import logging  # noqa: E402
import os  # noqa: E402

from app.live_data.auth_session import AuthenticatedSession  # noqa: E402
from app.live_data.fetch_market_data import fetch_all as fetch_all_symbols  # noqa: E402
from app.live_data.ingest_runner import run_ingestion_for_all  # noqa: E402
from app.live_data.tickers import TICKER_UNIVERSE  # noqa: E402
from app.live_data.validation import fetch_and_validate_via_api, print_validation_report  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)-7s | %(message)s")
logger = logging.getLogger(__name__)


def _require_session() -> AuthenticatedSession:
    base_url = os.environ.get("STOCKNOVA_API_BASE_URL", "http://127.0.0.1:8000")
    email = os.environ.get("STOCKNOVA_EMAIL")
    password = os.environ.get("STOCKNOVA_PASSWORD")
    if not email or not password:
        print("Set STOCKNOVA_EMAIL and STOCKNOVA_PASSWORD environment variables first.", file=sys.stderr)
        raise SystemExit(1)
    return AuthenticatedSession(base_url, email, password)


def cmd_fetch_all(args: argparse.Namespace) -> None:
    results = fetch_all_symbols(TICKER_UNIVERSE, range_=args.range)
    print("\n=== Fetch Summary ===")
    for symbol, rows in results.items():
        if not rows:
            print(f"{symbol}: FAILED — no rows fetched")
            continue
        print(f"{symbol}: {len(rows)} day(s), {rows[0]['date']} -> {rows[-1]['date']}")


def cmd_ingest_all(args: argparse.Namespace) -> None:
    with _require_session() as session:
        summaries = run_ingestion_for_all(session, TICKER_UNIVERSE, range_=args.range)

    print("\n=== Ingestion Summary ===")
    for summary in summaries:
        print(
            f"{summary['symbol']}: {summary['days_ingested']} day(s) ingested "
            f"({summary['earliest_date']} -> {summary['latest_date']}), "
            f"{summary['missing_day_count']} missing day(s), "
            f"{summary['successful']} successful, {summary['failed']} failed"
        )
        for error in summary.get("errors", [])[:5]:
            print(f"    ! {error}")


def cmd_validate_all(_args: argparse.Namespace) -> None:
    all_valid = True
    with _require_session() as session:
        for symbol in TICKER_UNIVERSE:
            report = fetch_and_validate_via_api(session, symbol)
            print_validation_report(report)
            all_valid = all_valid and report["is_valid"]

    if not all_valid:
        print("\nOne or more tickers failed validation.")
        raise SystemExit(1)
    print("\nAll tickers passed validation.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="StockNova Phase 0 live data ingestion CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    fetch_parser = subparsers.add_parser("fetch_all", help="Fetch OHLCV data for the ticker universe (no backend required)")
    fetch_parser.add_argument("--range", default="1y", help="Yahoo Finance range parameter (e.g. 1y, 2y, 5y, max)")
    fetch_parser.set_defaults(func=cmd_fetch_all)

    ingest_parser = subparsers.add_parser("ingest_all", help="Fetch and ingest the ticker universe into the running backend")
    ingest_parser.add_argument("--range", default="1y", help="Yahoo Finance range parameter (e.g. 1y, 2y, 5y, max)")
    ingest_parser.set_defaults(func=cmd_ingest_all)

    validate_parser = subparsers.add_parser("validate_all", help="Validate already-ingested data for the ticker universe")
    validate_parser.set_defaults(func=cmd_validate_all)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
