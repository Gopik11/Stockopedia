"""Read-only synthetic research endpoints for isolated development.

These endpoints are intentionally independent of the live instrument and
price-history tables: they generate fictional data in memory and never write
to the shared market database.
"""
from datetime import date, timedelta
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query

from app.auth.dependencies import get_current_org_id
from app.core.config import settings
from app.markets.synthetic_backtest import run_factor_backtest
from app.markets.synthetic_factor_evidence import build_factor_evidence
from app.markets.calendars import CALENDARS
from app.markets.data.synthetic import (
    generate_companies, generate_corporate_actions, generate_prices,
    generate_statements, calculate_ratios,
)

router = APIRouter(prefix="/market/simulated", tags=["simulated-market-data"])



@lru_cache(maxsize=1)
def _company_master() -> tuple[dict, ...]:
    return tuple(generate_companies(500))


@lru_cache(maxsize=500)
def _company_profile(symbol: str, end: date) -> dict:
    company = next((c for c in _company_master() if c['symbol'] == symbol), None)
    if company is None:
        raise KeyError(symbol)
    start = end - timedelta(days=1830)
    prices = generate_prices(company, start, end)
    statements = generate_statements(company)
    actions = generate_corporate_actions(company, [date.fromisoformat(row['date']) for row in prices])
    latest = statements['annual'][-1]
    previous = statements['annual'][-2] if len(statements['annual']) > 1 else None
    ratios = calculate_ratios(latest, prices[-1]['close'], previous) if prices else {}
    return {'simulated_data': True, 'data_source': 'SYNTHETIC', 'company': {k: v for k, v in company.items() if k != 'initial_price'}, 'latest_price': prices[-1] if prices else None, 'prices': prices, 'financials': statements, 'ratios': ratios, 'corporate_actions': actions}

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
    companies = _company_master()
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
    normalized_symbol = symbol.strip().upper()
    if not normalized_symbol or len(normalized_symbol) > 16:
        raise HTTPException(status_code=404, detail="Synthetic company not found")
    if not any(c["symbol"] == normalized_symbol for c in _company_master()):
        raise HTTPException(status_code=404, detail="Synthetic company not found")
    end = CALENDARS["XNSE"].last_complete_session()
    return _company_profile(normalized_symbol, end)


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


