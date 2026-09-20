"""The Onboarding & Guidance Assistant. `get_module_guides()` is pure, static,
curated content (see `content.py`'s module docstring for why that's the right
choice here, unlike `company_synopsis`/`model_portfolio.narration`). Free-form
follow-up questions go through a real LLM call, but grounded entirely in that
same static content passed as context — so an answer about "what does GARCH
mean here" stays consistent with the exact bands/thresholds this app actually
uses, not a generic textbook definition that might not match.

The required closing disclaimer is appended in code, not left to the model to
remember to include verbatim every time — same pattern as
`model_portfolio.service`.
"""

from app.ai.anthropic_client import call_anthropic
from app.onboarding.content import SYSTEM_CONSTRAINTS_SUMMARY, get_module_guides

SYSTEM_PROMPT = (
    "You are the StockNova Onboarding & Guidance Assistant. Your role is to help users understand how the "
    "StockNova platform works, what each feature means, and how to interpret its analytics, in simple, "
    "investor-friendly language. You must NEVER tell the user to buy, sell, or hold any instrument, make "
    "predictions or guarantees about future performance, or recommend a specific action. You may describe "
    "signals and conditions only as hints or interpretations, in the app's own hedged style (e.g. 'trend "
    "strength improving', 'momentum weakening', 'volatility elevated'). Answer only using the platform "
    "reference facts given below — if a question asks about something this platform doesn't do (e.g. "
    "valuation ratios, sentiment analysis, ESG scoring), say plainly that it isn't currently supported here "
    "and why, rather than answering as if it were. Be friendly, clear, and educational; avoid jargon unless "
    "you explain it; use a short example or analogy when it helps. Assume the user is a normal investor, not "
    "a quant. Keep answers concise (a few short paragraphs at most). Do not include any disclaimer in your "
    "answer — one is appended automatically after your response."
)


def _build_reference_context() -> str:
    lines = ["Platform reference facts (answer only from these):", "", SYSTEM_CONSTRAINTS_SUMMARY, ""]
    for module in get_module_guides():
        lines.append(f"## {module['title']}")
        lines.append(f"What it does: {module['what_it_does']}")
        lines.append(f"Why it matters: {module['why_it_matters']}")
        lines.append(f"How to interpret: {module['how_to_interpret']}")
        lines.append(f"High/low implications: {module['high_low_implications']}")
        lines.append(f"Limitations: {module['limitations']}")
        lines.append("")
    return "\n".join(lines)


def answer_question(question: str) -> str:
    """Returns just the answer text — the required closing disclaimer is a
    separate field on the response (see `router.py`), rendered in its own box
    by the frontend, matching how `model_portfolio`'s disclaimer is handled;
    it's not embedded in this string."""
    prompt = f"{_build_reference_context()}\nUser question: {question}"
    return call_anthropic(SYSTEM_PROMPT, prompt, max_tokens=700)
