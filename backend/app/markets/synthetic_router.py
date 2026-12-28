"""Read-only synthetic research endpoints for isolated development.

These endpoints are intentionally independent of the live instrument and
price-history tables: they generate fictional data in memory and never write
to the shared market database. Access requires an authenticated workspace.
"""
from datetime import date, timedelta
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query
from app.auth.dependencies import get_current_org_id
from app.core.config import settings
from app.markets.calendars import CALENDARS
from app.markets.data.synthetic import (
    generate_companies, generate_corporate_actions, generate_prices,
    generate_statements, calculate_ratios,
)

router = APIRouter(prefix="/market/simulated", tags=["simulated-market-data"])


def _guard() -> None:
    # Fail closed regardless of a misconfigured feature flag in shared envs.
    if settings.ENV.lower() in {"production", "staging"}:
        raise HTTPException(status_code=404, detail="Not found")
    if not settings.SYNTHETIC_DATA_ENABLED:
        raise HTTPException(status_code=404, detail="Synthetic data is not enabled")


@lru_cache(maxsize=1)
def _company_master() -> tuple[dict, ...]:
    """Build the deterministic 500-company master once per worker."""
    return tuple(generate_companies(500))


@lru_cache(maxsize=500)
def _company_profile(symbol: str, end: date) -> dict:
    """Cache deterministic five-year profiles per symbol and market session."""
    company = next((c for c in _company_master() if c["symbol"] == symbol), None)
    if company is None:
        raise KeyError(symbol)
    start = end - timedelta(days=1830)
    prices = generate_prices(company, start, end)
    statements = generate_statements(company)
    actions = generate_corporate_actions(
        company, [date.fromisoformat(row["date"]) for row in prices]
    )
    latest = statements["annual"][-1]
    previous = statements["annual"][-2] if len(statements["annual"]) > 1 else None
    ratios = (
        calculate_ratios(latest, prices[-1]["close"], previous)
        if prices else {}
    )
    return {
        "simulated_data": True,
        "data_source": "SYNTHETIC",
        "company": {k: v for k, v in company.items() if k != "initial_price"},
        "latest_price": prices[-1] if prices else None,
        "prices": prices,
        "financials": statements,
        "ratios": ratios,
        "corporate_actions": actions,
    }


@router.get("/companies")
def search_simulated_companies(
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=20, ge=1, le=500),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Search the fictional company master; no database writes or live data."""
    _guard()
    query = q.strip().casefold()
    matches = [
        c for c in _company_master()
        if not query or query in c["symbol"].casefold()
        or query in c["name"].casefold() or query in c["sector"].casefold()
        or query in c["industry"].casefold()
    ]
    return {
        "simulated_data": True,
        "data_source": "SYNTHETIC",
        "total": len(matches),
        "companies": list(matches[:limit]),
    }


@router.get("/companies/{symbol}")
def get_simulated_company(
    symbol: str,
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Return a synthetic company profile, prices and statements."""
    _guard()
    normalized_symbol = symbol.strip().upper()
    if not normalized_symbol or len(normalized_symbol) > 16:
        raise HTTPException(status_code=404, detail="Synthetic company not found")
    if not any(c["symbol"] == normalized_symbol for c in _company_master()):
        raise HTTPException(status_code=404, detail="Synthetic company not found")
    end = CALENDARS["XNSE"].last_complete_session()
    return _company_profile(normalized_symbol, end)
