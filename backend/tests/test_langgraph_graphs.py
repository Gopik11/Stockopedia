"""LangGraph analysis graphs, run against the test database with seeded data:
every statement in their output must come from real computed numbers."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.ai.graphs.hidden_gems import hidden_gems_graph
from app.ai.graphs.holdings_analysis import holdings_analysis_graph
from app.ai.graphs.weekly_report import weekly_report_graph
from app.db.models.hidden_gem import HiddenGem, HiddenGemScan
from app.db.models.price_history import PriceHistory
from app.db.models.stock_signal import StockSignal
from app.portfolio import crud
from app.portfolio import signals as sig
from app.predictive import regime_detection


def _config(db, thread):
    return {"configurable": {"thread_id": thread, "db": db}}


def _seed_prices(db, symbol, closes):
    instrument = crud.get_or_create_instrument(db, symbol)
    end = date.today()
    for i, close in enumerate(closes):
        db.add(PriceHistory(instrument_id=instrument.id, price_date=end - timedelta(days=len(closes) - 1 - i),
                            close_price=close, high_price=close * 1.01, low_price=close * 0.99, volume=100_000))
    db.commit()


def _uptrend():
    base = [100 * 1.002 ** i for i in range(200)]
    return base + [base[-1] * 1.01 ** j for j in range(1, 61)]


@pytest.fixture(autouse=True)
def no_fundamentals_network(monkeypatch):
    monkeypatch.setattr(sig, "fetch_trailing_pe", lambda symbol: {"UPCO": 30.0, "PEER": 20.0, "PEER2": 25.0}.get(symbol))


def _holdings_input(symbol, account_id=None):
    return {"symbol": symbol, "account_id": account_id, "current_step": "start", "messages": [], "technical_signals": [], "badges": []}


def test_holdings_analysis_uses_the_shared_signal_engine(db_session, market):
    market("US")
    _seed_prices(db_session, "UPCO", _uptrend())
    _seed_prices(db_session, "SPY", _uptrend())

    result = holdings_analysis_graph.invoke(_holdings_input("UPCO"), config=_config(db_session, "t-up"))

    assert result["current_step"] == "complete"
    closes = _uptrend()
    assert result["volatility_band"] == sig.volatility(closes)["band"]  # same band as Holdings shows
    types = {s["type"] for s in result["technical_signals"]}
    assert {"momentum", "volatility", "trend", "range"} <= types
    summary = result["plain_english_summary"]
    assert "Momentum: Strengthening" in summary and "200-day average" in summary
    assert "Market: S&P 500 (SPY)" in summary  # regime computed from the benchmark
    assert "Valuation: Trailing P/E 30.0" in summary
    assert "do not imply any particular action" in summary
    labels = {b["label"] for b in result["badges"]}
    assert "Strengthening" in labels and any(label.startswith("20d: +") for label in labels)


def test_valuation_is_compared_with_the_accounts_own_holdings(client, db_session, market):
    from tests.test_tax_router import _buy

    market("US")
    account = client.post("/portfolio/accounts", json={"name": "Peers"}).json()["id"]
    for symbol in ("UPCO", "PEER", "PEER2"):
        _buy(client, account, symbol, 1, 10.0, "2026-01-05")
    _seed_prices(db_session, "UPCO", _uptrend())

    result = holdings_analysis_graph.invoke(_holdings_input("UPCO", account), config=_config(db_session, "t-peers"))
    assert "Trailing P/E 30.0 vs portfolio median 25.0 (+20%)" in result["valuation_context"]


def test_no_made_up_context_when_data_is_missing(db_session, market):
    market("US")
    result = holdings_analysis_graph.invoke(_holdings_input("NODATA"), config=_config(db_session, "t-none"))
    assert result["plain_english_summary"] == "NODATA: no stored price history yet — fetch prices on Holdings to analyse it."
    assert result["valuation_context"] is None and result["regime"] is None and result["volatility_band"] is None
    for phrase in ("appears reasonable", "risk-on"):
        assert phrase not in result["plain_english_summary"]


def test_stored_stock_signals_reading_is_included(db_session, market):
    market("US")
    _seed_prices(db_session, "UPCO", _uptrend())
    db_session.add(StockSignal(
        run_date=date(2026, 11, 20), symbol="UPCO", company_name="Up Co", sector="Technology", rank=1,
        financial_score=6, trend_score_day=6, trend_score_week=7, trend_score_month=6, sector_score=5, sentiment_score=5,
        composite_day=70, composite_week=72.5, composite_month=70, direction_day="Likely Up", direction_week="Likely Up",
        direction_month="Likely Up", key_reasons=[], assumptions=[], inputs={}, universe_as_of="2026-11-20",
        engine_version="stock-signals-v1", computed_at=datetime(2026, 11, 20, 22, tzinfo=timezone.utc),
    ))
    db_session.commit()
    result = holdings_analysis_graph.invoke(_holdings_input("UPCO"), config=_config(db_session, "t-ss"))
    assert "week direction 'Likely Up', composite 72.5" in result["plain_english_summary"]


def _stock_signal(symbol, inputs, sentiment_score=5):
    return StockSignal(
        run_date=date(2026, 11, 20), symbol=symbol, company_name="Up Co", sector="Technology", rank=1,
        financial_score=6, trend_score_day=6, trend_score_week=7, trend_score_month=6, sector_score=5,
        sentiment_score=sentiment_score, composite_day=70, composite_week=72.5, composite_month=70,
        direction_day="Likely Up", direction_week="Likely Up", direction_month="Likely Up", key_reasons=[],
        assumptions=[], inputs=inputs, universe_as_of="2026-11-20", engine_version="stock-signals-v1",
        computed_at=datetime(2026, 11, 20, 22, tzinfo=timezone.utc),
    )


def test_stock_regime_comes_from_the_regime_detector(db_session, market):
    market("US")
    closes = _uptrend()
    _seed_prices(db_session, "UPCO", closes)

    result = holdings_analysis_graph.invoke(_holdings_input("UPCO"), config=_config(db_session, "t-regime"))

    history = closes[-252:]
    expected = regime_detection.classify_regime(history)
    details = result["regime_details"]
    assert details["label"] == expected["label"]
    assert details["volatility_ratio"] == round(expected["volatility_ratio"], 2)
    assert details["volatility_state"] == regime_detection.two_state_markov_switching(history)["current_state"]
    assert details["kalman_direction"] == regime_detection.kalman_trend(history[-21:])["direction"] == "up"
    assert details["sessions_used"] == 252
    assert "Its own price behaviour:" in result["plain_english_summary"]
    assert {"label": f"Regime: {expected['label']}", "type": "regime"} in result["badges"]


def test_short_history_gives_no_regime(db_session, market):
    market("US")
    _seed_prices(db_session, "NEWCO", [100.0 + i for i in range(20)])
    result = holdings_analysis_graph.invoke(_holdings_input("NEWCO"), config=_config(db_session, "t-short"))
    assert result["regime_details"] is None
    assert "price behaviour" not in result["plain_english_summary"]
    assert not any(b["type"] == "regime" for b in result["badges"])


def test_headline_sentiment_uses_the_companys_own_score(db_session, market):
    market("US")
    _seed_prices(db_session, "UPCO", _uptrend())
    db_session.add(_stock_signal("UPCO", {"company_sentiment": 0.42}, sentiment_score=6.3))
    db_session.commit()
    result = holdings_analysis_graph.invoke(_holdings_input("UPCO"), config=_config(db_session, "t-sent"))
    summary = result["plain_english_summary"]
    assert "Headline sentiment (LLM-scored, 2026-11-20): positive for the company (+0.42" in summary
    assert "6.3/10 blended with sector and market headlines" in summary
    assert {"label": "Headlines: positive", "type": "sentiment"} in result["badges"]


def test_no_scored_headlines_is_not_reported_as_neutral(db_session, market):
    market("US")
    _seed_prices(db_session, "UPCO", _uptrend())
    db_session.add(_stock_signal("UPCO", {"company_sentiment": None}))  # stored score falls back to a neutral 5
    db_session.commit()
    result = holdings_analysis_graph.invoke(_holdings_input("UPCO"), config=_config(db_session, "t-nosent"))
    assert "sentiment" not in result["plain_english_summary"].lower()
    assert result["sentiment_note"] is None


def test_hidden_gems_reads_the_latest_complete_scan(db_session):
    old = HiddenGemScan(scan_date=date(2026, 10, 1), frequency="weekly", universe_size=3, finalists=1,
                        started_at=datetime(2026, 10, 1, tzinfo=timezone.utc), engine_version="v1", status="complete")
    new = HiddenGemScan(scan_date=date(2026, 11, 15), frequency="weekly", universe_size=3, finalists=2,
                        started_at=datetime(2026, 11, 15, tzinfo=timezone.utc), engine_version="v1", status="complete")
    running = HiddenGemScan(scan_date=date(2026, 11, 22), frequency="weekly", universe_size=3, finalists=0,
                            started_at=datetime(2026, 11, 22, tzinfo=timezone.utc), engine_version="v1", status="running")
    db_session.add_all([old, new, running])
    db_session.flush()
    for scan, ticker, rank, score in ((old, "OLD1", 1, 90.0), (new, "GEM2", 2, 71.234), (new, "GEM1", 1, 82.0)):
        db_session.add(HiddenGem(
            scan_id=scan.id, rank=rank, ticker=ticker, company_name=f"{ticker} Inc", exchange="NASDAQ", sector="Tech",
            industry="Software", market_cap=1e9, market_cap_category="small", hidden_gem_score=score,
            label="Moderate hidden gem candidate", score_f=6, score_g=6, score_v=6, score_m=6, score_s=6, score_n=6,
            score_i=6, score_r=6, key_drivers=["Revenue growth top decile", "Low debt"], risk_notes=[], assumptions=[],
            inputs={}, is_finalist=True,
        ))
    db_session.commit()

    result = hidden_gems_graph.invoke({"current_step": "start", "messages": [], "candidates": [], "scored_results": [], "explanations": []},
                                      config=_config(db_session, "t-gems"))

    assert [r["symbol"] for r in result["ranked_results"]] == ["GEM1", "GEM2"]  # latest complete scan, by rank
    assert result["ranked_results"][1]["score"] == 71.2
    assert result["explanations"][0].startswith("GEM1 (rank 1, scan of 2026-11-15)")
    assert "EXAMPLE" not in str(result)


def test_hidden_gems_with_no_scan_returns_nothing_rather_than_samples(db_session):
    result = hidden_gems_graph.invoke({"current_step": "start", "messages": [], "candidates": [], "scored_results": [], "explanations": []},
                                      config=_config(db_session, "t-empty"))
    assert result["ranked_results"] == [] and result["explanations"] == []


def test_weekly_report_for_a_missing_account_says_so(db_session):
    result = weekly_report_graph.invoke({"account_id": 999999, "current_step": "start", "messages": []}, config=_config(db_session, "t-missing"))
    assert result["narrative"] == "No report: the account wasn't found."


def test_weekly_report_narrates_the_accounts_real_numbers(client, db_session, market):
    from tests.test_tax_router import _buy, _sell

    market("US")
    account = client.post("/portfolio/accounts", json={"name": "Weekly"}).json()["id"]
    _buy(client, account, "UPCO", 10, 100.0, "2026-01-05")
    _buy(client, account, "DOWNCO", 10, 300.0, "2026-01-05")
    _buy(client, account, "SOLD", 5, 50.0, "2026-01-05")
    _sell(client, account, "SOLD", 5, 60.0, (date.today() - timedelta(days=3)).isoformat())  # +50 realized this year
    _seed_prices(db_session, "UPCO", _uptrend())  # last close well above 100
    _seed_prices(db_session, "DOWNCO", [300.0 * 0.998 ** i for i in range(260)])
    _seed_prices(db_session, "SPY", _uptrend())

    result = weekly_report_graph.invoke({"account_id": account, "current_step": "start", "messages": []}, config=_config(db_session, "t-weekly"))

    metrics, narrative = result["portfolio_metrics"], result["narrative"]
    assert metrics["positions_count"] == 2 and metrics["realized_total"] == 50.0
    assert narrative.startswith("Weekly: 2 position(s) worth")
    assert "Largest gains: UPCO +" in narrative and "Largest losses: DOWNCO -" in narrative
    assert f"Realized in {date.today().year}: +50.00" in narrative
    assert "Market: Risk-on" in narrative
    assert "Neutral" not in narrative and "placeholder" not in narrative.lower()
    assert narrative.endswith("Descriptive only; no recommendations are made.")
