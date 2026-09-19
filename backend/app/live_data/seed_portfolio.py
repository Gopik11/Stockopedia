"""Seeds a diverse, real-data test portfolio (run from the `backend/` directory):

    python -m app.live_data.seed_portfolio
    python -m app.live_data.seed_portfolio --email demo@example.com --password DemoPass1234
    python -m app.live_data.seed_portfolio --account-name "My Test Portfolio" --per-position 5000

Reads/writes directly to the database via SQLAlchemy (like `app.backtesting.cli`)
— no running backend/HTTP server required, unlike `app.live_data.cli ingest_all`.

Fetches real daily OHLCV from Yahoo Finance for 50 real, well-known tickers
spanning five sectors (technology, financials, industrials/manufacturing,
consumer staples/FMCG, and smaller-cap names — see `SECTOR_TICKERS` below),
ingests it into `PriceHistory` exactly like `app.live_data.cli ingest_all`
does, then creates (or reuses) a test user + account and buys a roughly equal
dollar amount of each symbol. Every other test fixture and demo flow in this
codebase uses 2-7 symbols; this exists so the "My Holdings" real-data mode on
the six predictive pages, the Signal/Daily Intelligence dashboards, and
Portfolio Optimization all have something genuinely cross-sector to work
with — a single tech position doesn't exercise a factor model, an
optimizer's sector caps, or a diversified-portfolio risk forecast in any
meaningful way.

"Smaller-Cap" here means smaller relative market cap than the mega-caps in
the other four buckets, not verified membership in a specific small-cap
index — good enough for exercising the app's sector/size handling, not an
investment research claim.

Idempotent: re-running it reuses the same user (by email) and account (by
name) rather than erroring or duplicating either — each symbol's position is
simply bought again, growing the existing position rather than creating a
duplicate one.

Takes a few minutes: 50 real HTTP calls to Yahoo Finance (rate-limited, same
as every other `fetch_all` caller) followed by up to ~250 ingested rows per
symbol, each committed individually (the same `ingest_price_history_csv`
every other ingestion path already uses) — this is a one-off seeding script,
not something run on a hot path, so that cost is acceptable here.
"""

import pathlib
import sys

_BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(_BACKEND_ROOT))

import argparse  # noqa: E402
from datetime import datetime, timezone  # noqa: E402

from sqlalchemy import select  # noqa: E402

from app.auth import service as auth_service  # noqa: E402
from app.auth.schemas import RegisterRequest  # noqa: E402
from app.core.exceptions import ValidationAppError  # noqa: E402
from app.db.models.account import Account  # noqa: E402
from app.db.models.trade import TradeType  # noqa: E402
from app.db.models.user import User  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.live_data.fetch_market_data import fetch_all  # noqa: E402
from app.live_data.ingest_helpers import build_ingest_csv  # noqa: E402
from app.market_data import price_history_service  # noqa: E402
from app.portfolio import crud  # noqa: E402
from app.portfolio.schemas import AccountCreate  # noqa: E402
from app.portfolio.service import record_trade  # noqa: E402

