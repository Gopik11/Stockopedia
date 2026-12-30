"""Point-in-time synthetic factor portfolio simulation.

This module is deterministic and side-effect free. It uses only the fictional
NXQ dataset; it does not access databases, brokers, or live market providers.
Annual statements become eligible 90 calendar days after fiscal year-end.
"""
from __future__ import annotations

from datetime import date, timedelta
from math import isfinite, sqrt
from statistics import mean

from app.markets.calendars import CALENDARS
from app.markets.data.synthetic import (
    generate_companies,
    generate_prices,
    generate_statements,
)

FACTOR_METRICS = {
    "value": {"pe": False, "pb": False, "free_cash_flow_yield": True},
    "quality": {"roe": True, "roce": True, "ebitda_margin": True, "net_profit_margin": True},
    "growth": {"revenue_growth": True, "earnings_growth": True},
    "financial_strength": {"debt_equity": False, "current_ratio": True},
    "cash_generation": {"free_cash_flow_yield": True, "operating_cash_conversion": True},
}
STATEMENT_LAG_DAYS = 90
TRADING_DAYS_PER_YEAR = 252
FACTOR_WEIGHT_SCHEMA_VERSION = 1
DEFAULT_FACTOR_WEIGHTS = {name: 1.0 for name in FACTOR_METRICS}


def _safe_div(numerator: float | None, denominator: float | None) -> float | None:
    if numerator is None or denominator in (None, 0):
        return None
    return numerator / denominator


def _statement_metrics(current: dict, previous: dict | None, price: float) -> dict:
    shares = current.get("shares_outstanding")
    equity = current.get("equity")
    debt = current.get("debt")
    revenue = current.get("revenue")
    profit = current.get("net_profit")
    ebit = current.get("ebit")
    ocf = current.get("operating_cash_flow")
    fcf = current.get("free_cash_flow")
    eps = current.get("eps")
    bvps = _safe_div(equity, shares)
    return {
        "pe": price / eps if eps is not None and eps > 0 else None,
        "pb": _safe_div(price, bvps) if bvps is not None and bvps > 0 else None,
        "roe": _safe_div(profit, equity) if equity is not None and equity > 0 else None,
        "roce": _safe_div(ebit, (equity + debt)) if equity is not None and debt is not None and equity + debt > 0 else None,
        "debt_equity": _safe_div(debt, equity) if equity is not None and equity > 0 else None,
        "current_ratio": _safe_div(current.get("current_assets"), current.get("current_liabilities")),
        "ebitda_margin": _safe_div(current.get("ebitda"), revenue),
        "net_profit_margin": _safe_div(profit, revenue),
        "revenue_growth": _safe_div(revenue - previous.get("revenue"), previous.get("revenue")) if previous and revenue is not None and previous.get("revenue") else None,
        "earnings_growth": _safe_div(profit - previous.get("net_profit"), abs(previous.get("net_profit"))) if previous and profit is not None and previous.get("net_profit") not in (None, 0) else None,
        "free_cash_flow_yield": _safe_div(fcf, price * shares) if shares else None,
        "operating_cash_conversion": _safe_div(ocf, profit) if profit is not None and profit > 0 else None,
    }


def _normalise_factor_weights(weights: dict[str, float] | None = None) -> dict[str, float]:
    """Validate schema-v1 factor weights and normalize them to a unit sum."""
    supplied = DEFAULT_FACTOR_WEIGHTS if weights is None else weights
    if not isinstance(supplied, dict) or set(supplied) != set(FACTOR_METRICS):
        raise ValueError("factor_weights must contain exactly the five supported factor names")
    values = {}
    for name in FACTOR_METRICS:
        value = supplied[name]
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value) or value < 0:
            raise ValueError(f"factor weight {name} must be a finite non-negative number")
        values[name] = float(value)
    total = sum(values.values())
    if total <= 0:
        raise ValueError("at least one factor weight must be greater than zero")
    return {name: value / total for name, value in values.items()}


