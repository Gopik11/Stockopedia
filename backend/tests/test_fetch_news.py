import fakeredis
import pytest

from app.core.exceptions import ExternalServiceError
from app.live_data import fetch_news


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    fake_client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", fake_client)
    yield fake_client


class FakeTicker:
    def __init__(self, news: list[dict]) -> None:
        self.news = news


def _raw_item(item_id="abc123", title="Real Headline", url="https://example.com/a", publisher="Reuters", pub_date="2026-01-01T00:00:00Z"):
    return {
        "id": item_id,
        "content": {
            "title": title,
            "summary": "A real summary.",
            "pubDate": pub_date,
            "provider": {"displayName": publisher},
            "canonicalUrl": {"url": url},
        },
    }


def test_get_news_extracts_and_caches(monkeypatch):
    call_count = {"count": 0}

    def fake_ticker(symbol):
        call_count["count"] += 1
        return FakeTicker([_raw_item()])

    monkeypatch.setattr(fetch_news.yf, "Ticker", fake_ticker)

    first = fetch_news.get_news("aapl")
    second = fetch_news.get_news("AAPL")

    assert call_count["count"] == 1  # second call served from cache
    assert first == second
    assert len(first) == 1
    assert first[0]["id"] == "abc123"
    assert first[0]["title"] == "Real Headline"
    assert first[0]["publisher"] == "Reuters"
    assert first[0]["url"] == "https://example.com/a"
    assert first[0]["published_at"] == "2026-01-01T00:00:00Z"


def test_get_news_skips_items_with_no_title_or_url(monkeypatch):
    monkeypatch.setattr(
        fetch_news.yf,
        "Ticker",
        lambda symbol: FakeTicker(
            [
                _raw_item(item_id="good"),
                {"id": "no-title", "content": {"canonicalUrl": {"url": "https://example.com/b"}}},
                {"id": "no-url", "content": {"title": "Headline with no link"}},
            ]
        ),
    )

    result = fetch_news.get_news("AAPL")

    assert len(result) == 1
    assert result[0]["id"] == "good"


def test_get_news_respects_limit(monkeypatch):
    monkeypatch.setattr(
        fetch_news.yf,
        "Ticker",
        lambda symbol: FakeTicker([_raw_item(item_id=str(i), url=f"https://example.com/{i}") for i in range(20)]),
    )

    result = fetch_news.get_news("AAPL", limit=3)

    assert len(result) == 3


def test_get_news_handles_empty_result(monkeypatch):
    monkeypatch.setattr(fetch_news.yf, "Ticker", lambda symbol: FakeTicker([]))

    result = fetch_news.get_news("ZZZZ")
    assert result == []


def test_get_news_raises_external_service_error_on_failure(monkeypatch):
    def raising_ticker(symbol):
        raise RuntimeError("network error")

    monkeypatch.setattr(fetch_news.yf, "Ticker", raising_ticker)

    with pytest.raises(ExternalServiceError):
        fetch_news.get_news("AAPL")
