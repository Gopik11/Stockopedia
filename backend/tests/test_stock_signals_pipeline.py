import time
from datetime import date, timedelta

import fakeredis
import pytest
from sqlalchemy import select

from app.core.exceptions import ExternalServiceError
from app.db.models.stock_signal import StockSignal
from app.stock_signals import pipeline, sentiment
from app.stock_signals.universe import load_universe

RUN_DATE = date(2026, 9, 29)
SYMBOLS = {
    "AAA": ("Alpha", "Energy", 1.002),
    "BBB": ("Bravo", "Energy", 0.999),
    "CCC": ("Charlie", "Utilities", 1.001),
    "DDD": ("Delta", "Utilities", 0.998),
    "EEE": ("Echo", "Financials", 1.003),
    "FFF": ("Foxtrot", "Financials", 1.0),
}


def _ohlcv(symbol: str, daily_growth: float, days: int = 200) -> list[dict]:
    start = RUN_DATE - timedelta(days=days)
    price = 100.0
    rows = []
    for i in range(days):
        price *= daily_growth
        rows.append({"symbol": symbol, "date": start + timedelta(days=i), "close": round(price, 4)})
    return rows


@pytest.fixture
def fake_sources(monkeypatch, tmp_path):
    from app.market_data import cache

    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis(decode_responses=True))

    csv_path = tmp_path / "universe.csv"
    csv_path.write_text(
        "symbol,name,gics_sector,as_of\n"
        + "".join(f"{s},{name},{sector},2026-09-29\n" for s, (name, sector, _g) in SYMBOLS.items()),
        encoding="utf-8",
    )
    monkeypatch.setattr(pipeline, "load_universe", lambda limit=None: load_universe(limit=limit, path=csv_path))

    def fake_ohlcv(symbol, range_="1y"):
        if symbol == "DDD":
            raise ExternalServiceError("Yahoo timeout")
        return _ohlcv(symbol, SYMBOLS[symbol][2])

    def fake_fundamentals(symbol):
        if symbol == "EEE":
            raise ExternalServiceError("yfinance blocked")
        growth = SYMBOLS[symbol][2]
        return {"roe": growth - 0.9, "roa": growth - 0.95, "profit_margin": growth - 0.8, "trailing_pe": 20.0}

    def fake_news(symbol, limit=5):
        if symbol == "FFF":
            raise ExternalServiceError("news down")
        return [{"title": f"{symbol} headline"}]

    def fake_llm(system, user, max_tokens):
        return '[{"symbol": "AAA", "score": 0.7, "rationale": "strong demand"}, {"symbol": "SPY", "score": 0.1, "rationale": "calm"}]'

    monkeypatch.setattr(pipeline, "fetch_ohlcv", fake_ohlcv)
    monkeypatch.setattr(pipeline, "get_fundamentals", fake_fundamentals)
    monkeypatch.setattr(pipeline, "get_news", fake_news)
    monkeypatch.setattr(sentiment, "call_anthropic", fake_llm)


def test_run_scores_every_symbol_and_isolates_failures(db_session, fake_sources):
    count = pipeline.StockSignalPipeline(db_session, rate_limit_seconds=0).run(run_date=RUN_DATE)

    assert count == 6
    rows = {row.symbol: row for row in db_session.scalars(select(StockSignal).where(StockSignal.run_date == RUN_DATE))}
    assert set(rows) == set(SYMBOLS)
    assert sorted(row.rank for row in rows.values()) == [1, 2, 3, 4, 5, 6]

    assert any("Price refresh failed" in note for note in rows["DDD"].assumptions)
    assert any("Fundamentals unavailable" in note for note in rows["EEE"].assumptions)
    assert any("Headlines unavailable" in note for note in rows["FFF"].assumptions)
    assert rows["AAA"].inputs["company_sentiment"] == 0.7
    assert rows["AAA"].inputs["macro_sentiment"] == 0.1
    assert rows["AAA"].universe_as_of == "2026-09-29"
    assert rows["AAA"].engine_version == "stock-signals-v1"
    for row in rows.values():
        assert row.direction_week in {"Likely Up", "Neutral / Uncertain", "Likely Down"}


