"""Selects which real instruments are even eligible to appear in a model portfolio.

Only ever considers instruments with a real, persisted sector classification
(`Instrument.sector` — see `app.live_data.sector_classification` for how that gets
set) and enough real ingested price history to compute real statistics from. An
unclassified or thinly-tracked symbol is silently excluded rather than guessed
about — there is no honest "unknown sector" bucket to put it in.
"""

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ExternalServiceError
from app.db.models.instrument import Instrument
from app.live_data.fetch_fundamentals import get_fundamentals
from app.market_data import price_history_service
from app.market_data.portfolio_series import MIN_HISTORY_LENGTH
from app.model_portfolio.fundamentals_classification import (
    classify_cap_bucket,
    classify_dividend_growth,
    matches_cap_preference,
    matches_dividend_preference,
)

logger = logging.getLogger(__name__)


def list_classified_sectors(db: Session) -> list[str]:
    rows = db.scalars(select(Instrument.sector).where(Instrument.sector.is_not(None)).distinct()).all()
    return sorted(rows)


def screen_universe(
    db: Session,
    preferred_sectors: list[str],
    avoid_sectors: list[str],
    cap_preference: str = "any",
    dividend_preference: str = "any",
) -> tuple[list[Instrument], list[str]]:
    notes: list[str] = []
    avoid = {s.strip() for s in avoid_sectors if s.strip()}
    preferred = {s.strip() for s in preferred_sectors if s.strip()}

    instruments = db.scalars(select(Instrument).where(Instrument.sector.is_not(None))).all()
    candidates = [instrument for instrument in instruments if instrument.sector not in avoid]

    if preferred:
        narrowed = [instrument for instrument in candidates if instrument.sector in preferred]
        if not narrowed:
            notes.append(
                f"No classified instrument matched the preferred sector(s) {sorted(preferred)}; "
                "falling back to the full classified universe (minus any avoided sectors)."
            )
        else:
            candidates = narrowed

    eligible: list[Instrument] = []
    excluded_thin_history: list[str] = []
    for instrument in candidates:
        series = price_history_service.get_price_series(db, instrument.symbol)
        if len(series.points) >= MIN_HISTORY_LENGTH:
            eligible.append(instrument)
        else:
            excluded_thin_history.append(instrument.symbol)

    if excluded_thin_history:
        notes.append(
            f"Excluded (fewer than {MIN_HISTORY_LENGTH} days of ingested price history): "
            f"{', '.join(sorted(excluded_thin_history))}."
        )

    if cap_preference == "any" and dividend_preference == "any":
        return eligible, notes

    fundamentals_filtered: list[Instrument] = []
    excluded_fundamentals_unavailable: list[str] = []
    for instrument in eligible:
        try:
            fundamentals = get_fundamentals(instrument.symbol)
        except ExternalServiceError:
            logger.warning("Fundamentals unavailable for %s; excluding from cap/dividend-filtered screen", instrument.symbol)
            excluded_fundamentals_unavailable.append(instrument.symbol)
            continue

        cap_bucket = classify_cap_bucket(fundamentals["market_cap"])
        dividend_label = classify_dividend_growth(fundamentals["dividend_yield_pct"])
        if matches_cap_preference(cap_bucket, cap_preference) and matches_dividend_preference(
            dividend_label, dividend_preference
        ):
            fundamentals_filtered.append(instrument)
        else:
            excluded_fundamentals_unavailable.append(instrument.symbol)

    if excluded_fundamentals_unavailable:
        notes.append(
            "Excluded by market-cap/dividend preference (or fundamentals data was unavailable for "
            f"that symbol): {', '.join(sorted(excluded_fundamentals_unavailable))}."
        )

    return fundamentals_filtered, notes
