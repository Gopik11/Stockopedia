"""Read-only synthetic research endpoints for isolated development.

These endpoints are intentionally independent of the live instrument and
price-history tables: they generate fictional data in memory and never write
to the shared market database.
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.dependencies import get_current_org_id
from app.core.config import settings
from app.markets.synthetic_backtest import run_factor_backtest
from app.markets.calendars import CALENDARS
from app.markets.data.synthetic import (
    generate_companies, generate_corporate_actions, generate_prices,
    generate_statements, calculate_ratios,
)

router = APIRouter(prefix="/market/simulated", tags=["simulated-market-data"])


def _guard() -> None:
    if settings.ENV.lower() in {"production", "staging"}:
        raise HTTPException(status_code=404, detail="Not found")
    if not settings.SYNTHETIC_DATA_ENABLED:
        raise HTTPException(status_code=404, detail="Synthetic data is not enabled")


@router.get("/companies")
def search_simulated_companies(
    q: str = Query(default="", max_length=80),
    limit: int = Query(default=20, ge=1, le=500),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Search the fictional company master; no database writes or live data."""
    _guard()
    query = q.strip().casefold()
    companies = generate_companies(500)
    matches = [
        c for c in companies
        if not query or query in c["symbol"].casefold()
        or query in c["name"].casefold() or query in c["sector"].casefold()
        or query in c["industry"].casefold()
    ]
    return {"simulated_data": True, "data_source": "SYNTHETIC",
            "total": len(matches), "companies": matches[:limit]}


@router.get("/companies/{symbol}")
def get_simulated_company(symbol: str, _org_id=Depends(get_current_org_id)) -> dict:
    """Return a synthetic company profile, prices and statements."""
    _guard()
    company = next((c for c in generate_companies(500)
                    if c["symbol"] == symbol.upper()), None)
    if company is None:
        raise HTTPException(status_code=404, detail="Synthetic company not found")
    end = CALENDARS["XNSE"].last_complete_session()
    start = end - timedelta(days=1830)
    prices = generate_prices(company, start, end)
    statements = generate_statements(company)
    actions = generate_corporate_actions(
        company, [date.fromisoformat(row["date"]) for row in prices]
    )
    latest = statements["annual"][-1]
    previous = statements["annual"][-2] if len(statements["annual"]) > 1 else None
    ratios = calculate_ratios(latest, prices[-1]["close"], previous) if prices else {}
    return {"simulated_data": True, "data_source": "SYNTHETIC",
            "company": company, "latest_price": prices[-1] if prices else None,
            "prices": prices, "financials": statements, "ratios": ratios,
            "corporate_actions": actions}


@router.get("/factor-backtest")
def simulate_synthetic_factor_portfolio(
    start: date = Query(..., description="Inclusive first session date, YYYY-MM-DD"),
    end: date = Query(..., description="Inclusive last session date, YYYY-MM-DD"),
    company_count: int = Query(default=20, ge=20, le=100),
    top_n: int = Query(default=5, ge=1, le=100),
    rebalance_months: int = Query(default=3, ge=1, le=12),
    transaction_cost_bps: float = Query(default=10.0, ge=0, le=500),
    slippage_bps: float = Query(default=5.0, ge=0, le=500),
    min_median_daily_turnover: float = Query(default=0.0, ge=0),
    value_weight: float = Query(default=1.0, ge=0, le=100),
    quality_weight: float = Query(default=1.0, ge=0, le=100),
    growth_weight: float = Query(default=1.0, ge=0, le=100),
    financial_strength_weight: float = Query(default=1.0, ge=0, le=100),
    cash_generation_weight: float = Query(default=1.0, ge=0, le=100),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Run a point-in-time, cost-aware synthetic factor portfolio simulation."""
    _guard()
    if top_n > company_count:
        raise HTTPException(status_code=422, detail="top_n cannot exceed company_count")
    if rebalance_months not in (1, 3, 6, 12):
        raise HTTPException(status_code=422, detail="rebalance_months must be 1, 3, 6, or 12")
    try:
        return run_factor_backtest(
            start=start,
            end=end,
            company_count=company_count,
            top_n=top_n,
            rebalance_months=rebalance_months,
            transaction_cost_bps=transaction_cost_bps,
            slippage_bps=slippage_bps,
            min_median_daily_turnover=min_median_daily_turnover,
            factor_weights={
                "value": value_weight,
                "quality": quality_weight,
                "growth": growth_weight,
                "financial_strength": financial_strength_weight,
                "cash_generation": cash_generation_weight,
            },
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
