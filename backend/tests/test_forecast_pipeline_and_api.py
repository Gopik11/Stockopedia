import json
import re
from datetime import date, datetime, timezone

import fakeredis
import numpy as np
import pandas as pd
import pytest
from sqlalchemy import select

from app.db.models.forecast import ForecastModel, ForecastRun, ForecastScore
from app.db.models.lot import Lot
from app.db.models.position import Position
from app.db.models.price_history import PriceHistory
from app.db.models.trade import Trade
from app.portfolio.crud import get_or_create_instrument
from app.predictive.forecast import earnings, pipeline, scheduler
from app.stock_signals.universe import UniverseMember
from tests.test_stock_signals_router import _grant_labs, _org_id_from_token
from tests.test_tax_router import _buy

TODAY = date(2026, 10, 7)
N_DAYS = 1150
SYMBOLS = [f"S{i:02d}" for i in range(10)]


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis(decode_responses=True))


@pytest.fixture
def seeded(db_session, monkeypatch):
    """~5 years of synthetic closes for SPY and 10 symbols, ending the day
    before TODAY, plus a short-history symbol; no network anywhere."""
    rng = np.random.default_rng(7)
    calendar = pd.bdate_range(end=pd.Timestamp(TODAY) - pd.Timedelta(days=1), periods=N_DAYS)
    series = {"SPY": 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, N_DAYS)))}
    for symbol in SYMBOLS:
        series[symbol] = 50 * np.exp(np.cumsum(rng.normal(0.0003, 0.018, N_DAYS)))
    for symbol, values in series.items():
        instrument = get_or_create_instrument(db_session, symbol)
        db_session.add_all(
            PriceHistory(instrument_id=instrument.id, price_date=d.date(), close_price=float(v))
            for d, v in zip(calendar, values)
        )
    short = get_or_create_instrument(db_session, "NEWCO")
    db_session.add_all(
        PriceHistory(instrument_id=short.id, price_date=d.date(), close_price=10.0 + i * 0.01)
        for i, d in enumerate(calendar[-100:])
    )
    db_session.commit()

    members = [UniverseMember(s, f"{s} Inc", "Technology" if i % 2 else "Energy") for i, s in enumerate(SYMBOLS)]
    members.append(UniverseMember("NEWCO", "New Co", "Energy"))
    monkeypatch.setattr(pipeline, "load_universe", lambda limit=None: (members, "2026-09-29"))
    monkeypatch.setattr(pipeline.settings, "FORECAST_UNIVERSE_LIMIT", 0)
    # Keep the real walk-forward, just smaller: fewer boosting rounds and
    # sparser training rows (a handful of test months per horizon).
    from app.predictive.forecast import models as forecast_models
    from app.predictive.forecast import walk_forward as forecast_walk_forward

    monkeypatch.setattr(forecast_models, "HGB_MAX_ITER", 15)
    monkeypatch.setattr(forecast_walk_forward, "SAMPLE_EVERY", 10)
    # Every symbol reports earnings well outside the horizons, except S00
    # (inside the 21d and 63d horizons) and S01 (unknown).
    calendar_by_symbol = {"S00": date(2026, 10, 20), "S01": None}
    monkeypatch.setattr(
        earnings, "next_earnings_date", lambda symbol, today: calendar_by_symbol.get(symbol, date(2027, 3, 1))
    )
    monkeypatch.setattr(
        pipeline.fetch_market_data, "fetch_ohlcv", lambda *a, **k: pytest.fail("no network in tests")
    )
    return calendar


def _train_and_score(db_session):
    version = pipeline.ForecastTrainer(db_session, rate_limit_seconds=0).run(today=TODAY, backfill=False)
    count = pipeline.ForecastScorer(db_session, rate_limit_seconds=0).run(today=TODAY, refresh=False)
    return version, count


def test_training_persists_walk_forward_metrics_and_models(db_session, seeded):
    version, count = _train_and_score(db_session)

    assert version.startswith("pit-v1-")
    runs = db_session.scalars(select(ForecastRun).where(ForecastRun.model_version == version)).all()
    assert sorted(run.horizon for run in runs) == [5, 21, 63]
    for run in runs:
        assert run.months > 0
        assert set(run.metrics) == {"flat", "momentum", "ridge", "hgb"}
        assert run.shipped in {"flat", "momentum", "ridge", "hgb"}
        assert run.feature_set == "pit-v1"
    models = db_session.scalars(select(ForecastModel).where(ForecastModel.model_version == version)).all()
    assert len(models) == 3 and all(m.blob for m in models)
    assert count == 3 * len(SYMBOLS)


