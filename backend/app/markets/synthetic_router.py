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
    """Screen fictional companies using deterministic generated fundamentals.

    The endpoint intentionally avoids generating price histories for every
    company. Valuation ratios use the deterministic reference price and
    generated latest annual statements; this is a development screener, not
    a live quote or investment recommendation.
    """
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
            "symbol": company["symbol"],
            "name": company["name"],
            "sector": company["sector"],
            "industry": company["industry"],
            "scenario": company["scenario"],
            "reference_price": round(company["initial_price"], 2),
            "revenue": latest.get("revenue"),
            "net_profit": latest.get("net_profit"),
            "operating_cash_flow": latest.get("operating_cash_flow"),
            "free_cash_flow": latest.get("free_cash_flow"),
            "debt": latest.get("debt"),
            "equity": latest.get("equity"),
            "disclosure_complete": latest.get("disclosure_complete", False),
            "ratios": ratios,
        }
        # Missing or incomplete data is not treated as a passing filter.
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
        "simulated_data": True,
        "data_source": "SYNTHETIC",
        "total": len(rows),
        "companies": rows[:limit],
        "filters": {
            "sector": sector, "max_pe": max_pe, "min_roe": min_roe,
            "min_revenue_growth": min_revenue_growth,
            "max_debt_equity": max_debt_equity, "min_fcf_yield": min_fcf_yield,
        },
        "metric_units": "ratios are decimals; e.g. 0.15 = 15%",
        "valuation_note": "P/E and FCF yield use deterministic reference prices, not live quotes.",
    }
}


_FACTOR_METRICS = {
    "value": {"pe": False, "pb": False, "free_cash_flow_yield": True},
    "quality": {"roe": True, "roce": True, "ebitda_margin": True, "net_profit_margin": True},
    "growth": {"revenue_growth": True, "earnings_growth": True},
    "financial_strength": {"debt_equity": False, "current_ratio": True},
    "cash_generation": {"free_cash_flow_yield": True, "operating_cash_conversion": True},
}


@lru_cache(maxsize=1)
def _fundamental_universe() -> tuple[dict, ...]:
    """Cache deterministic latest-year fundamentals for all fictional companies."""
    rows = []
    for company in _company_master():
        annual = generate_statements(company)["annual"]
        latest = annual[-1]
        previous = annual[-2] if len(annual) > 1 else None
        ratios = calculate_ratios(latest, company["initial_price"], previous)
        ocf, profit = latest.get("operating_cash_flow"), latest.get("net_profit")
        ratios["operating_cash_conversion"] = (
            ocf / profit if ocf is not None and profit is not None and profit > 0 else None
        )
        rows.append({
            "symbol": company["symbol"], "name": company["name"],
            "sector": company["sector"], "industry": company["industry"],
            "scenario": company["scenario"],
            "disclosure_complete": latest.get("disclosure_complete", False),
            "reference_price": round(company["initial_price"], 2),
            "ratios": ratios,
            "financials": {
                "revenue": latest.get("revenue"), "net_profit": latest.get("net_profit"),
                "operating_cash_flow": latest.get("operating_cash_flow"),
                "free_cash_flow": latest.get("free_cash_flow"),
                "debt": latest.get("debt"), "equity": latest.get("equity"),
            },
        })
    return tuple(rows)


def _percentile_scores(rows: list[dict]) -> list[dict]:
    """Score each metric 0-100 relative to valid observations; missing stays null."""
    output = [dict(row, factor_scores={factor: [] for factor in _FACTOR_METRICS}) for row in rows]
    for factor, metrics in _FACTOR_METRICS.items():
        for metric, higher_is_better in metrics.items():
            valid = [
                (idx, row["ratios"].get(metric))
                for idx, row in enumerate(output)
                if isinstance(row["ratios"].get(metric), (int, float))
                and row["ratios"].get(metric) is not None
            ]
            if not valid:
                continue
            values = sorted(value for _, value in valid)
            n = len(values)
            for idx, value in valid:
                below = sum(1 for candidate in values if candidate < value)
                equal = sum(1 for candidate in values if candidate == value)
                percentile = 100.0 * (below + (equal + 1) / 2) / (n + 1)
                output[idx]["factor_scores"][factor].append(
                    percentile if higher_is_better else 100.0 - percentile
                )
    for row in output:
        for factor in _FACTOR_METRICS:
            scores = row["factor_scores"][factor]
            row["factor_scores"][factor] = round(sum(scores) / len(scores), 1) if scores else None
        available = [v for v in row["factor_scores"].values() if v is not None]
        row["factor_coverage"] = len(available)
        row["overall_score"] = round(sum(available) / len(available), 1) if len(available) >= 3 else None
        row["rank"] = None
        row["factor_explanations"] = {
            "value": "Lower P/E and P/B, plus higher free-cash-flow yield, rank better.",
            "quality": "Higher ROE, ROCE and operating margins rank better.",
            "growth": "Higher revenue and earnings growth rank better.",
            "financial_strength": "Lower debt/equity and higher current ratio rank better.",
            "cash_generation": "Higher free-cash-flow yield and operating-cash conversion rank better.",
        }
    ranked = sorted(
        (row for row in output if row["overall_score"] is not None),
        key=lambda row: (-row["overall_score"], -row["factor_coverage"], row["symbol"]),
    )
    for position, row in enumerate(ranked, start=1):
        row["rank"] = position
    return sorted(output, key=lambda row: (row["rank"] is None, row["rank"] or 9999, row["symbol"]))


@router.get("/factor-rankings")
def get_synthetic_factor_rankings(
    sector: str | None = Query(default=None, max_length=80),
    limit: int = Query(default=100, ge=1, le=500),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Return explainable relative factor scores; not recommendations."""
    _guard()
    # Always calculate percentiles against the full universe so a sector
    # filter changes the displayed subset, not the score reference population.
    ranked = _percentile_scores(list(_fundamental_universe()))
    if sector:
        ranked = [row for row in ranked if row["sector"].casefold() == sector.strip().casefold()]
    return {
        "simulated_data": True, "data_source": "SYNTHETIC",
        "method": "cross-sectional percentile ranks, equal-weight average of available factors",
        "minimum_factor_coverage": 3,
        "factor_definitions": _FACTOR_METRICS,
        "total": len(ranked), "companies": ranked[:limit],
        "warning": "Relative synthetic research scores only; not forecasts, probabilities or investment recommendations.",
    }


@router.get("/compare")
def compare_synthetic_companies(
    symbols: str = Query(..., min_length=3, max_length=40),
    _org_id=Depends(get_current_org_id),
) -> dict:
    """Compare two to five fictional companies on the same factor methodology."""
    _guard()
    normalized = list(dict.fromkeys(symbol.strip().upper() for symbol in symbols.split(",") if symbol.strip()))
    if len(normalized) < 2 or len(normalized) > 5:
        raise HTTPException(status_code=422, detail="Select between two and five unique symbols")
    universe = {row["symbol"]: row for row in _percentile_scores(list(_fundamental_universe()))}
    unknown = [symbol for symbol in normalized if symbol not in universe]
    if unknown:
        raise HTTPException(status_code=404, detail="Unknown synthetic symbol: " + ", ".join(unknown))
    return {
        "simulated_data": True, "data_source": "SYNTHETIC",
        "companies": [universe[symbol] for symbol in normalized],
        "method": "Same-universe cross-sectional percentile ranks; scores are relative, not predictive.",
    }
