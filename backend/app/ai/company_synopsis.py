"""Investor-friendly company synopsis for the stock detail page's "Company Overview" panel.

Unlike every other module in `app.ai` (`service.py`, `optimization/ai_allocation_analyst.py`,
`reports/ai_weekly_analyst.py`, `performance/ai_alpha_analyst.py`) — which are all deliberately
template-based, turning numbers already in this database into sentences, with no LLM call — a
company synopsis ("what does this company do", "recent developments") isn't derivable from price
and return data at all. There is no honest template for it: the database has no company-description
dataset. So this module makes a real call to the Anthropic API instead, following the same
external-service shape already used by `market_data.service` (httpx directly, no vendor SDK;
Redis cache-first; `ExternalServiceError` on failure) rather than fabricating content.

If `ANTHROPIC_API_KEY` isn't configured, this fails loudly (502) instead of returning canned or
made-up text — consistent with this codebase's "never fabricate data" discipline.
"""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.anthropic_client import call_anthropic
from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.db.models.instrument import Instrument
from app.market_data.cache import cache_get, cache_set

SYSTEM_PROMPT = (
    "You are a neutral financial-education assistant writing short company synopses for retail "
    "investors. Never give financial advice, price predictions, or buy/sell language. If you are "
    "not confident about a specific fact (e.g. a recent development), omit it rather than guessing."
)


def _build_prompt(symbol: str, name: str, sector: str | None, exchange: str | None) -> str:
    known_facts = f"Ticker: {symbol}\nCompany name: {name}"
    if sector:
        known_facts += f"\nSector (as classified in this portfolio system): {sector}"
    if exchange:
        known_facts += f"\nExchange: {exchange}"

    return (
        f"{known_facts}\n\n"
        "Write a concise, investor-friendly synopsis of this company in 5-7 short sentences, as "
        "flowing prose (not a bulleted list). Cover, in this order:\n"
        "1. What the company does, in plain English.\n"
        "2. Its main products or services.\n"
        "3. The industry it operates in.\n"
        "4. A key strength or its market position.\n"
        "5. One notable recent development, only if you are genuinely confident of one — otherwise skip it.\n"
        "6. One simple, generic risk note relevant to its industry (e.g. competitive pressure, "
        "cyclical demand, regulatory exposure).\n\n"
        "Keep the tone clear, neutral, and easy for a normal investor to understand. Do not give "
        "financial advice, price predictions, or buy/sell language."
    )


def generate_company_synopsis(db: Session, symbol: str) -> dict:
    symbol = symbol.upper().strip()
    instrument = db.scalar(select(Instrument).where(Instrument.symbol == symbol))
    if instrument is None:
        raise NotFoundError(f"Unknown instrument: {symbol}")

    cache_key = f"company_synopsis:{symbol}"
    cached = cache_get(cache_key)
    if cached is not None:
        return cached

    prompt = _build_prompt(symbol, instrument.name, instrument.sector, instrument.exchange)
    synopsis_text = call_anthropic(SYSTEM_PROMPT, prompt, max_tokens=400)

    result = {
        "symbol": symbol,
        "name": instrument.name,
        "synopsis": synopsis_text,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    cache_set(cache_key, result, ttl_seconds=settings.COMPANY_SYNOPSIS_CACHE_TTL_SECONDS)
    return result
