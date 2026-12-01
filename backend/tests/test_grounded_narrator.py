import pytest

from app.ai import grounded_narrator
from app.core.config import settings
from app.core.exceptions import ExternalServiceError


def test_narrate_returns_fallback_when_no_api_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    result = grounded_narrator.narrate(
        facts={"a": 1},
        task="Summarize",
        fallback="template text",
    )
    assert result == "template text"


def test_narrate_returns_llm_text_when_available(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(
        grounded_narrator,
        "call_anthropic",
        lambda system, user, max_tokens=500: "LLM narrative about the portfolio.",
    )
    result = grounded_narrator.narrate(
        facts={"position_count": 3},
        task="Write a summary",
        fallback="template text",
    )
    assert result == "LLM narrative about the portfolio."


def test_narrate_falls_back_on_external_service_error(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")

    def boom(*args, **kwargs):
        raise ExternalServiceError("API down")

    monkeypatch.setattr(grounded_narrator, "call_anthropic", boom)
    result = grounded_narrator.narrate(
        facts={"x": 1},
        task="Summarize",
        fallback="safe template",
    )
    assert result == "safe template"


def test_narrate_falls_back_on_empty_llm_response(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setattr(grounded_narrator, "call_anthropic", lambda *a, **k: "   ")
    result = grounded_narrator.narrate(
        facts={"x": 1},
        task="Summarize",
        fallback="safe template",
    )
    assert result == "safe template"


def test_narrate_falls_back_on_unexpected_exception(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")

    def boom(*args, **kwargs):
        raise RuntimeError("unexpected")

    monkeypatch.setattr(grounded_narrator, "call_anthropic", boom)
    result = grounded_narrator.narrate(
        facts={"x": 1},
        task="Summarize",
        fallback="safe template",
    )
    assert result == "safe template"
