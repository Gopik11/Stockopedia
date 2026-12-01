"""Grounded LLM narration for portfolio intelligence.

Turns structured, already-computed facts into natural-language text via
Anthropic. The model is instructed to use *only* the provided facts, never
invent numbers, and never give investment advice.

When no API key is configured or the call fails, callers receive the
deterministic fallback they already computed — the same "never fabricate"
discipline used by company_synopsis, but soft-failing so core product flows
(summary, weekly report) stay available without an LLM key.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from app.ai.anthropic_client import call_anthropic
from app.core.config import settings
from app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)

GROUNDING_SYSTEM = (
    "You are a neutral portfolio intelligence narrator for StockNova. "
    "You explain numbers that have already been computed by the platform. "
    "Rules you must follow without exception:\n"
    "1. Use ONLY the facts provided in the user message. Never invent, estimate, "
    "or assume any number, symbol, percentage, or event that is not present.\n"
    "2. If a fact is missing or null, say so briefly or omit it — do not fill gaps.\n"
    "3. Never give investment advice. Do not use buy, sell, hold, overweight, "
    "underweight, recommend, should, or similar directive language.\n"
    "4. Write clear, professional prose suitable for an individual investor. "
    "Prefer short paragraphs over bullet lists unless the task asks for a list.\n"
    "5. Stay descriptive: explain what the numbers show, not what the investor "
    "ought to do about them."
)


def _facts_block(facts: dict[str, Any]) -> str:
    return json.dumps(facts, default=str, indent=2, sort_keys=True)


def narrate(
    *,
    facts: dict[str, Any],
    task: str,
    fallback: str,
    max_tokens: int = 500,
) -> str:
    """Return an LLM narrative grounded on `facts`, or `fallback` on any failure.

    `task` is a short instruction describing the desired output shape
    (e.g. "Write a 3-5 sentence portfolio risk summary.").
    """
    if not settings.ANTHROPIC_API_KEY:
        return fallback

    user_prompt = (
        f"Task:\n{task}\n\n"
        f"Facts (JSON — use only these):\n{_facts_block(facts)}\n\n"
        "Write the response now. Remember: only the facts above, no advice."
    )

    try:
        text = call_anthropic(GROUNDING_SYSTEM, user_prompt, max_tokens=max_tokens)
    except ExternalServiceError as exc:
        logger.warning("Grounded narrator falling back to template: %s", exc)
        return fallback
    except Exception:  # noqa: BLE001 — never break product flows on LLM errors
        logger.exception("Grounded narrator unexpected failure; using template fallback")
        return fallback

    cleaned = (text or "").strip()
    return cleaned if cleaned else fallback
