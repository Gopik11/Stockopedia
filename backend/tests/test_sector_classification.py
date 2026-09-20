from app.db.models.instrument import Instrument
from app.live_data.sector_classification import backfill_sector_classification


def test_backfill_classifies_known_symbols_only(db_session):
    known = Instrument(symbol="AAPL", name="Apple Inc.", currency="USD")
    unknown = Instrument(symbol="ZZZZ", name="Unclassifiable Corp.", currency="USD")
    db_session.add_all([known, unknown])
    db_session.commit()

    updated = backfill_sector_classification(db_session)

    db_session.refresh(known)
    db_session.refresh(unknown)
    assert known.sector == "Technology"
    assert unknown.sector is None
    assert updated == {"Technology": 1}


def test_backfill_never_overwrites_existing_sector(db_session):
    instrument = Instrument(symbol="AAPL", name="Apple Inc.", sector="Custom Classification", currency="USD")
    db_session.add(instrument)
    db_session.commit()

    updated = backfill_sector_classification(db_session)

    db_session.refresh(instrument)
    assert instrument.sector == "Custom Classification"
    assert updated == {}


def test_backfill_is_idempotent(db_session):
    instrument = Instrument(symbol="JPM", name="JPMorgan Chase & Co.", currency="USD")
    db_session.add(instrument)
    db_session.commit()

    first = backfill_sector_classification(db_session)
    second = backfill_sector_classification(db_session)

    assert first == {"Financials": 1}
    assert second == {}