SECTOR_TICKERS: dict[str, list[str]] = {
    "Technology": ["AAPL", "MSFT", "GOOGL", "NVDA", "META", "ORCL", "ADBE", "CRM", "AMD", "CSCO"],
    "Financials": ["JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "AXP", "BLK", "C"],
    "Industrials/Manufacturing": ["CAT", "BA", "GE", "HON", "MMM", "DE", "LMT", "RTX", "UPS", "EMR"],
    "Consumer Staples/FMCG": ["PG", "KO", "PEP", "WMT", "COST", "CL", "KMB", "MDLZ", "MO", "EL"],
    "Smaller-Cap": ["ETSY", "CHWY", "YETI", "FIVE", "WING", "CAKE", "OXM", "SFIX", "PLUG", "FUBO"],
}

ALL_SYMBOLS = [symbol for symbols in SECTOR_TICKERS.values() for symbol in symbols]

DEFAULT_EMAIL = "seed.portfolio.tester@gmail.com"
DEFAULT_PASSWORD = "SeedTest1234"
DEFAULT_ACCOUNT_NAME = "Seed Portfolio (50 stocks, 5 sectors)"
DEFAULT_PER_POSITION_DOLLARS = 10_000.0


def _get_or_create_user(db, email: str, password: str) -> User:
    existing = db.scalar(select(User).where(User.email == email))
    if existing is not None:
        return existing
    return auth_service.register_user(db, RegisterRequest(email=email, password=password))


def _get_or_create_account(db, user: User, name: str) -> Account:
    existing = crud.get_account_by_name(db, name, user.id)
    if existing is not None:
        return existing
    return crud.create_account(db, AccountCreate(name=name), user.id)


def _ingest_price_history(db, range_: str) -> dict[str, int]:
    print(f"Fetching {range_} of real daily OHLCV from Yahoo Finance for {len(ALL_SYMBOLS)} symbols...")
    fetched = fetch_all(ALL_SYMBOLS, range_=range_)

    ingested_counts: dict[str, int] = {}
    for symbol, rows in fetched.items():
        if not rows:
            print(f"  {symbol}: FAILED to fetch — skipping (no price history ingested)")
            ingested_counts[symbol] = 0
            continue
        csv_text = build_ingest_csv(rows)
        result = price_history_service.ingest_price_history_csv(db, csv_text.encode("utf-8"))
        ingested_counts[symbol] = result.successful
        print(f"  {symbol}: {result.successful} row(s) ingested")
    return ingested_counts


def run(email: str, password: str, account_name: str, per_position_dollars: float, range_: str) -> None:
    db = SessionLocal()
    try:
        user = _get_or_create_user(db, email, password)
        account = _get_or_create_account(db, user, account_name)

        _ingest_price_history(db, range_)

        print(f"\nBuying ~${per_position_dollars:,.0f} of each of {len(ALL_SYMBOLS)} symbols into '{account.name}'...")
        bought = 0
        skipped: list[str] = []
        for symbols in SECTOR_TICKERS.values():
            for symbol in symbols:
                series = price_history_service.get_price_series(db, symbol)
                if not series.points:
                    skipped.append(symbol)
                    continue
                latest_price = series.points[-1].close_price
                quantity = round(per_position_dollars / latest_price, 4)
                try:
                    record_trade(
                        db,
                        account.id,
                        symbol,
                        TradeType.BUY,
                        quantity,
                        latest_price,
                        0.0,
                        datetime.now(timezone.utc),
                        user.id,
                    )
                    bought += 1
                except ValidationAppError as exc:
                    print(f"  {symbol}: FAILED to record trade — {exc}")

        print("\n=== Seed Summary ===")
        print(f"User: {email}  (password: {password} — dev-only; change or discard if this login matters to you)")
        print(f"Account: '{account.name}' (id={account.id})")
        print(f"Positions bought: {bought}/{len(ALL_SYMBOLS)}")
        if skipped:
            print(f"Skipped (no ingested price history — Yahoo fetch likely failed for these): {', '.join(skipped)}")
        print("\nSector breakdown:")
        for sector, symbols in SECTOR_TICKERS.items():
            print(f"  {sector}: {', '.join(symbols)}")
        print(
            "\nLog in with the credentials above and open Holdings / Factor Forecast / Correlation "
            "& Stress / Predictive Portfolio Risk / Portfolio Optimization to exercise the app "
            "against a genuinely diverse, 50-symbol, 5-sector portfolio instead of the usual "
            "2-7 symbol dev fixtures."
        )
    finally:
        db.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Seed a 50-stock, 5-sector test portfolio with real Yahoo Finance data"
    )
    parser.add_argument("--email", default=DEFAULT_EMAIL, help=f"Test user email (default: {DEFAULT_EMAIL})")
    parser.add_argument(
        "--password", default=DEFAULT_PASSWORD, help="Test user password (only used if the user doesn't already exist)"
    )
    parser.add_argument(
        "--account-name", default=DEFAULT_ACCOUNT_NAME, help="Account name (default matches the seeded portfolio)"
    )
    parser.add_argument(
        "--per-position",
        type=float,
        default=DEFAULT_PER_POSITION_DOLLARS,
        dest="per_position_dollars",
        help="Approximate dollar amount to buy of each symbol (default: $10,000)",
    )
    parser.add_argument(
        "--range", default="1y", dest="range_", help="Yahoo Finance history range per symbol (default: 1y)"
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    run(args.email, args.password, args.account_name, args.per_position_dollars, args.range_)


if __name__ == "__main__":
    main()
