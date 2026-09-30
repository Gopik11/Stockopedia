import json
from datetime import date

import fakeredis
import pytest
from sqlalchemy import select

from app.core.exceptions import ExternalServiceError
from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from app.hidden_gems import fetch, pipeline, sentiment
from app.hidden_gems.universe import Candidate

SCAN_DATE = date(2026, 10, 3)
# symbol -> (sector, revenue growth, institutional %)
SYMBOLS = {
    "AAA": ("Technology", 0.40, 0.20),
    "BBB": ("Technology", 0.25, 0.45),
    "CCC": ("Technology", 0.05, 0.85),
    "DDD": ("Healthcare", 0.30, 0.30),
    "EEE": ("Healthcare", 0.10, 0.65),
    "FFF": ("Healthcare", -0.05, 0.90),
    "GGG": ("Energy", 0.15, 0.50),
    "HHH": ("Energy", 0.02, 0.70),
    "III": ("Energy", 0.20, 0.25),
    "JJJ": ("Industrials", 0.12, 0.40),
    "KKK": ("Industrials", 0.08, 0.55),
    "LLL": ("Industrials", -0.10, 0.95),
}


def _candidate(symbol: str) -> Candidate:
    return Candidate(
        symbol=symbol, name=f"{symbol} Corp", exchange="NASDAQ", market_cap=1.5e9, price=30.0,
        avg_volume=500_000, ma50=29.0, ma200=27.0, change_52w_pct=10.0,
    )


@pytest.fixture
def calls():
    return {"statements": [], "insider": [], "headlines": [], "llm": 0}


@pytest.fixture
def fake_sources(monkeypatch, calls):
    from app.market_data import cache

    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis(decode_responses=True))
    monkeypatch.setattr(pipeline, "screen_universe", lambda *args, limit=None: [_candidate(s) for s in SYMBOLS])

    def fake_info(symbol, scan_key):
        if symbol == "KKK":
            raise ExternalServiceError("yfinance blocked")
        sector, growth, held = SYMBOLS[symbol]
        return {
            "sector": sector, "industry": f"{sector} Industry", "market_cap": 1.5e9,
            "revenue_growth": growth, "earnings_growth": growth, "roe": growth / 2, "profit_margin": 0.1,
            "operating_margin": 0.12, "debt_to_equity": 40.0, "peg_ratio": 1.2, "trailing_pe": 18.0,
            "price_to_sales": 2.5, "ev_to_ebitda": 10.0, "beta": 1.1, "free_cash_flow": 1e7,
            "institutional_pct": held,
        }

    def fake_prices(symbol):
        growth = SYMBOLS[symbol][1]
        return {
            "return_1m": growth / 4, "return_3m": growth / 2, "return_6m": growth, "return_1y": growth,
            "ma20": 29.5, "atr_pct": 0.02, "volume_ratio": 1.3, "last_close": 30.0, "price_points": 250,
        }

    def fake_statements(symbol):
        calls["statements"].append(symbol)
        return {"revenue_cagr_3y": SYMBOLS[symbol][1], "fcf_growth": 0.1, "roce": 0.15, "eps_change_3y": 0.2}

    def fake_insider(symbol):
        calls["insider"].append(symbol)
        return {"insider_buys_6m": 2, "insider_sells_6m": 0}

    def fake_headlines(symbol, limit):
        calls["headlines"].append(symbol)
        return [f"{symbol} wins a major contract"]

    def fake_llm(system, user, max_tokens):
        calls["llm"] += 1
        tickers = [line[:-1] for line in user.splitlines() if line.endswith(":") and line[:-1].isupper()]
        return json.dumps(
            [{"symbol": t, "score": 0.5, "rationale": "contract win", "flags": ["partnership", "made_up_flag"]} for t in tickers]
        )

    monkeypatch.setattr(fetch, "fetch_info", fake_info)
    monkeypatch.setattr(fetch, "fetch_price_metrics", fake_prices)
    monkeypatch.setattr(fetch, "fetch_statements", fake_statements)
    monkeypatch.setattr(fetch, "fetch_insider_activity", fake_insider)
    monkeypatch.setattr(fetch, "fetch_headlines", fake_headlines)
    monkeypatch.setattr(sentiment, "call_anthropic", fake_llm)


def _rows(db_session, scan_date=SCAN_DATE) -> list[HiddenGem]:
    scan = db_session.scalar(select(HiddenGemScan).where(HiddenGemScan.scan_date == scan_date))
    return list(db_session.scalars(select(HiddenGem).where(HiddenGem.scan_id == scan.id).order_by(HiddenGem.rank)))