def _score_cross_section(rows: list[dict], factor_weights: dict[str, float] | None = None) -> list[dict]:
    """Cross-sectional mid-rank percentiles over finite numeric observations only."""
    weights = _normalise_factor_weights(factor_weights)
    scored = []
    for row in rows:
        clean = dict(row)
        metrics = row.get("metrics")
        clean["metrics"] = metrics if isinstance(metrics, dict) else {}
        clean["factor_scores"] = {name: None for name in FACTOR_METRICS}
        scored.append(clean)
    for factor, metrics in FACTOR_METRICS.items():
        metric_scores: list[list[float]] = [[] for _ in scored]
        for metric, higher_is_better in metrics.items():
            valid = []
            for idx, row in enumerate(scored):
                value = row["metrics"].get(metric)
                if isinstance(value, (int, float)) and not isinstance(value, bool) and isfinite(value):
                    valid.append((idx, float(value)))
            ordered = sorted(value for _, value in valid)
            n = len(ordered)
            if not n:
                continue
            for idx, value in valid:
                below = sum(v < value for v in ordered)
                equal = sum(v == value for v in ordered)
                percentile = 100.0 * (below + (equal + 1) / 2) / n
                metric_scores[idx].append(percentile if higher_is_better else 100.0 - percentile)
        for idx, values in enumerate(metric_scores):
            scored[idx]["factor_scores"][factor] = round(mean(values), 4) if values else None
    for row in scored:
        available = [(name, value) for name, value in row["factor_scores"].items()
                     if value is not None and weights[name] > 0]
        row["factor_coverage"] = sum(value is not None for value in row["factor_scores"].values())
        weight_total = sum(weights[name] for name, _ in available)
        row["score"] = (sum(value * weights[name] for name, value in available) / weight_total
                        if len(available) >= 3 and weight_total > 0 else None)
    return scored


def _annualized_metrics(returns: list[float]) -> dict:
    if not returns:
        return {"cagr": None, "volatility": None, "sharpe": None, "sortino": None,
                "max_drawdown": None, "win_rate": None, "profit_factor": None}
    wealth = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for ret in returns:
        wealth *= max(0.0, 1.0 + ret)
        peak = max(peak, wealth)
        if peak:
            max_drawdown = min(max_drawdown, wealth / peak - 1.0)
    years = len(returns) / TRADING_DAYS_PER_YEAR
    cagr = wealth ** (1 / years) - 1 if years > 0 and wealth > 0 else (-1.0 if wealth == 0 else None)
    volatility = (sum((r - mean(returns)) ** 2 for r in returns) / max(1, len(returns) - 1)) ** .5 * sqrt(TRADING_DAYS_PER_YEAR) if len(returns) > 1 else 0.0
    downside = [min(r, 0.0) for r in returns]
    downside_dev = (sum(r * r for r in downside) / len(downside)) ** .5 * sqrt(TRADING_DAYS_PER_YEAR)
    daily_mean = mean(returns)
    sharpe = daily_mean / (volatility / sqrt(TRADING_DAYS_PER_YEAR)) * sqrt(TRADING_DAYS_PER_YEAR) if volatility > 0 else None
    sortino = daily_mean * TRADING_DAYS_PER_YEAR / downside_dev if downside_dev > 0 else None
    gains = sum(r for r in returns if r > 0)
    losses = -sum(r for r in returns if r < 0)
    return {
        "cagr": cagr, "volatility": volatility, "sharpe": sharpe,
        "sortino": sortino, "max_drawdown": max_drawdown,
        "win_rate": sum(r > 0 for r in returns) / len(returns),
        "profit_factor": gains / losses if losses else None,
    }


