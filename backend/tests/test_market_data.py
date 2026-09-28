import fakeredis
import pytest

from app.live_data import fetch_fundamentals, fetch_news
from app.market_data import cache, service
from app.market_data.schemas import PriceResponse


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    fake_client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", fake_client)
    yield fake_client


class DummyResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


def test_get_price_uses_cache_on_second_call(monkeypatch):
    call_count = {"count": 0}

    def fake_get(url, params=None, timeout=None):
        call_count["count"] += 1
        return DummyResponse({"price": 123.45, "currency": "USD"})

    monkeypatch.setattr(service.httpx, "get", fake_get)

    first = service.get_price("aapl")
    second = service.get_price("AAPL")

    assert call_count["count"] == 1
    assert isinstance(first, PriceResponse)
    assert first.price == 123.45
    assert second.price == 123.45


def test_get_fx_rate_fetches_and_caches(monkeypatch):
    call_count = {"count": 0}

    def fake_get(url, params=None, timeout=None):
        call_count["count"] += 1
        return DummyResponse({"rate": 1.08})

    monkeypatch.setattr(service.httpx, "get", fake_get)

    first = service.get_fx_rate("eur", "usd")
    second = service.get_fx_rate("EUR", "USD")

    assert call_count["count"] == 1
    assert first.rate == 1.08
    assert second.rate == 1.08


class _FakeTicker:
    def __init__(self, info: dict) -> None:
        self._info = info

    def get_info(self) -> dict:
        return self._info


def test_get_fundamentals_endpoint_returns_real_yfinance_fields(client, monkeypatch):
    monkeypatch.setattr(
        fetch_fundamentals.yf,
        "Ticker",
        lambda symbol: _FakeTicker(
            {"marketCap": 4_900_000_000_000, "trailingPE": 38.6, "dividendYield": 0.32, "priceToBook": 52.1, "trailingEps": 6.13}
        ),
    )

    response = client.get("/market_data/fundamentals/AAPL")

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "AAPL"
    assert body["market_cap"] == 4_900_000_000_000
    assert body["trailing_pe"] == 38.6
    assert body["price_to_book"] == 52.1
    assert body["trailing_eps"] == 6.13
    assert body["dividend_yield_pct"] == 0.32


def test_get_fundamentals_endpoint_degrades_honestly_for_missing_fields(client, monkeypatch):
    monkeypatch.setattr(fetch_fundamentals.yf, "Ticker", lambda symbol: _FakeTicker({}))

    response = client.get("/market_data/fundamentals/ZZZZ")

    assert response.status_code == 200
    body = response.json()
    assert body["market_cap"] is None
    assert body["trailing_pe"] is None
    assert body["price_to_book"] is None
    assert body["trailing_eps"] is None
    assert body["dividend_yield_pct"] is None


class _FakeNewsTicker:
    def __init__(self, news: list[dict]) -> None:
        self.news = news


def test_get_news_endpoint_returns_real_headlines(client, monkeypatch):
    monkeypatch.setattr(
        fetch_news.yf,
        "Ticker",
        lambda symbol: _FakeNewsTicker(
            [
                {
                    "id": "abc123",
                    "content": {
                        "title": "Real Headline",
                        "summary": "A real summary.",
                        "pubDate": "2026-01-01T00:00:00Z",
                        "provider": {"displayName": "Reuters"},
                        "canonicalUrl": {"url": "https://example.com/a"},
                    },
                }
            ]
        ),
    )

    response = client.get("/market_data/news/AAPL")

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "AAPL"
    assert len(body["items"]) == 1
    assert body["items"][0]["title"] == "Real Headline"
    assert body["items"][0]["publisher"] == "Reuters"
    assert body["items"][0]["url"] == "https://example.com/a"


def test_get_news_endpoint_returns_empty_list_when_no_news(client, monkeypatch):
    monkeypatch.setattr(fetch_news.yf, "Ticker", lambda symbol: _FakeNewsTicker([]))

    response = client.get("/market_data/news/ZZZZ")

    assert response.status_code == 200
    assert response.json()["items"] == []
