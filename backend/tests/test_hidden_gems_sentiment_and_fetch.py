from datetime import date, datetime, timedelta, timezone

import fakeredis
import pandas as pd
import pytest

from app.core.exceptions import ExternalServiceError
from app.hidden_gems import fetch, sentiment

SCAN_DATE = date(2026, 10, 3)


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    monkeypatch.setattr(cache, "redis_client", fakeredis.FakeRedis(decode_responses=True))


def test_parse_keeps_only_allowed_flags_and_clamps_scores():
    parsed = sentiment.parse_response(
        '```json\n[{"symbol": "abc", "score": 3, "rationale": "FDA approval", '
        '"flags": ["approval", "Litigation", "to_the_moon"]}]\n```'
    )
    read = parsed["ABC"]
    assert read.score == 1.0
    assert read.flags == ["approval", "litigation"]


def test_llm_failure_leaves_symbols_unscored_without_raising(monkeypatch):
    def failing(system, user, max_tokens):
        raise ExternalServiceError("ANTHROPIC_API_KEY is not set")

    monkeypatch.setattr(sentiment, "call_anthropic", failing)
    scored, notes = sentiment.score_headlines({"ABC": ["ABC signs deal"], "XYZ": []}, SCAN_DATE)
    assert scored == {}
    assert len(notes) == 1 and "unavailable" in notes[0]


def test_results_are_cached_per_scan_date(monkeypatch):
    calls = {"count": 0}

    def fake(system, user, max_tokens):
        calls["count"] += 1
        return '[{"symbol": "ABC", "score": 0.4, "rationale": "deal", "flags": ["partnership"]}]'

    monkeypatch.setattr(sentiment, "call_anthropic", fake)
    first, _ = sentiment.score_headlines({"ABC": ["ABC signs deal"]}, SCAN_DATE)
    second, _ = sentiment.score_headlines({"ABC": ["ABC signs deal"]}, SCAN_DATE)
    assert calls["count"] == 1
    assert second["ABC"].flags == first["ABC"].flags == ["partnership"]


def test_price_metrics_from_ohlcv_rows():
    rows = [
        {"close": 100.0 + i, "high": 101.0 + i, "low": 99.0 + i, "volume": 1000 if i < 240 else 3000}
        for i in range(250)
    ]
    metrics = fetch.price_metrics(rows)
    assert metrics["return_1m"] == pytest.approx(349 / 328 - 1)
    assert metrics["return_1y"] == pytest.approx(349 / 100 - 1)
    assert metrics["ma20"] == pytest.approx(sum(range(330, 350)) / 20)
    assert metrics["atr_pct"] == pytest.approx(2.0 / 349)
    assert metrics["volume_ratio"] > 1.2


def test_price_metrics_with_short_history_are_none_not_invented():
    metrics = fetch.price_metrics([{"close": 10.0, "high": 10.5, "low": 9.5, "volume": 100}] * 5)
    assert metrics["return_1m"] is None and metrics["return_3m"] is None
    assert metrics["ma20"] is None and metrics["atr_pct"] is None and metrics["volume_ratio"] is None


class _FakeTicker:
    def __init__(self, symbol):
        years = pd.to_datetime(["2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31"])
        self.income = pd.DataFrame(
            {y: v for y, v in zip(years, [[200.0, 4.0, 40.0], [150.0, 3.0, 30.0], [120.0, 2.0, 20.0], [100.0, 1.0, 10.0]])},
            index=["TotalRevenue", "DilutedEPS", "EBIT"],
        )
        self.balance = pd.DataFrame({years[0]: [300.0, 100.0]}, index=["TotalAssets", "CurrentLiabilities"])
        self.cashflow = pd.DataFrame({years[0]: [30.0], years[1]: [20.0]}, index=["FreeCashFlow"])

    def get_income_stmt(self, freq):
        return self.income

    def get_balance_sheet(self, freq):
        return self.balance

    def get_cashflow(self, freq):
        return self.cashflow

    def get_insider_transactions(self):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        return pd.DataFrame(
            {
                "Text": ["Purchase at price 10 per share.", "Sale at price 12 per share.",
                         "Purchase at price 9 per share.", "Stock Award(Grant) at price 0",
                         "Purchase at price 5 per share."],
                "Start Date": [now - timedelta(days=10), now - timedelta(days=20), now - timedelta(days=40),
                               now - timedelta(days=5), now - timedelta(days=400)],
            }
        )


