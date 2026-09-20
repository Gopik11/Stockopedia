"""Real, human-curated sector classification for the 50-symbol seed universe (moved
out of `seed_portfolio.py` so it can be reused without importing that script's CLI
argument-parsing side effects).

`Instrument.sector` is only ever set here and in `seed_portfolio.py` — nothing else
in this codebase writes it (the external "sector" lookup in `market_data.service`
just returns a fetched value to the caller; it never persists it). That means every
instrument created by ordinary trading/CSV-import flows has `sector = None` in the
database, including instruments seeded before this classification step existed. This
module's `backfill_sector_classification` lets an already-seeded account (or any
already-ingested symbol matching this known list) get real, persisted sector data
without re-running the multi-minute Yahoo Finance seed fetch.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.instrument import Instrument

SECTOR_TICKERS: dict[str, list[str]] = {
    "Technology": ["AAPL", "MSFT", "GOOGL", "NVDA", "META", "ORCL", "ADBE", "CRM", "AMD", "CSCO"],
    "Financials": ["JPM", "BAC", "WFC", "GS", "MS", "V", "MA", "AXP", "BLK", "C"],
    "Industrials/Manufacturing": ["CAT", "BA", "GE", "HON", "MMM", "DE", "LMT", "RTX", "UPS", "EMR"],
    "Consumer Staples/FMCG": ["PG", "KO", "PEP", "WMT", "COST", "CL", "KMB", "MDLZ", "MO", "EL"],
    "Smaller-Cap": ["ETSY", "CHWY", "YETI", "FIVE", "WING", "CAKE", "OXM", "SFIX", "PLUG", "FUBO"],
}

SYMBOL_TO_SECTOR: dict[str, str] = {
    symbol: sector for sector, symbols in SECTOR_TICKERS.items() for symbol in symbols
}


def backfill_sector_classification(db: Session) -> dict[str, int]:
    """Sets `Instrument.sector` for any already-ingested instrument matching
    `SYMBOL_TO_SECTOR` that doesn't already have a sector set. Never overwrites an
    existing non-null sector (e.g. one set by a future real data source) — purely
    additive. Returns {sector: count updated} for reporting."""
    updated_by_sector: dict[str, int] = {}
    instruments = db.scalars(
        select(Instrument).where(Instrument.symbol.in_(SYMBOL_TO_SECTOR.keys()), Instrument.sector.is_(None))
    ).all()
    for instrument in instruments:
        sector = SYMBOL_TO_SECTOR[instrument.symbol]
        instrument.sector = sector
        updated_by_sector[sector] = updated_by_sector.get(sector, 0) + 1
    db.commit()
    return updated_by_sector


def main() -> None:
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        updated = backfill_sector_classification(db)
        if not updated:
            print("No instruments needed a sector backfill (none matched, or all already classified).")
            return
        print("Backfilled sector classification:")
        for sector, count in updated.items():
            print(f"  {sector}: {count} instrument(s)")
    finally:
        db.close()


if __name__ == "__main__":
    main()
