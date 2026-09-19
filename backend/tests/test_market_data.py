import fakeredis
import pytest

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