def run_factor_backtest(
    start: date,
    end: date,
    company_count: int = 20,
    top_n: int = 5,
    rebalance_months: int = 3,
    transaction_cost_bps: float = 10.0,
    slippage_bps: float = 5.0,
    min_median_daily_turnover: float = 0.0,
    seed: int = 20261228,
    factor_weights: dict[str, float] | None = None,
) -> dict:
    """Run a quarterly/monthly long-only top-factor portfolio vs equal-weight benchmark.

    A statement is usable only after fiscal year-end + 90 days. Portfolio
    weights are established at the rebalance close and earn returns from the
    following session. Adjusted close is used as a total-return proxy.
    """
    if start >= end:
        raise ValueError("start must be before end")
    if not 5 <= company_count <= 100:
        raise ValueError("company_count must be between 5 and 100")
    if not 1 <= top_n <= company_count:
        raise ValueError("top_n must be between 1 and company_count")
    if rebalance_months not in (1, 3, 6, 12):
        raise ValueError("rebalance_months must be 1, 3, 6, or 12")
    if not 0 <= transaction_cost_bps <= 500 or not 0 <= slippage_bps <= 500:
        raise ValueError("cost and slippage must be between 0 and 500 bps")
    if min_median_daily_turnover < 0:
        raise ValueError("min_median_daily_turnover cannot be negative")
    normalized_weights = _normalise_factor_weights(factor_weights)

    companies = generate_companies(company_count, seed)
    price_rows: dict[str, list[dict]] = {}
    price_maps: dict[str, dict[date, dict]] = {}
    statements: dict[str, list[dict]] = {}
    for company in companies:
        rows = generate_prices(company, start - timedelta(days=1830), end, seed)
        price_rows[company["symbol"]] = rows
        price_maps[company["symbol"]] = {date.fromisoformat(r["date"]): r for r in rows}
        statements[company["symbol"]] = generate_statements(company)["annual"]

    sessions = CALENDARS["XNSE"].sessions(start, end)
    if len(sessions) < 3:
        raise ValueError("date range must contain at least three market sessions")
    rebalance_dates = []
    for idx, day in enumerate(sessions):
        next_day = sessions[idx + 1] if idx + 1 < len(sessions) else None
        if next_day is None:
            continue
        if day.month % rebalance_months == 0 and (next_day.month != day.month):
            rebalance_dates.append(day)
    if not rebalance_dates or rebalance_dates[0] == sessions[0]:
        rebalance_dates = [d for d in rebalance_dates if d != sessions[0]]

    daily_strategy: list[float] = []
    daily_benchmark: list[float] = []
    events = []
    holdings: dict[str, float] = {}
    benchmark_holdings: dict[str, float] = {}
    cash_weight = 1.0
    benchmark_cash = 1.0
    total_turnover = 0.0
    total_cost = 0.0
    eligible_counts = []
    rebalance_set = set(rebalance_dates)
    previous_session = None

    for idx, day in enumerate(sessions):
        if previous_session is not None:
            strategy_ret = 0.0
            benchmark_ret = 0.0
            for symbol, weight in holdings.items():
                prev = price_maps[symbol].get(previous_session)
                curr = price_maps[symbol].get(day)
                if prev and curr and prev["adjusted_close"] > 0:
                    ret = curr["adjusted_close"] / prev["adjusted_close"] - 1
                elif prev and not curr:
                    # Conservative delisting/suspension proxy: a held name with
                    # no subsequent bar is marked to zero, not silently dropped.
                    ret = -1.0
                else:
                    ret = 0.0
                strategy_ret += weight * ret
            for symbol, weight in benchmark_holdings.items():
                prev = price_maps[symbol].get(previous_session)
                curr = price_maps[symbol].get(day)
                if prev and curr and prev["adjusted_close"] > 0:
                    ret = curr["adjusted_close"] / prev["adjusted_close"] - 1
                elif prev and not curr:
                    ret = -1.0
                else:
                    ret = 0.0
                benchmark_ret += weight * ret
            daily_strategy.append(strategy_ret)
            daily_benchmark.append(benchmark_ret)
        previous_session = day
        if day in rebalance_set:
            candidates = []
            for company in companies:
                symbol = company["symbol"]
                row = price_maps[symbol].get(day)
                if row is None or day < date.fromisoformat(company["listing_date"]):
                    continue
                history = [price_maps[symbol].get(d) for d in sessions[max(0, idx - 59):idx + 1]]
                turnover_values = [r["close"] * r["volume"] for r in history if r is not None]
                if len(turnover_values) < 20:
                    continue
                median_turnover = sorted(turnover_values)[len(turnover_values) // 2]
                if median_turnover < min_median_daily_turnover:
                    continue
                available = [s for s in statements[symbol]
                             if date(s["year"] + 1, 3, 31) <= day]
                if not available:
                    continue
                current = available[-1]
                previous = next((s for s in statements[symbol] if s["year"] == current["year"] - 1), None)
                metrics = _statement_metrics(current, previous, row["adjusted_close"])
                candidates.append({
                    "symbol": symbol, "sector": company["sector"],
                    "scenario": company["scenario"], "metrics": metrics,
                    "statement_year": current["year"],
                    "statement_available_date": date(current["year"] + 1, 3, 31).isoformat(),
                })
            eligible_counts.append(len(candidates))
            scored = _score_cross_section(candidates, normalized_weights)
            ranked = sorted((r for r in scored if r["score"] is not None),
                            key=lambda r: (-r["score"], -r["factor_coverage"], r["symbol"]))
            chosen = ranked[:top_n]
            new_holdings = {r["symbol"]: 1.0 / len(chosen) for r in chosen} if chosen else {}
            new_benchmark = {r["symbol"]: 1.0 / len(candidates) for r in candidates} if candidates else {}

            def turnover(old: dict, new: dict, old_cash: float, new_cash: float) -> float:
                symbols = set(old) | set(new)
                return .5 * (sum(abs(new.get(s, 0.0) - old.get(s, 0.0)) for s in symbols)
                             + abs(new_cash - old_cash))

            strategy_turnover = turnover(holdings, new_holdings, cash_weight, 1.0 - sum(new_holdings.values()))
            benchmark_turnover = turnover(benchmark_holdings, new_benchmark, benchmark_cash, 1.0 - sum(new_benchmark.values()))
            cost_rate = (transaction_cost_bps + slippage_bps) / 10000.0
            strategy_cost = strategy_turnover * cost_rate
            benchmark_cost = benchmark_turnover * cost_rate
            total_turnover += strategy_turnover
            total_cost += strategy_cost
            holdings, cash_weight = new_holdings, 1.0 - sum(new_holdings.values())
            benchmark_holdings, benchmark_cash = new_benchmark, 1.0 - sum(new_benchmark.values())
            events.append({
                "date": day.isoformat(), "eligible_companies": len(candidates),
                "selected_symbols": list(holdings), "turnover": round(strategy_turnover, 6),
                "transaction_cost_bps": transaction_cost_bps,
                "slippage_bps": slippage_bps,
                "strategy_cost_pct": round(strategy_cost * 100, 6),
                "benchmark_symbols": len(benchmark_holdings),
                "statement_lag_days": STATEMENT_LAG_DAYS,
            })
            if strategy_cost and daily_strategy:
                daily_strategy[-1] -= strategy_cost
                daily_benchmark[-1] -= benchmark_cost

        previous_session = day

    strategy_metrics = _annualized_metrics(daily_strategy)
    benchmark_metrics = _annualized_metrics(daily_benchmark)
    return {
        "simulated_data": True,
        "data_source": "SYNTHETIC",
        "methodology": {
            "strategy": f"Top {top_n} companies by schema-v{FACTOR_WEIGHT_SCHEMA_VERSION} weighted average of available cross-sectional factor percentiles",
            "factor_weight_schema_version": FACTOR_WEIGHT_SCHEMA_VERSION,
            "benchmark": "Equal-weight eligible synthetic universe, reset on the same rebalance dates",
            "rebalance_months": rebalance_months,
            "statement_lag_days": STATEMENT_LAG_DAYS,
            "execution": "Rebalance at session close; portfolio earns returns from the next session",
            "price_series": "Adjusted close total-return proxy; generated corporate-action adjustment",
            "cost_model": "One-way traded notional multiplied by transaction_cost_bps + slippage_bps",
            "liquidity_filter": "Trailing median daily traded value; zero disables the filter",
            "universe": "Fixed deterministic fictional company master; listing dates and missing/delisted bars are respected",
            "missing_price_policy": "A held security with a missing subsequent bar is conservatively marked to zero",
            "limitations": [
                "Synthetic data only; not evidence of real-world predictive performance.",
                "Annual statement availability is approximated as 31 March after fiscal year-end.",
                "Adjusted close and corporate-action handling are simplified simulation proxies.",
                "The synthetic universe is fixed; this is not a production point-in-time security master.",
            ],
        },
        "period": {"start": start.isoformat(), "end": end.isoformat(), "sessions": len(sessions)},
        "parameters": {
            "company_count": company_count, "top_n": top_n,
            "factor_weight_schema_version": FACTOR_WEIGHT_SCHEMA_VERSION,
            "factor_weights": normalized_weights,
            "transaction_cost_bps": transaction_cost_bps, "slippage_bps": slippage_bps,
            "min_median_daily_turnover": min_median_daily_turnover, "seed": seed,
        },
        "results": {
            "strategy": strategy_metrics, "benchmark": benchmark_metrics,
            "excess_cagr": (strategy_metrics["cagr"] - benchmark_metrics["cagr"])
            if strategy_metrics["cagr"] is not None and benchmark_metrics["cagr"] is not None else None,
            "rebalances": len(events), "average_eligible_companies": mean(eligible_counts) if eligible_counts else 0,
            "cumulative_turnover": total_turnover, "cumulative_strategy_cost_pct": total_cost * 100,
        },
        "rebalance_history": events,
        "warning": "Synthetic research simulation only. No investment recommendation or forecast.",
    }