def test_scores_never_use_todays_bar(db_session, seeded):
    _train_and_score(db_session)
    as_of = db_session.scalar(select(ForecastScore.as_of).limit(1))
    assert as_of < TODAY
    assert as_of == seeded[-1].date()


def test_earnings_blackout_suppresses_ranking(db_session, seeded):
    _train_and_score(db_session)
    rows = {
        (r.symbol, r.horizon): r
        for r in db_session.scalars(select(ForecastScore).where(ForecastScore.symbol.in_(["S00", "S01", "S02"])))
    }
    assert rows[("S00", 5)].in_score is True  # Oct 20 is beyond 5 trading days
    assert rows[("S00", 21)].in_score is False and "inside the 21-day horizon" in rows[("S00", 21)].reason
    assert rows[("S00", 63)].in_score is False
    assert rows[("S00", 21)].expected_excess is not None  # still scored, just not ranked
    assert rows[("S01", 21)].in_score is True and rows[("S01", 21)].reason == "Earnings date unknown"
    assert rows[("S02", 21)].in_score is True and rows[("S02", 21)].reason is None


def test_short_history_is_stored_as_null_not_filled(db_session, seeded):
    _train_and_score(db_session)
    newco = db_session.scalars(select(ForecastScore).where(ForecastScore.symbol == "NEWCO")).all()
    assert len(newco) == 3
    for row in newco:
        assert row.expected_excess is None and row.p_up is None and row.in_score is False
        assert "Not enough history" in row.reason


def _force_shipped(db_session, kind):
    for run in db_session.scalars(select(ForecastRun)):
        run.shipped = kind
    db_session.commit()


def test_universe_is_empty_when_the_flat_baseline_ships(client, db_session, seeded):
    _train_and_score(db_session)
    _force_shipped(db_session, "flat")
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    assert client.post("/predict/signals", json={"universe": True, "horizon": 5}).json()["universe"] == []


def test_universe_ranking_excludes_blacked_out_names(client, db_session, seeded):
    _train_and_score(db_session)
    _force_shipped(db_session, "ridge")
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    body = client.post("/predict/signals", json={"universe": True, "horizon": 21}).json()
    ranked = [row["symbol"] for row in body["universe"]]
    assert "S00" not in ranked and "NEWCO" not in ranked and "S02" in ranked
    excess = [row["expected_excess"] for row in body["universe"]]
    assert excess == sorted(excess, reverse=True)


def test_lite_and_enterprise_get_the_same_score(client, second_client, db_session, seeded):
    _train_and_score(db_session)
    _grant_labs(db_session, _org_id_from_token(second_client.auth_token))  # second org: Enterprise Lab
    lite = client.post("/predict/signals", json={"symbol": "S03"}).json()["forecast"]
    enterprise = second_client.post("/predict/signals", json={"symbol": "S03"}).json()["forecast"]
    assert lite["as_of"] == enterprise["as_of"]
    assert lite["model_version"] == enterprise["model_version"]
    assert lite["horizons"] == enterprise["horizons"]
    assert all(h["expected_excess"] is not None for h in lite["horizons"])


def test_universe_requires_enterprise_lab(client, db_session, seeded):
    _train_and_score(db_session)
    assert client.post("/predict/signals", json={"universe": True}).status_code == 403
    assert client.post("/predict/signals", json={"symbol": "S03"}).status_code == 200


def test_forecast_block_reports_walk_forward_and_baselines(client, db_session, seeded):
    _train_and_score(db_session)
    forecast = client.post("/predict/signals", json={"symbol": "s03"}).json()["forecast"]
    assert forecast["symbol"] == "S03"
    assert forecast["disclaimer"] == "Research score. Not a prediction you should trade. Not investment advice."
    assert [m["horizon"] for m in forecast["models"]] == [5, 21, 63]
    for info in forecast["models"]:
        names = {m["model"] for m in info["metrics"]}
        assert names == {"flat", "momentum", "ridge", "hgb"}
        assert info["experimental"] == (not info["measured_edge"])
        assert sum(m["shipped"] for m in info["metrics"]) == 1