def test_rerun_on_the_same_date_replaces_rather_than_duplicates(db_session, fake_sources):
    pipeline.StockSignalPipeline(db_session, rate_limit_seconds=0).run(run_date=RUN_DATE)
    pipeline.StockSignalPipeline(db_session, rate_limit_seconds=0).run(run_date=RUN_DATE)

    rows = db_session.scalars(select(StockSignal).where(StockSignal.run_date == RUN_DATE)).all()
    assert len(rows) == 6


def test_second_run_fetches_only_the_last_month(db_session, fake_sources, monkeypatch):
    pipeline.StockSignalPipeline(db_session, rate_limit_seconds=0).run(run_date=RUN_DATE)

    ranges: dict[str, str] = {}
    original = pipeline.fetch_ohlcv

    def recording(symbol, range_="1y"):
        ranges[symbol] = range_
        return original(symbol, range_=range_)

    monkeypatch.setattr(pipeline, "fetch_ohlcv", recording)
    pipeline.StockSignalPipeline(db_session, rate_limit_seconds=0).run(run_date=RUN_DATE)

    assert ranges["AAA"] == "1mo"
    assert ranges["DDD"] == "1y"  # its first fetch failed, so it still has no stored history


@pytest.fixture
def lock_redis(monkeypatch):
    from app.market_data import cache

    client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", client)
    return client


def _let_lock_expire(client) -> None:
    """Stands in for the owner dying: no more heartbeats, so the short TTL lapses."""
    client.pexpire(pipeline.RUN_LOCK_KEY, 20)
    time.sleep(0.05)


def test_run_lock_blocks_a_concurrent_run(lock_redis):
    token = pipeline.acquire_run_lock()
    assert token
    assert pipeline.run_in_progress() is True
    assert pipeline.acquire_run_lock() is None
    assert pipeline.release_run_lock(token) is True
    assert pipeline.run_in_progress() is False


def test_run_lock_ttl_is_short_so_a_dead_owner_frees_it_quickly(lock_redis):
    pipeline.acquire_run_lock()
    assert 0 < lock_redis.ttl(pipeline.RUN_LOCK_KEY) <= pipeline.RUN_LOCK_TTL_SECONDS <= 120
    assert pipeline.RUN_LOCK_HEARTBEAT_SECONDS * 3 <= pipeline.RUN_LOCK_TTL_SECONDS


def test_stale_lock_with_expired_heartbeat_does_not_block_a_new_run(lock_redis):
    dead_owner = pipeline.acquire_run_lock()
    _let_lock_expire(lock_redis)

    assert pipeline.run_in_progress() is False
    new_owner = pipeline.acquire_run_lock()
    assert new_owner and new_owner != dead_owner
    # The dead owner's token no longer controls the lock.
    assert pipeline.refresh_run_lock(dead_owner) is False
    assert pipeline.release_run_lock(dead_owner) is False
    assert lock_redis.get(pipeline.RUN_LOCK_KEY) == new_owner


def test_refresh_extends_only_the_owners_lock(lock_redis):
    token = pipeline.acquire_run_lock()
    lock_redis.expire(pipeline.RUN_LOCK_KEY, 5)

    assert pipeline.refresh_run_lock("someone-else") is False
    assert lock_redis.ttl(pipeline.RUN_LOCK_KEY) <= 5
    assert pipeline.refresh_run_lock(token) is True
    assert lock_redis.ttl(pipeline.RUN_LOCK_KEY) > 5


def test_release_does_not_delete_another_owners_lock(lock_redis):
    first = pipeline.acquire_run_lock()
    _let_lock_expire(lock_redis)
    second = pipeline.acquire_run_lock()

    assert pipeline.release_run_lock(first) is False
    assert lock_redis.get(pipeline.RUN_LOCK_KEY) == second
    assert pipeline.run_in_progress() is True


def test_a_legacy_three_hour_lock_is_cleared(lock_redis):
    lock_redis.set(pipeline.RUN_LOCK_KEY, "2026-09-29T22:00:00+00:00", ex=3 * 3600)

    token = pipeline.acquire_run_lock()

    assert token
    assert lock_redis.get(pipeline.RUN_LOCK_KEY) == token
    assert lock_redis.ttl(pipeline.RUN_LOCK_KEY) <= pipeline.RUN_LOCK_TTL_SECONDS
