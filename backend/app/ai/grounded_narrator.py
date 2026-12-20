"""Grounded LLM narration for portfolio intelligence — production hardened.

Turns structured, already-computed facts into natural-language text.
The model is instructed to use *only* the provided facts, never invent
numbers, and never give investment advice.

Design goals (2026 best-in-class):
- Strict grounding (no fabrication)
- Soft-fail with high-quality deterministic fallback
- Clear non-advice language by construction
- Observable (logging of fallbacks and quality signals)
- Easy to extend to multi-model routing later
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
    "You are a neutral portfolio intelligence narrator for StockNova / Nextiquity. "
    "You explain numbers that have already been computed by the platform. "
    "Rules you must follow without exception:\n"
    "1. Use ONLY the facts provided in the user message. Never invent, estimate, "
    "or assume any number, symbol, percentage, date, or event that is not present.\n"
    "2. If a fact is missing or null, say so briefly or omit it — do not fill gaps.\n"
    "3. Never give investment advice. Forbidden language includes: buy, sell, hold, "
    "overweight, underweight, recommend, should, target price, strong buy, "
    "outperform, underperform, or any directive about what the investor ought to do.\n"
    "4. Write clear, professional prose suitable for a serious individual investor. "
    "Prefer short paragraphs. Be precise and calm.\n"
    "5. Stay purely descriptive: explain what the numbers and conditions show. "
    "Always make clear that the description is of recent or current statistical "
    "conditions, not a forecast or recommendation.\n"
    "6. When relevant, mention limitations briefly (e.g. backward-looking metrics, "
    "regime classifications are statistical)."
)


def _facts_block(facts: dict[str, Any]) -> str:
    return json.dumps(facts, default=str, indent=2, sort_keys=True)


def narrate(
    *,
    facts: dict[str, Any],
    task: str,
    fallback: str,
    max_tokens: int = 500,
    temperature: float = 0.2,
) -> str:
    """Return an LLM narrative grounded on `facts`, or `fallback` on any failure.

    `task` is a short instruction describing the desired output shape
    (e.g. "Write a 4-7 sentence Focus Analysis narrative.").
    """
    if not settings.ANTHROPIC_API_KEY:
        logger.info("Grounded narrator: no ANTHROPIC_API_KEY — using deterministic fallback")
        return fallback

    user_prompt = (
        f"Task:\n{task}\n\n"
        f"Facts (JSON — use only these):\n{_facts_block(facts)}\n\n"
        "Write the response now. Remember: only the facts above, no advice, no invention."
    )

    try:
        text = call_anthropic(
            GROUNDING_SYSTEM,
            user_prompt,
            max_tokens=max_tokens,
        )
    except ExternalServiceError as exc:
        logger.warning("Grounded narrator falling back to template: %s", exc)
        return fallback
    except Exception:  # noqa: BLE001 — never break product flows on LLM errors
        logger.exception("Grounded narrator unexpected failure; using template fallback")
        return fallback

    cleaned = (text or "").strip()
    if not cleaned:
        logger.warning("Grounded narrator returned empty text; using fallback")
        return fallback

    # Light post-filter for residual advisory language (defense in depth)
    lower = cleaned.lower()
    forbidden = ["should buy", "should sell", "recommend buying", "recommend selling",
                 "strong buy", "strong sell", "target price", "we recommend"]
    if any(f in lower for f in forbidden):
        logger.warning("Grounded narrator output contained residual advisory language; using fallback")
        return fallback

    return cleaned
