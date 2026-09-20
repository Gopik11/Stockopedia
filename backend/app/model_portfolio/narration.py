"""Turns the real, already-computed allocation/signal facts for a model portfolio
into plain-English narration — the LLM's only job here is phrasing, not deciding
facts. It is explicitly instructed to reference only the data it's given and
never invent a valuation, sentiment, dividend, or news claim, since none of that
data exists in this app to hand it. Structured as a single batched call (one JSON
array covering every holding) rather than one call per holding, to keep latency
and cost bounded regardless of portfolio size.
"""

import json

from app.ai.anthropic_client import call_anthropic
from app.core.exceptions import ExternalServiceError

SYSTEM_PROMPT = (
    "You are an AI portfolio-intelligence assistant. You must NOT give direct financial advice, "
    "predictions, or guarantees about future performance, and must NEVER tell the user to buy, "
    "sell, or hold any stock. All investment decisions remain fully the user's responsibility. "
    "Every fact you reference must come only from the data given to you below — you may reference "
    "the given market-cap bucket, dividend status, and valuation label, but never invent a "
    "sentiment, ESG/ethical, or news claim, since no data for those was supplied. Phrase any "
    "trend/risk observation safely and descriptively, in the style of: 'Trend strength improving', "
    "'Momentum weakening', 'Downside volatility elevated', 'Accumulation conditions present', "
    "'Valuation appears stretched' — descriptive, never directive. Keep the tone neutral, "
    "analytical, and easy for a normal investor to understand. Respond with ONLY a JSON array, "
    "no prose before or after, no markdown code fences."
)


def _describe_holding(holding: dict) -> str:
    parts = [
        f"- {holding['symbol']} ({holding['name']}), sector: {holding['sector']}, "
        f"weight: {holding['weight'] * 100:.1f}%, momentum: {holding['momentum_label']}"
    ]
    if holding.get("momentum_probability_up") is not None:
        parts.append(f" (model P(up next period)={holding['momentum_probability_up']:.2f})")
    parts.append(f", volatility: {holding['volatility_label']}")
    if holding.get("volatility_annualized") is not None:
        parts.append(f" ({holding['volatility_annualized'] * 100:.1f}% annualized)")
    if holding.get("regime_label"):
        parts.append(f", regime: {holding['regime_label']}")
    if holding.get("cap_bucket"):
        parts.append(f", size: {holding['cap_bucket']}")
    if holding.get("dividend_label"):
        parts.append(f", {holding['dividend_label']}")
    parts.append(f", {holding['valuation_label']}")
    if holding.get("trailing_pe") is not None:
        parts.append(f" (trailing P/E {holding['trailing_pe']:.1f}, vs. this portfolio's own median)")
    return "".join(parts)


def _build_prompt(profile: dict, holdings: list[dict]) -> str:
    lines = [
        "Investor profile:",
        f"- Time horizon: {profile['time_horizon']}",
        f"- Risk tolerance: {profile['risk_tolerance']}",
        f"- Return expectation: {profile['return_expectation']}",
        f"- Liquidity/drawdown tolerance: {profile['liquidity_tolerance']}",
    ]
    if profile.get("preferred_sectors"):
        lines.append(f"- Preferred sectors/themes: {', '.join(profile['preferred_sectors'])}")
    if profile.get("avoid_sectors"):
        lines.append(f"- Sectors to avoid: {', '.join(profile['avoid_sectors'])}")
    if profile.get("cap_preference") and profile["cap_preference"] != "any":
        lines.append(f"- Company size preference: {profile['cap_preference'].replace('_', ' ')}")
    if profile.get("dividend_preference") and profile["dividend_preference"] != "any":
        lines.append(f"- Dividend/growth preference: {profile['dividend_preference']}")
    if profile.get("notes"):
        lines.append(f"- Additional notes from the user: {profile['notes']}")

    lines.append("")
    lines.append(
        "Selected holdings, with REAL computed facts — the only facts you may reference "
        "(no valuation or sentiment data was computed, so do not mention either):"
    )
    lines.extend(_describe_holding(holding) for holding in holdings)

    lines.append("")
    lines.append(
        "For EACH holding above, return one JSON object with exactly these string fields: "
        '"symbol", "why_it_fits" (1-2 sentences on why it matches the stated profile/preferences), '
        '"trend_volatility_summary" (1-2 sentences, plain English, based only on the momentum/'
        'volatility/regime facts given), "allocation_rationale" (1 sentence on why this weight, given '
        "the stated risk tolerance and diversification across the other holdings). "
        "Return a JSON array of these objects, one per holding, in the same order given. No other text."
    )
    return "\n".join(lines)


def generate_holding_narratives(profile: dict, holdings: list[dict]) -> dict[str, dict]:
    prompt = _build_prompt(profile, holdings)
    raw = call_anthropic(SYSTEM_PROMPT, prompt, max_tokens=2000)

    cleaned = raw.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        cleaned = cleaned[cleaned.find("[") : cleaned.rfind("]") + 1]

    try:
        parsed = json.loads(cleaned)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ExternalServiceError(f"Narration response was not valid JSON: {exc}") from exc

    by_symbol: dict[str, dict] = {}
    for entry in parsed:
        symbol = entry.get("symbol")
        if not symbol:
            continue
        by_symbol[symbol] = {
            "why_it_fits": entry.get("why_it_fits", ""),
            "trend_volatility_summary": entry.get("trend_volatility_summary", ""),
            "allocation_rationale": entry.get("allocation_rationale", ""),
        }

    missing = [holding["symbol"] for holding in holdings if holding["symbol"] not in by_symbol]
    if missing:
        raise ExternalServiceError(f"Narration response was missing entries for: {', '.join(missing)}")

    return by_symbol
