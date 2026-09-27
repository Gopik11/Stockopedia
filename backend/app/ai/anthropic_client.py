"""Thin, shared wrapper around the Anthropic Messages API — plain `httpx`, no vendor
SDK, matching how every other external call in this codebase is made (see
`market_data.service`). Used by any `app.ai` feature that needs a real LLM call
rather than a template (currently `company_synopsis.py` and `model_portfolio`'s
narration step) — factored out once a second caller needed the identical
request/response boilerplate, rather than speculatively up front.
"""

import httpx

from app.core.config import settings
from app.core.exceptions import ExternalServiceError

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_API_VERSION = "2023-06-01"


def call_anthropic(system_prompt: str, user_prompt: str, max_tokens: int = 400) -> str:
    """Returns the model's plain-text reply. Raises `ExternalServiceError` (never
    fabricates a fallback) if no API key is configured, the request fails, or the
    completion comes back empty."""
    if not settings.ANTHROPIC_API_KEY:
        raise ExternalServiceError("This feature is unavailable: no ANTHROPIC_API_KEY is configured on the server.")

    try:
        settings.ANTHROPIC_API_KEY.encode("ascii")
    except UnicodeEncodeError as exc:
        # HTTP header values must be ASCII/latin-1; a key with a stray
        # non-ASCII character (e.g. a smart quote picked up when pasting into
        # a server .env file) fails here with a cryptic UnicodeEncodeError
        # otherwise — this is exactly what happened in production once.
        raise ExternalServiceError(
            "ANTHROPIC_API_KEY contains invalid (non-ASCII) characters — it was likely corrupted when pasted "
            "into the server's .env file (e.g. a smart quote or non-breaking space). Re-enter it as plain text "
            "and redeploy."
        ) from exc

    try:
        response = httpx.post(
            ANTHROPIC_API_URL,
            headers={
                "x-api-key": settings.ANTHROPIC_API_KEY,
                "anthropic-version": ANTHROPIC_API_VERSION,
                "content-type": "application/json",
            },
            json={
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": max_tokens,
                "system": system_prompt,
                "messages": [{"role": "user", "content": user_prompt}],
            },
            timeout=30.0,
        )
        response.raise_for_status()
        payload = response.json()
        text = "".join(block.get("text", "") for block in payload.get("content", [])).strip()
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise ExternalServiceError(f"Anthropic API call failed: {exc}") from exc

    if not text:
        raise ExternalServiceError("Anthropic API call returned no content")
    return text
