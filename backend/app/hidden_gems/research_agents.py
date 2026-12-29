"""Deterministic specialist research agents and evidence-first synthesis.

Each agent emits a separate finding, evidence references and explicit data
gaps. Narrative text is templated from observed inputs; no unsupported LLM
claims or trade recommendations are generated.
"""
from __future__ import annotations

from datetime import datetime, timezone
import math
import re
from urllib.parse import urlparse


_RESEARCH_SYMBOL = re.compile(r"(?:[A-Z0-9][A-Z0-9.-]{0,19}|(?:NSE|BSE):[A-Z0-9][A-Z0-9.-]{0,19})")


def is_valid_research_symbol(symbol: str) -> bool:
    return bool(_RESEARCH_SYMBOL.fullmatch(symbol.strip().upper()))


def _pct(value):
    return f"{value * 100:+.1f}%" if isinstance(value, (int, float)) else "unavailable"


def _number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def technical_agent(prices: dict) -> dict:
    last, ma20 = _number(prices.get("last_close")), _number(prices.get("ma20"))
    ret1m, ret3m, ret1y = (_number(prices.get(k)) for k in ("return_1m", "return_3m", "return_1y"))
    trend = "mixed / insufficient data"
    if last is not None and ma20 is not None:
        trend = "above 20-session average" if last > ma20 else "below 20-session average"
    positives = sum(v is not None and v > 0 for v in (ret1m, ret3m))
    negatives = sum(v is not None and v < 0 for v in (ret1m, ret3m))
    stance = "positive" if positives == 2 else "negative" if negatives == 2 else "mixed"
    return {"agent":"technical","status":"available" if last is not None else "limited",
            "stance":stance,"finding":f"Price is {trend}; 1m return {_pct(ret1m)}, 3m {_pct(ret3m)}, 1y {_pct(ret1y)}.",
            "evidence":{"last_close":last,"ma20":ma20,"return_1m":ret1m,"return_3m":ret3m,"return_1y":ret1y,"atr_pct":prices.get("atr_pct"),"volume_ratio":prices.get("volume_ratio")}}


def fundamental_agent(info: dict, statements: dict) -> dict:
    roe, growth, margin = (_number(info.get(k)) for k in ("roe","revenue_growth","profit_margin"))
    fcf = _number(info.get("free_cash_flow"))
    positives = sum(v is not None and v > 0 for v in (roe,growth,margin,fcf))
    negatives = sum(v is not None and v < 0 for v in (roe,growth,margin,fcf))
    stance = "positive" if positives >= 3 else "cautious" if negatives >= 2 else "mixed"
    statement_metrics = ("revenue_cagr_3y", "eps_change_3y", "fcf_growth", "roce")
    has_evidence = any(v is not None for v in (roe, growth, margin, fcf)) or any(
        _number(statements.get(key)) is not None for key in statement_metrics
    )
    return {"agent":"fundamental","status":"available" if has_evidence else "limited","stance":stance,
            "finding":f"ROE {_pct(roe)}, revenue growth {_pct(growth)}, profit margin {_pct(margin)}, free cash flow {fcf if fcf is not None else 'unavailable'}.",
            "evidence":{"roe":roe,"revenue_growth":growth,"profit_margin":margin,"free_cash_flow":fcf,**statements}}


def _safe_http_url(value) -> str | None:
    if not isinstance(value, str):
        return None
    parsed = urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return value.strip()


def news_agent(items: list[dict], classification: dict | None = None) -> dict:
    headlines=[{"title":x.get("title"),"publisher":x.get("publisher"),"published_at":x.get("published_at"),"url":_safe_http_url(x.get("url"))} for x in items[:10]]
    score = _number(classification.get("score")) if classification else None
    rationale = classification.get("rationale") if classification else None
    flags = classification.get("flags", []) if classification else []
    stance = "positive" if score is not None and score >= 0.2 else "negative" if score is not None and score <= -0.2 else "neutral / mixed" if score is not None else "unclassified"
    finding = (f"{len(headlines)} headlines classified by the existing headline model (score {score:+.2f}): {rationale or 'No rationale returned.'}"
               if score is not None else f"{len(headlines)} recent headlines retrieved. Sentiment remains unclassified because validated model output is unavailable.")
    return {"agent":"news_sentiment","status":"available" if headlines and score is not None else "limited",
            "stance":stance,"finding":finding,
            "evidence":{"headlines":headlines,"sentiment_score":score,"sentiment_rationale":rationale,"event_flags":flags,
                        "classification_method":"existing Hidden Gems headline classifier" if score is not None else None}}