def test_legacy_prices_request_still_works_and_is_flagged(client):
    rng = np.random.default_rng(1)
    prices = list(100 * np.exp(np.cumsum(rng.normal(0, 0.01, 120))))
    body = client.post("/predict/signals", json={"prices": prices}).json()
    assert body["legacy_unvalidated"] is True
    assert 0 <= body["probability_up"] <= 1 and body["forecast"] is None
    assert client.post("/predict/signals", json={}).status_code == 422


def test_no_buy_sell_hold_language_in_responses(client, db_session, seeded):
    _train_and_score(db_session)
    _grant_labs(db_session, _org_id_from_token(client.auth_token))
    text = json.dumps(client.post("/predict/signals", json={"symbol": "S03", "universe": True}).json())
    assert not re.search(r"\b(buy|sell|hold|will go up|high conviction)\b", text, re.IGNORECASE)


def test_portfolio_data_scores_holdings_and_predict_run_leaves_the_book_unchanged(client, db_session, seeded):
    account_id = client.post("/portfolio/accounts", json={"name": "Book"}).json()["id"]
    _buy(client, account_id, "S03", 10, 50.0, "2026-01-05")
    _buy(client, account_id, "S04", 5, 40.0, "2026-02-05")

    def snapshot():
        positions = [(p.instrument_id, p.quantity, p.avg_cost) for p in db_session.scalars(select(Position))]
        trades = [(t.id, t.quantity, t.price) for t in db_session.scalars(select(Trade))]
        lots = [(lot.id, lot.qty_open, lot.status) for lot in db_session.scalars(select(Lot))]
        summary = client.get("/portfolio/positions/summary", params={"account_id": account_id}).json()
        return positions, sorted(trades), sorted(lots), summary

    before = snapshot()
    _train_and_score(db_session)
    db_session.expire_all()
    assert snapshot() == before

    body = client.get(f"/predict/portfolio_data/{account_id}").json()
    assert set(body["forecasts_by_symbol"]) == {"S03", "S04"}
    assert [s["horizon"] for s in body["forecasts_by_symbol"]["S03"]] == [5, 21, 63]
    assert set(body["weak_share_by_horizon"]) == {"5d", "21d", "63d"}
    assert body["forecast"]["model_version"].startswith("pit-v1-")


def test_training_schedule_first_sunday_or_next_sunday_without_a_model():
    wednesday = datetime(2026, 10, 7, 9, 0, tzinfo=timezone.utc)
    assert scheduler.seconds_until_training(wednesday, 2, have_model=False) == (4 * 24 - 7) * 3600  # Sun Oct 11
    # With a model: first Sunday of next month (Nov 1).
    assert scheduler.seconds_until_training(wednesday, 2, have_model=True) == (25 * 24 - 7) * 3600


def test_scoring_schedule_is_weekdays_only():
    friday_night = datetime(2026, 10, 9, 23, 31, tzinfo=timezone.utc)
    # Next slot: Monday Oct 12, 23:30.
    assert scheduler.seconds_until_scoring(friday_night, 23, 30) == (3 * 24 * 60 - 1) * 60


def test_jobs_do_not_start_while_another_market_data_job_runs(monkeypatch):
    from app.stock_signals import pipeline as stock_signals_pipeline

    monkeypatch.setattr(scheduler, "ForecastTrainer", lambda db: pytest.fail("must not train"))
    stock_signals_pipeline.acquire_run_lock()
    assert scheduler.run_training() is None
    assert scheduler.run_in_progress() is False


def test_schedulers_never_run_at_startup(monkeypatch):
    import asyncio

    started = []
    monkeypatch.setattr(scheduler, "run_training", lambda *a, **k: started.append("train"))
    monkeypatch.setattr(scheduler, "run_scoring", lambda *a, **k: started.append("score"))
    monkeypatch.setattr(scheduler, "_have_model", lambda: False)

    async def main():
        tasks = [asyncio.create_task(scheduler.run_forecast_training_forever()),
                 asyncio.create_task(scheduler.run_forecast_scoring_forever())]
        await asyncio.sleep(0.05)
        for task in tasks:
            task.cancel()

    asyncio.run(main())
    assert started == []