@router.get("/screener")
def screen_simulated_companies(
    sector: str | None = Query(default=None, max_length=80),
    max_pe: float | None = Query(default=None, gt=0, le=500),
    min_roe: float | None = Query(default=None, ge=-1, le=5),
    min_revenue_growth: float | None = Query(default=None, ge=-1, le=5),
    max_debt_equity: float | None = Query(default=None, ge=0, le=100),
    min_fcf_yield: float | None = Query(default=None, ge=-1, le=5),
    limit: int = Query(default=100, ge=1, le=500),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Screen fictional companies using generated fundamentals and reference prices."""
    _guard()
    rows = []
    for company in _company_master():
        if sector and company["sector"].casefold() != sector.strip().casefold():
            continue
        statements = generate_statements(company)
        annual = statements["annual"]
        latest = annual[-1]
        previous = annual[-2] if len(annual) > 1 else None
        ratios = calculate_ratios(latest, company["initial_price"], previous)
        row = {
            "symbol": company["symbol"], "name": company["name"],
            "sector": company["sector"], "industry": company["industry"],
            "scenario": company["scenario"],
            "reference_price": round(company["initial_price"], 2),
            "revenue": latest.get("revenue"), "net_profit": latest.get("net_profit"),
            "operating_cash_flow": latest.get("operating_cash_flow"),
            "free_cash_flow": latest.get("free_cash_flow"),
            "debt": latest.get("debt"), "equity": latest.get("equity"),
            "disclosure_complete": latest.get("disclosure_complete", False),
            "ratios": ratios,
        }
        if max_pe is not None and (ratios.get("pe") is None or ratios["pe"] > max_pe):
            continue
        if min_roe is not None and (ratios.get("roe") is None or ratios["roe"] < min_roe):
            continue
        if min_revenue_growth is not None and (ratios.get("revenue_growth") is None or ratios["revenue_growth"] < min_revenue_growth):
            continue
        if max_debt_equity is not None and (ratios.get("debt_equity") is None or ratios["debt_equity"] > max_debt_equity):
            continue
        if min_fcf_yield is not None and (ratios.get("free_cash_flow_yield") is None or ratios["free_cash_flow_yield"] < min_fcf_yield):
            continue
        rows.append(row)
    return {
        "simulated_data": True, "data_source": "SYNTHETIC",
        "total": len(rows), "companies": rows[:limit],
        "filters": {"sector": sector, "max_pe": max_pe, "min_roe": min_roe,
                    "min_revenue_growth": min_revenue_growth,
                    "max_debt_equity": max_debt_equity, "min_fcf_yield": min_fcf_yield},
        "metric_units": "ratios are decimals; e.g. 0.15 = 15%",
        "valuation_note": "P/E and FCF yield use deterministic reference prices, not live quotes.",
    }



@router.get("/factor-rankings")
def get_synthetic_factor_rankings(
    sector: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=500),
    value_weight: float = Query(default=1.0, ge=0, le=100),
    quality_weight: float = Query(default=1.0, ge=0, le=100),
    growth_weight: float = Query(default=1.0, ge=0, le=100),
    financial_strength_weight: float = Query(default=1.0, ge=0, le=100),
    cash_generation_weight: float = Query(default=1.0, ge=0, le=100),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Rank fictional companies using the backtest's canonical factor scoring."""
    _guard()
    from app.markets.synthetic_backtest import (
        FACTOR_METRICS, FACTOR_WEIGHT_SCHEMA_VERSION,
        _normalise_factor_weights, _score_cross_section, _statement_metrics,
    )
    try:
        weights = _normalise_factor_weights({
            "value": value_weight, "quality": quality_weight, "growth": growth_weight,
            "financial_strength": financial_strength_weight, "cash_generation": cash_generation_weight,
        })
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = []
    for company in _company_master():
        annual = generate_statements(company)["annual"]
        current = annual[-1]
        previous = annual[-2] if len(annual) > 1 else None
        metrics = _statement_metrics(current, previous, company["initial_price"])
        rows.append({
            "symbol": company["symbol"], "name": company["name"], "sector": company["sector"],
            "industry": company["industry"], "scenario": company["scenario"],
            "reference_price": round(company["initial_price"], 2),
            "financials": {k: current.get(k) for k in ("revenue", "net_profit", "operating_cash_flow", "free_cash_flow", "debt", "equity")},
            "financial_year": current.get("year"),
            "disclosure_complete": current.get("disclosure_complete", False),
            "ratios": metrics, "metrics": metrics,
        })
    scored = _score_cross_section(rows, weights)
    evidence_by_symbol = build_factor_evidence(rows, scored)
    ranked = sorted(scored, key=lambda r: (r["score"] is None, -(r["score"] or 0), r["symbol"]))
    rank = 0
    for row in ranked:
        row["factor_evidence"] = evidence_by_symbol[row["symbol"]]
        row["overall_score"] = row["score"]
        row["rank"] = None
        row["factor_explanations"] = {
            "value": "Lower P/E and P/B; higher free-cash-flow yield.",
            "quality": "Higher ROE, ROCE and operating margins.",
            "growth": "Higher revenue and earnings growth.",
            "financial_strength": "Lower debt/equity and higher current ratio.",
            "cash_generation": "Higher free-cash-flow yield and operating-cash conversion.",
        }
        if row["score"] is not None:
            rank += 1
            row["rank"] = rank
        row.pop("metrics", None)
        row.pop("score", None)
    if sector:
        ranked = [r for r in ranked if r["sector"].casefold() == sector.strip().casefold()]
    return {
        "simulated_data": True, "data_source": "SYNTHETIC",
        "method": "Canonical schema-v1 cross-sectional mid-rank percentiles; weighted average of available factors.",
        "factor_weight_schema_version": FACTOR_WEIGHT_SCHEMA_VERSION,
        "factor_weights": weights, "factor_definitions": FACTOR_METRICS,
        "minimum_factor_coverage": 3, "total": len(ranked), "companies": ranked[:limit],
        "warning": "Fictional synthetic research only; not forecasts, probabilities or investment recommendations.",
    }


@router.get("/compare")
def compare_synthetic_companies(
    symbols: str = Query(..., min_length=3, max_length=40),
    value_weight: float = Query(default=1.0, ge=0, le=100),
    quality_weight: float = Query(default=1.0, ge=0, le=100),
    growth_weight: float = Query(default=1.0, ge=0, le=100),
    financial_strength_weight: float = Query(default=1.0, ge=0, le=100),
    cash_generation_weight: float = Query(default=1.0, ge=0, le=100),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Compare selected fictional companies on full-universe factor percentiles."""
    _guard()
    requested = list(dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip()))
    if not 2 <= len(requested) <= 5:
        raise HTTPException(status_code=422, detail="Select between two and five unique symbols")
    from app.markets.synthetic_backtest import (
        FACTOR_METRICS, FACTOR_WEIGHT_SCHEMA_VERSION,
        _normalise_factor_weights, _score_cross_section, _statement_metrics,
    )
    try:
        weights = _normalise_factor_weights({
            "value": value_weight, "quality": quality_weight, "growth": growth_weight,
            "financial_strength": financial_strength_weight, "cash_generation": cash_generation_weight,
        })
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    rows = []
    for company in _company_master():
        annual = generate_statements(company)["annual"]
        current = annual[-1]
        previous = annual[-2] if len(annual) > 1 else None
        metrics = _statement_metrics(current, previous, company["initial_price"])
        rows.append({
            "symbol": company["symbol"], "name": company["name"], "sector": company["sector"],
            "industry": company["industry"], "scenario": company["scenario"],
            "reference_price": round(company["initial_price"], 2),
            "financials": {k: current.get(k) for k in ("revenue", "net_profit", "operating_cash_flow", "free_cash_flow", "debt", "equity")},
            "financial_year": current.get("year"),
            "disclosure_complete": current.get("disclosure_complete", False),
            "ratios": metrics, "metrics": metrics,
        })
    scored = _score_cross_section(rows, weights)
    evidence_by_symbol = build_factor_evidence(rows, scored)
    by_symbol = {r["symbol"]: r for r in scored}
    unknown = [s for s in requested if s not in by_symbol]
    if unknown:
        raise HTTPException(status_code=404, detail="Unknown synthetic symbol: " + ", ".join(unknown))
    ordered = sorted((r for r in scored if r["score"] is not None), key=lambda r: (-r["score"], r["symbol"]))
    ranks = {r["symbol"]: i for i, r in enumerate(ordered, 1)}
    companies = []
    for symbol in requested:
        row = dict(by_symbol[symbol])
        row["overall_score"] = row.pop("score")
        row["rank"] = ranks.get(symbol)
        row["factor_evidence"] = evidence_by_symbol[symbol]
        row.pop("metrics", None)
        companies.append(row)
    return {
        "simulated_data": True, "data_source": "SYNTHETIC", "companies": companies,
        "factor_weight_schema_version": FACTOR_WEIGHT_SCHEMA_VERSION, "factor_weights": weights,
        "method": "Full-universe canonical schema-v1 cross-sectional mid-rank percentiles.",
    }