def test_scan_stores_every_symbol_and_only_finalists_get_stage_three(db_session, fake_sources, calls):
    count = pipeline.HiddenGemsPipeline(db_session, rate_limit_seconds=0).run(scan_date=SCAN_DATE, finalists=5)

    assert count == len(SYMBOLS)
    rows = _rows(db_session)
    assert len(rows) == len(SYMBOLS)
    finalists = [row for row in rows if row.is_finalist]
    assert len(finalists) == 5
    assert sorted(calls["statements"]) == sorted(row.ticker for row in finalists)
    assert set(calls["headlines"]) == {row.ticker for row in finalists} | {"SPY"}
    assert calls["llm"] == 1  # 5 finalists + SPY fit in one batch
    # Finalists are ranked ahead of everyone else, each group by score.
    assert [row.rank for row in rows] == list(range(1, len(SYMBOLS) + 1))
    assert all(row.is_finalist for row in rows[:5])
    assert [r.hidden_gem_score for r in finalists] == sorted((r.hidden_gem_score for r in finalists), reverse=True)

    top = finalists[0]
    assert top.company_sentiment == 0.5
    assert "made_up_flag" not in json.dumps(top.inputs)
    assert top.inputs["headline_flags"] == ["partnership"]
    scan = db_session.scalar(select(HiddenGemScan).where(HiddenGemScan.scan_date == SCAN_DATE))
    assert (scan.status, scan.universe_size, scan.finalists) == ("complete", len(SYMBOLS), 5)


def test_one_symbols_failure_is_recorded_not_fatal(db_session, fake_sources):
    pipeline.HiddenGemsPipeline(db_session, rate_limit_seconds=0).run(scan_date=SCAN_DATE, finalists=5)

    kkk = next(row for row in _rows(db_session) if row.ticker == "KKK")
    assert kkk.sector == "Unknown"
    assert any("Fundamentals unavailable" in note for note in kkk.assumptions)
    assert kkk.score_f == 5.0


def test_same_day_rerun_replaces_the_scan(db_session, fake_sources):
    runner = pipeline.HiddenGemsPipeline(db_session, rate_limit_seconds=0)
    runner.run(scan_date=SCAN_DATE, finalists=5)
    runner.run(scan_date=SCAN_DATE, finalists=5)

    scans = db_session.scalars(select(HiddenGemScan).where(HiddenGemScan.scan_date == SCAN_DATE)).all()
    assert len(scans) == 1
    assert len(_rows(db_session)) == len(SYMBOLS)


def test_sentiment_delta_is_measured_against_the_previous_scan(db_session, fake_sources, monkeypatch):
    runner = pipeline.HiddenGemsPipeline(db_session, rate_limit_seconds=0)
    runner.run(scan_date=date(2026, 9, 26), finalists=5)
    first = {row.ticker: row for row in _rows(db_session, date(2026, 9, 26))}
    assert all(row.sentiment_delta is None for row in first.values())

    def warmer_llm(system, user, max_tokens):
        tickers = [line[:-1] for line in user.splitlines() if line.endswith(":") and line[:-1].isupper()]
        return json.dumps([{"symbol": t, "score": 0.8, "rationale": "raised guidance", "flags": []} for t in tickers])

    monkeypatch.setattr(sentiment, "call_anthropic", warmer_llm)
    runner.run(scan_date=SCAN_DATE, finalists=5)

    second = [row for row in _rows(db_session) if row.is_finalist]
    common = [row for row in second if first[row.ticker].company_sentiment is not None]
    assert common, "expected finalists scored in both scans"
    for row in common:
        assert row.sentiment_delta == pytest.approx(0.3)


def test_a_failed_screen_marks_the_scan_failed(db_session, fake_sources, monkeypatch):
    def broken(*args, limit=None):
        raise ExternalServiceError("Equity screener failed at offset 0: 429")

    monkeypatch.setattr(pipeline, "screen_universe", broken)
    with pytest.raises(ExternalServiceError):
        pipeline.HiddenGemsPipeline(db_session, rate_limit_seconds=0).run(scan_date=SCAN_DATE)

    scan = db_session.scalar(select(HiddenGemScan).where(HiddenGemScan.scan_date == SCAN_DATE))
    assert scan.status == "failed"
    assert scan.finished_at is not None