def test_statements_compute_cagr_fcf_growth_and_roce(monkeypatch):
    monkeypatch.setattr(fetch.yf, "Ticker", _FakeTicker)
    result = fetch.fetch_statements("ABC")
    assert result["revenue_cagr_3y"] == pytest.approx(2 ** (1 / 3) - 1)
    assert result["eps_change_3y"] == pytest.approx(3.0)
    assert result["fcf_growth"] == pytest.approx(0.5)
    assert result["roce"] == pytest.approx(40 / 200)
    assert result["financial_period_ends"] == [
        "2025-12-31", "2024-12-31", "2023-12-31", "2022-12-31"
    ]
    assert result["financial_period_basis"] == "provider_statement_period_end"


def test_statement_period_dates_ignore_invalid_and_duplicate_columns(monkeypatch):
    class PeriodTicker(_FakeTicker):
        def __init__(self, symbol):
            super().__init__(symbol)
            self.income.columns = [
                pd.Timestamp("2025-12-31"),
                pd.Timestamp("2024-12-31"),
                pd.Timestamp("2025-12-31"),  # duplicate provider period
                "not-a-date",  # malformed provider period
            ]

    monkeypatch.setattr(fetch.yf, "Ticker", PeriodTicker)
    result = fetch.fetch_statements("ABC")
    assert result["financial_period_ends"] == ["2025-12-31", "2024-12-31"]


def test_insider_activity_counts_open_market_trades_in_the_last_six_months(monkeypatch):
    monkeypatch.setattr(fetch.yf, "Ticker", _FakeTicker)
    assert fetch.fetch_insider_activity("ABC") == {"insider_buys_6m": 2, "insider_sells_6m": 1}


def test_statement_fetch_failure_raises_external_service_error(monkeypatch):
    class Broken:
        def __init__(self, symbol):
            pass

        def get_income_stmt(self, freq):
            raise RuntimeError("rate limited")

    monkeypatch.setattr(fetch.yf, "Ticker", Broken)
    with pytest.raises(ExternalServiceError):
        fetch.fetch_statements("ABC")


def test_fetch_info_turns_text_numbers_into_none_and_keeps_text_fields(monkeypatch):
    # Yahoo sends some numbers as text — trailingPE "Infinity" crashed the
    # first real scan when it reached a `value <= 0` comparison.
    class TextyTicker:
        def __init__(self, symbol):
            pass

        def get_info(self):
            return {
                "sector": " Technology ", "industry": "Semiconductors", "longName": "Texty Systems",
                "trailingPE": "Infinity", "priceToSalesTrailing12Months": "N/A",
                "pegRatio": None, "trailingPegRatio": "1.4", "beta": float("nan"),
                "marketCap": 1_500_000_000, "heldPercentInstitutions": True,
            }

    monkeypatch.setattr(fetch.yf, "Ticker", TextyTicker)
    info = fetch.fetch_info("TXT", "2026-10-03")
    assert info["company_name"] == "Texty Systems"
    assert info["sector"] == "Technology" and info["industry"] == "Semiconductors"
    assert info["trailing_pe"] is None
    assert info["price_to_sales"] is None
    assert info["peg_ratio"] == 1.4
    assert info["beta"] is None
    assert info["institutional_pct"] is None
    assert info["market_cap"] == 1_500_000_000
    # Listing provenance is intentionally textual; numeric research fields
    # must still reject provider strings such as "Infinity" and "N/A".
    metadata_fields = {"provider_symbol", "exchange", "currency", "quote_type", "provider"}
    assert info["provider_symbol"] == "TXT"
    assert info["provider"] == "Yahoo Finance via yfinance adapter"
    assert not any(
        isinstance(value, str) for key, value in info.items()
        if key not in {"sector", "industry", "company_name"} | metadata_fields
    )


def test_fetch_info_missing_text_fields_are_none(monkeypatch):
    class Bare:
        def __init__(self, symbol):
            pass

        def get_info(self):
            return {"marketCap": 5e8}

    monkeypatch.setattr(fetch.yf, "Ticker", Bare)
    info = fetch.fetch_info("BARE", "2026-10-03")
    assert info["sector"] is None and info["industry"] is None
