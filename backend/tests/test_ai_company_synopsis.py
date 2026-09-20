import fakeredis
import pytest

from app.ai import company_synopsis
from app.core.config import settings
from app.core.exceptions import ExternalServiceError, NotFoundError
from app.db.models.instrument import Instrument


@pytest.fixture(autouse=True)
def fake_redis(monkeypatch):
    from app.market_data import cache

    fake_client = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(cache, "redis_client", fake_client)
    yield fake_client


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")


def _seed_instrument(db_session, symbol="AAPL", name="Apple Inc.", sector="Technology") -> Instrument:
    instrument = Instrument(symbol=symbol, name=name, sector=sector, currency="USD")
    db_session.add(instrument)
    db_session.commit()
    db_session.refresh(instrument)
    return instrument


def test_unknown_symbol_raises_not_found(db_session):
    with pytest.raises(NotFoundError):
        company_synopsis.generate_company_synopsis(db_session, "NOSUCH")


def test_generates_and_caches_synopsis(db_session, monkeypatch):
    _seed_instrument(db_session)
    call_count = {"count": 0}
    captured_prompts = []

    def fake_call_anthropic(system_prompt, user_prompt, max_tokens=400):
        call_count["count"] += 1
        captured_prompts.append(user_prompt)
        return "Apple designs consumer electronics and software."

    monkeypatch.setattr(company_synopsis, "call_anthropic", fake_call_anthropic)

    first = company_synopsis.generate_company_synopsis(db_session, "aapl")
    second = company_synopsis.generate_company_synopsis(db_session, "AAPL")

    assert call_count["count"] == 1  # second call served from cache
    assert first["symbol"] == "AAPL"
    assert first["name"] == "Apple Inc."
    assert first["synopsis"] == "Apple designs consumer electronics and software."
    assert second == first

    assert "AAPL" in captured_prompts[0]
    assert "Technology" in captured_prompts[0]


def test_upstream_failure_propagates(db_session, monkeypatch):
    _seed_instrument(db_session, symbol="MSFT", name="Microsoft Corp.")

    def fake_call_anthropic(*args, **kwargs):
        raise ExternalServiceError("Anthropic API call failed: connection refused")

    monkeypatch.setattr(company_synopsis, "call_anthropic", fake_call_anthropic)

    with pytest.raises(ExternalServiceError):
        company_synopsis.generate_company_synopsis(db_session, "MSFT")


def test_router_returns_synopsis_for_known_symbol(client, db_session, monkeypatch):
    _seed_instrument(db_session, symbol="TSLA", name="Tesla, Inc.", sector="Automotive")
    monkeypatch.setattr(
        company_synopsis, "call_anthropic", lambda *a, **k: "Tesla designs and manufactures electric vehicles."
    )

    response = client.get("/ai/company_synopsis/TSLA")

    assert response.status_code == 200
    body = response.json()
    assert body["symbol"] == "TSLA"
    assert body["synopsis"] == "Tesla designs and manufactures electric vehicles."


def test_router_returns_404_for_unknown_symbol(client):
    response = client.get("/ai/company_synopsis/NOSUCH")
    assert response.status_code == 404


def test_router_returns_502_without_api_key(client, db_session, monkeypatch):
    _seed_instrument(db_session, symbol="NVDA", name="NVIDIA Corp.")
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")

    response = client.get("/ai/company_synopsis/NVDA")

    assert response.status_code == 502
