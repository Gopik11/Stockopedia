import pytest

from app.onboarding import content, service
from app.onboarding.content import DISCLAIMER, MODULE_GUIDES, SYSTEM_CONSTRAINTS_SUMMARY

EXPECTED_KEYS = {
    "volatility",
    "trend",
    "optimizer",
    "sector_filtering",
    "model_portfolio",
    "signals_hints",
    "risk_scoring",
    "regime_classification",
    "fundamentals",
    "news",
    "tax",
}

REQUIRED_FIELDS = [
    "key",
    "title",
    "what_it_does",
    "why_it_matters",
    "how_to_interpret",
    "high_low_implications",
    "limitations",
]


def test_module_guides_cover_every_required_topic():
    keys = {module["key"] for module in MODULE_GUIDES}
    assert keys == EXPECTED_KEYS


def test_every_module_guide_has_all_required_fields_non_empty():
    for module in MODULE_GUIDES:
        for field in REQUIRED_FIELDS:
            assert field in module, f"{module.get('key')} missing {field}"
            assert isinstance(module[field], str) and module[field].strip(), f"{module.get('key')}.{field} is empty"


def test_get_module_guides_returns_the_same_content():
    assert content.get_module_guides() == MODULE_GUIDES


def test_disclaimer_matches_required_exact_wording():
    assert DISCLAIMER == (
        "All insights provided are for educational and informational purposes only. "
        "They are not financial advice. Markets involve risk, and all investment decisions "
        "are solely the responsibility of the user. Please consult a qualified financial advisor "
        "before making investment decisions."
    )


def test_answer_question_grounds_prompt_in_real_platform_facts(monkeypatch):
    captured = {}

    def fake_call_anthropic(system_prompt, user_prompt, max_tokens=400):
        captured["system_prompt"] = system_prompt
        captured["user_prompt"] = user_prompt
        return "GARCH forecasts volatility based on how it has clustered historically."

    monkeypatch.setattr(service, "call_anthropic", fake_call_anthropic)

    answer = service.answer_question("What does GARCH mean?")

    assert answer == "GARCH forecasts volatility based on how it has clustered historically."
    assert "buy, sell, or hold" in captured["system_prompt"]
    assert "What does GARCH mean?" in captured["user_prompt"]
    assert SYSTEM_CONSTRAINTS_SUMMARY in captured["user_prompt"]
    # Real, specific facts from content.py should reach the prompt, not just a generic mention.
    assert "EWMA" in captured["user_prompt"]
    assert "risk-parity" in captured["user_prompt"] or "risk_parity" in captured["user_prompt"].lower()


def test_router_guides_endpoint(client):
    response = client.get("/onboarding/guides")
    assert response.status_code == 200
    body = response.json()
    assert {m["key"] for m in body["modules"]} == EXPECTED_KEYS
    assert body["disclaimer"] == DISCLAIMER


def test_router_guides_requires_auth(raw_client):
    response = raw_client.get("/onboarding/guides")
    assert response.status_code == 401


def test_router_ask_endpoint(client, monkeypatch):
    monkeypatch.setattr(service, "call_anthropic", lambda *a, **k: "Volatility measures how much price swings.")

    response = client.post("/onboarding/ask", json={"question": "What is volatility?"})

    assert response.status_code == 200
    body = response.json()
    assert body["answer"] == "Volatility measures how much price swings."
    assert body["disclaimer"] == DISCLAIMER
    assert body["question"] == "What is volatility?"


def test_router_ask_requires_auth(raw_client):
    response = raw_client.post("/onboarding/ask", json={"question": "What is volatility?"})
    assert response.status_code == 401


def test_router_ask_rejects_empty_question(client):
    response = client.post("/onboarding/ask", json={"question": ""})
    assert response.status_code == 422


def test_router_ask_propagates_upstream_failure(client, monkeypatch):
    from app.core.exceptions import ExternalServiceError

    def raising_call_anthropic(*args, **kwargs):
        raise ExternalServiceError("no ANTHROPIC_API_KEY configured")

    monkeypatch.setattr(service, "call_anthropic", raising_call_anthropic)

    response = client.post("/onboarding/ask", json={"question": "What is volatility?"})
    assert response.status_code == 502
