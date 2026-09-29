import fakeredis
import pytest

from app.core.exceptions import ExternalServiceError
from app.live_data import fetch_fundamentals


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    fake_client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", fake_client)
    yield fake_client


class FakeTicker:
    def __init__(self, info: dict) -> None:
        self._info = info

    def get_info(self) -> dict:
        return self._info


def test_get_fundamentals_extracts_and_caches(monkeypatch):
    call_count = {"count": 0}

    def fake_ticker(symbol):
        call_count["count"] += 1
        return FakeTicker({
            "marketCap": 4_900_000_000_000,
            "trailingPE": 38.6,
            "dividendYield": 0.32,
            "priceToBook": 52.1,
            "trailingEps": 6.13,
        })

    monkeypatch.setattr(fetch_fundamentals.yf, "Ticker", fake_ticker)

    first = fetch_fundamentals.get_fundamentals("aapl")
    second = fetch_fundamentals.get_fundamentals("AAPL")

    assert call_count["count"] == 1  # second call served from cache
    assert first["symbol"] == "AAPL"
    assert first["market_cap"] == 4_900_000_000_000
    assert first["trailing_pe"] == 38.6
    assert first["dividend_yield_pct"] == 0.32
    assert first["price_to_book"] == 52.1
    assert first["trailing_eps"] == 6.13
    assert second == first


def test_get_fundamentals_includes_quality_and_leverage_ratios(monkeypatch):
    monkeypatch.setattr(
        fetch_fundamentals.yf,
        "Ticker",
        lambda symbol: FakeTicker({
            "returnOnEquity": 1.52, "returnOnAssets": 0.23, "profitMargins": 0.24,
            "debtToEquity": 187.2, "trailingPegRatio": 2.1, "beta": 1.1,
        }),
    )
    result = fetch_fundamentals.get_fundamentals("AAPL")
    assert result["roe"] == 1.52
    assert result["roa"] == 0.23
    assert result["profit_margin"] == 0.24
    assert result["debt_to_equity"] == 187.2
    assert result["peg_ratio"] == 2.1  # falls back to trailingPegRatio when pegRatio is absent
    assert result["beta"] == 1.1


def test_get_fundamentals_handles_missing_fields(monkeypatch):
    monkeypatch.setattr(fetch_fundamentals.yf, "Ticker", lambda symbol: FakeTicker({}))

    result = fetch_fundamentals.get_fundamentals("ZZZZ")
    assert result["market_cap"] is None
    assert result["trailing_pe"] is None
    assert result["dividend_yield_pct"] is None
    assert result["price_to_book"] is None
    assert result["trailing_eps"] is None


def test_get_fundamentals_raises_external_service_error_on_failure(monkeypatch):
    def raising_ticker(symbol):
        raise RuntimeError("network error")

    monkeypatch.setattr(fetch_fundamentals.yf, "Ticker", raising_ticker)

    with pytest.raises(ExternalServiceError):
        fetch_fundamentals.get_fundamentals("AAPL")