def macro_agent(market_prices: dict, benchmark: str = "SPY") -> dict:
    ret=_number(market_prices.get("return_1m"))
    regime="unknown / insufficient benchmark history"
    if ret is not None:
        regime="positive benchmark momentum" if ret > 0.02 else "negative benchmark momentum" if ret < -0.02 else "range-bound benchmark momentum"
    return {"agent":"macro_regime","status":"available" if ret is not None else "limited","stance":regime,
            "finding":f"{benchmark} benchmark 1m return {_pct(ret)}; this is a simple price-regime proxy, not a full macro model.",
            "evidence":{"benchmark":benchmark,"return_1m":ret}}


def risk_agent(info: dict, prices: dict, statements: dict) -> dict:
    risks=[]
    beta=_number(info.get("beta")); debt=_number(info.get("debt_to_equity"))
    atr=_number(prices.get("atr_pct")); fcf=_number(info.get("free_cash_flow"))
    if beta is not None and beta > 1.5: risks.append("Elevated market beta")
    if debt is not None and debt > 150: risks.append("High debt/equity (provider percentage-style metric)")
    if atr is not None and atr > 0.05: risks.append("High recent average true range")
    if fcf is not None and fcf < 0: risks.append("Negative reported free cash flow")
    if statements.get("statement_years",0) < 3: risks.append("Limited annual statement history")
    has_evidence = any(value is not None for value in (beta, debt, atr, fcf)) or statements.get("statement_years", 0) > 0
    if not risks: risks.append("No threshold breach identified in the available risk fields; this is not evidence of low risk")
    return {"agent":"risk","status":"available" if has_evidence else "limited","stance":"elevated" if len(risks)>1 else "watch",
            "finding":"; ".join(risks)+".","evidence":{"beta":beta,"debt_to_equity":debt,"atr_pct":atr,"free_cash_flow":fcf,"statement_years":statements.get("statement_years")}}


def synthesize(symbol: str, company_name: str, agents: list[dict], as_of: str | None=None) -> dict:
    stances=[a["stance"] for a in agents if a["agent"] in {"technical","fundamental"} and a["status"]=="available"]
    alignment="aligned" if len(stances)>=2 and stances[0]==stances[1] else "divergent / incomplete"
    limitations=[f"{a['agent']} data is limited" for a in agents if a["status"]!="available"]
    positive=[a["agent"] for a in agents if a["stance"]=="positive"]
    risk=next((a for a in agents if a["agent"]=="risk"),None)
    thesis=(f"{company_name} ({symbol}) has evidence worth further investigation: supportive signals from {', '.join(positive)}."
            if positive else f"{company_name} ({symbol}) has a mixed or incomplete evidence set; no clear positive thesis is established.")
    return {"symbol":symbol,"company_name":company_name,"as_of":as_of or datetime.now(timezone.utc).isoformat(),
            "overall_view":"research_candidate" if positive and alignment=="aligned" else "watch_for_more_evidence",
            "signal_alignment":alignment,"narrative_thesis":thesis,
            "key_risks":risk["finding"] if risk else "Risk assessment unavailable.",
            "limitations":limitations,"agents":agents,
            "disclaimer":"Research discovery only. Not a recommendation or calibrated probability of returns. Verify source data and disclosures before relying on this analysis."}


def provider_symbol(symbol: str) -> str:
    """Translate the platform's exchange-qualified India symbols to Yahoo format."""
    normalized = symbol.strip().upper()
    if normalized.startswith("NSE:"):
        return f"{normalized[4:]}.NS"
    if normalized.startswith("BSE:"):
        return f"{normalized[4:]}.BO"
    return normalized


def benchmark_symbol(symbol: str) -> str:
    normalized = symbol.strip().upper()
    if normalized.startswith("NSE:"):
        return "^NSEI"
    if normalized.startswith("BSE:"):
        return "^BSESN"
    return "SPY"
