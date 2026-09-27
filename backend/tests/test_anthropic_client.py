import httpx
import pytest

from app.ai import anthropic_client
from app.core.config import settings
from app.core.exceptions import ExternalServiceError


@pytest.fixture(autouse=True)
def api_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "test-key")


class DummyResponse:
    def __init__(self, payload: dict) -> None:
        self._payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


def test_missing_api_key_raises_external_service_error(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    with pytest.raises(ExternalServiceError):
        anthropic_client.call_anthropic("system", "user")


def test_non_ascii_api_key_raises_a_clear_error_not_a_raw_encoding_error(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-ant-api03-bad’key")
    with pytest.raises(ExternalServiceError, match="non-ASCII"):
        anthropic_client.call_anthropic("system", "user")


def test_returns_concatenated_text_blocks(monkeypatch):
    payload = {"content": [{"type": "text", "text": "Hello "}, {"type": "text", "text": "world."}]}
    monkeypatch.setattr(anthropic_client.httpx, "post", lambda *a, **k: DummyResponse(payload))

    result = anthropic_client.call_anthropic("system", "user")
    assert result == "Hello world."


def test_sends_expected_request_shape(monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["headers"] = headers
        captured["json"] = json
        return DummyResponse({"content": [{"type": "text", "text": "ok"}]})

    monkeypatch.setattr(anthropic_client.httpx, "post", fake_post)
    anthropic_client.call_anthropic("sys-prompt", "user-prompt", max_tokens=123)

    assert captured["url"] == anthropic_client.ANTHROPIC_API_URL
    assert captured["headers"]["x-api-key"] == "test-key"
    assert captured["json"]["system"] == "sys-prompt"
    assert captured["json"]["messages"] == [{"role": "user", "content": "user-prompt"}]
    assert captured["json"]["max_tokens"] == 123


def test_http_error_raises_external_service_error(monkeypatch):
    def fake_post(*args, **kwargs):
        raise httpx.ConnectError("connection refused")

    monkeypatch.setattr(anthropic_client.httpx, "post", fake_post)
    with pytest.raises(ExternalServiceError):
        anthropic_client.call_anthropic("system", "user")


def test_empty_completion_raises_external_service_error(monkeypatch):
    monkeypatch.setattr(anthropic_client.httpx, "post", lambda *a, **k: DummyResponse({"content": [{"text": ""}]}))
    with pytest.raises(ExternalServiceError):
        anthropic_client.call_anthropic("system", "user")
