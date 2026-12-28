"""Deterministic, fictional India-equity data for isolated development only.

All tickers use the NXQ namespace and are not NSE/BSE identifiers. The
generator is pure: it does not connect to a database or external provider.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from functools import lru_cache

from app.markets.calendars import CALENDARS

SEED = 20261228
SECTORS = {
    "Banking": ["Retail Banking", "Private Banking"],
    "Financial Services": ["NBFC", "Asset Management"],
    "Information Technology": ["Software Services", "Cloud Platforms"],
    "Pharmaceuticals": ["Generics", "Specialty Pharma"],
    "Automotive": ["Passenger Vehicles", "Auto Components"],
    "Consumer Goods": ["FMCG", "Household Products"],
    "Energy": ["Renewables", "Power Generation"],
    "Infrastructure": ["Engineering", "Construction"],
    "Telecommunications": ["Telecom Services", "Network Equipment"],
    "Manufacturing": ["Industrial Equipment", "Electronics"],
    "Healthcare": ["Hospitals", "Diagnostics"],
    "Retail": ["General Retail", "E-commerce"],
}
SCENARIOS = (
    "profitable", "high_growth", "distressed", "negative_earnings",
    "high_debt", "declining_revenue", "negative_operating_cashflow",
    "dividend_payer", "stock_split", "incomplete_disclosure",
    "newly_listed", "inactive", "profitable", "high_growth",
    "high_debt", "dividend_payer", "declining_revenue",
    "negative_earnings", "incomplete_disclosure", "profitable",
)
NAMES = [
    "Asterion Banking", "Bluepeak Finance", "Cobalt Digital Systems",
    "Dawnlight Therapeutics", "Evertrail Motors", "Fernway Consumer",
    "Granite Solarworks", "Horizon Infra Projects", "Ionwave Telecom",
    "Juniper Industrial", "Keystone Health", "Lattice Retail",
    "Meridian Capital", "Northstar Software", "Oakline Pharma",
    "Pioneer Auto Systems", "Quartz Energy", "Redwood Diagnostics",
    "Silverline Networks", "Truform Manufacturing",
]


def _scenario_volatility(scenario: str) -> float:
    return {"distressed": .065, "high_growth": .035, "newly_listed": .055,
            "inactive": .025, "declining_revenue": .04}.get(scenario, .022)


def generate_companies(count: int = 20, seed: int = SEED) -> list[dict]:
    if count < 1 or count > 500:
        raise ValueError("count must be between 1 and 500")
    rng = random.Random(seed)
    sectors = list(SECTORS.items())
    companies = []
    for i in range(count):
        sector, industries = sectors[i % len(sectors)]
        scenario = SCENARIOS[i % len(SCENARIOS)]
        companies.append({
            "id": f"SIM-IN-{i + 1:04d}",
            "symbol": f"NXQ{i + 1:03d}",
            "name": NAMES[i] if i < len(NAMES) else f"Nextiquity Fictional Co {i + 1:03d}",
            "sector": sector,
            "industry": industries[i % len(industries)],
            "market_cap_class": ("large", "mid", "small")[i % 3],
            "listing_date": (date(2026, 1, 15) if scenario == "newly_listed" else date(2022 + (i % 5), 1 + (i % 12), 1 + (i % 25))).isoformat(),
            "exchange": "SIMULATED_NSE_CALENDAR",
            "trading_status": "suspended" if scenario == "inactive" else "active",
            "scenario": scenario,
            "initial_price": round(rng.uniform(80, 2400), 2),
        })
    return companies


def _market_return(day: date) -> float:
    # Fixed historical-style regimes: bull, correction, sideways, volatility spike.
    if date(2022, 1, 1) <= day < date(2022, 10, 1):
        return -.00015
    if date(2022, 10, 1) <= day < date(2024, 1, 1):
        return .00055
    if date(2024, 1, 1) <= day < date(2024, 5, 1):
        return -.00085
    if date(2024, 5, 1) <= day < date(2025, 7, 1):
        return .00035
    if date(2025, 7, 1) <= day < date(2025, 9, 1):
        return .0015 if day.weekday() % 2 else -.0020
    return .0002


def generate_corporate_actions(company: dict, sessions: list[date]) -> list[dict]:
    scenario = company["scenario"]
    actions = []
    if len(sessions) < 100:
        return actions
    if scenario in {"dividend_payer", "profitable", "high_growth"}:
        for idx in (len(sessions) // 3, 2 * len(sessions) // 3):
            actions.append({"symbol": company["symbol"], "action_type": "cash_dividend",
                            "effective_date": sessions[idx].isoformat(), "cash_amount": round(company["initial_price"] * .006, 2),
                            "split_ratio": None, "new_symbol": None})
    if scenario == "stock_split":
        idx = len(sessions) // 2
        actions.append({"symbol": company["symbol"], "action_type": "stock_split",
                        "effective_date": sessions[idx].isoformat(), "cash_amount": None,
                        "split_ratio": 2.0, "new_symbol": None})
    if company["id"].endswith("0005"):
        actions.append({"symbol": company["symbol"], "action_type": "bonus_issue",
                        "effective_date": sessions[len(sessions) * 3 // 4].isoformat(),
                        "cash_amount": None, "split_ratio": 1.5, "new_symbol": None})
    if company["id"].endswith("0007"):
        actions.append({"symbol": company["symbol"], "action_type": "rights_issue",
                        "effective_date": sessions[len(sessions) * 4 // 5].isoformat(),
                        "cash_amount": None, "split_ratio": 1.1, "new_symbol": None})
    if company["id"].endswith("0009"):
        actions.append({"symbol": company["symbol"], "action_type": "symbol_change",
                        "effective_date": sessions[len(sessions) * 9 // 10].isoformat(),
                        "cash_amount": None, "split_ratio": None, "new_symbol": "NXQ009A"})
    return sorted(actions, key=lambda x: x["effective_date"])


def generate_prices(company: dict, start: date, end: date, seed: int = SEED) -> list[dict]:
    sessions = CALENDARS["XNSE"].sessions(start, end)
    if company["scenario"] == "newly_listed":
        listing = date.fromisoformat(company["listing_date"])
        sessions = [d for d in sessions if d >= listing]
    if company["scenario"] == "inactive":
        sessions = [d for d in sessions if d < date(2025, 1, 1)]
    if not sessions:
        return []
    rng = random.Random(f"{seed}:{company['symbol']}")
    actions = generate_corporate_actions(company, sessions)
    adjusted_values = []
    adjusted = company["initial_price"]
    for day in sessions:
        market = _market_return(day)
        vol = _scenario_volatility(company["scenario"])
        drift = market + (0.0008 if company["scenario"] == "high_growth" else 0)
        if company["scenario"] == "declining_revenue":
            drift -= .0008
        if company["scenario"] == "distressed":
            drift -= .0012
        if day.month in (3, 10) and day.year == 2024:
            drift += rng.choice([-.045, -.025, .018])
        adjusted *= max(.90, 1 + drift + rng.gauss(0, vol))
        adjusted_values.append(adjusted)

    # Adjusted close is the smooth, split/dividend-adjusted series. Raw OHLC
    # reverses those factors: split ratios apply from the effective session;
    # cash-dividend factors apply to pre-ex-date raw prices only.
    split_events = [(date.fromisoformat(a["effective_date"]), a["split_ratio"])
                    for a in actions if a["split_ratio"]]
    dividend_events = []
    session_index = {day: idx for idx, day in enumerate(sessions)}
    for action in actions:
        if action["action_type"] == "cash_dividend":
            idx = session_index[date.fromisoformat(action["effective_date"])]
            if idx > 0:
                prior = adjusted_values[idx - 1]
                cash = min(action["cash_amount"], prior * .02)
                dividend_events.append((idx, max(.01, (prior - cash) / prior)))

    rows = []
    for idx, (day, adjusted_close) in enumerate(zip(sessions, adjusted_values)):
        split_factor = 1.0
        for effective, ratio in split_events:
            if day >= effective:
                split_factor *= ratio
        dividend_factor = 1.0
        for effective_idx, factor in dividend_events:
            if idx < effective_idx:
                dividend_factor *= factor
        adjustment_factor = split_factor * dividend_factor
        close = adjusted_close / adjustment_factor
        opening = close * (1 + rng.gauss(0, _scenario_volatility(company["scenario"]) * .25))
        high = max(opening, close) * (1 + abs(rng.gauss(0, _scenario_volatility(company["scenario"]) * .25)))
        low = min(opening, close) * (1 - min(.35, abs(rng.gauss(0, _scenario_volatility(company["scenario"]) * .25))))
        volume = int(rng.lognormvariate(12.0, .65) * split_factor)
        rows.append({
            "symbol": company["symbol"], "date": day.isoformat(),
            "open": round(opening, 4), "high": round(high, 4),
            "low": round(low, 4), "close": round(close, 4),
            "adjusted_close": round(adjusted_close, 4), "volume": volume,
        })
    return rows


def generate_statements(company: dict, as_of_year: int = 2026) -> dict:
    """Generate internally reconciling annual and quarterly statement records."""
    rng = random.Random(f"{SEED}:{company['symbol']}:financials")
    scenario = company["scenario"]
    annual, quarterly = [], []
    revenue = rng.uniform(800, 18000)
    for year in range(as_of_year - 4, as_of_year + 1):
        if scenario == "declining_revenue":
            revenue *= .88
        elif scenario == "high_growth":
            revenue *= 1.22
        else:
            revenue *= 1.06
        margin = .20 if scenario not in {"distressed", "negative_earnings"} else -.04
        ebitda = revenue * margin
        depreciation = revenue * .045
        ebit = ebitda - depreciation
        interest = revenue * (.14 if scenario == "high_debt" else .035)
        pbt = ebit - interest
        tax = max(0, pbt * .25)
        net_profit = pbt - tax
        cash = revenue * (.08 if scenario != "negative_operating_cashflow" else -.03)
        capex = revenue * .06
        annual_record = {
            "year": year, "period_type": "annual", "basis": "consolidated",
            "revenue": round(revenue, 2), "operating_expenses": round(revenue - ebitda, 2),
            "ebitda": round(ebitda, 2), "depreciation": round(depreciation, 2),
            "ebit": round(ebit, 2), "interest_expense": round(interest, 2),
            "profit_before_tax": round(pbt, 2), "tax_expense": round(tax, 2),
            "net_profit": round(net_profit, 2), "shares_outstanding": 100,
            "eps": round(net_profit / 100, 2),
            "total_assets": round(revenue * 1.8, 2), "current_assets": round(revenue * .55, 2),
            "non_current_assets": round(revenue * 1.25, 2),
            "total_liabilities": round(revenue * (1.4 if scenario == "high_debt" else .9), 2),
            "current_liabilities": round(revenue * (.56 if scenario == "high_debt" else .36), 2),
            "non_current_liabilities": round(revenue * (.84 if scenario == "high_debt" else .54), 2),
            "equity": round(revenue * (.4 if scenario == "high_debt" else .9), 2), "cash": round(revenue * .12, 2),
            "debt": round(revenue * (1.2 if scenario == "high_debt" else .25), 2),
            "operating_cash_flow": round(cash, 2), "investing_cash_flow": round(-capex * 1.2, 2),
            "financing_cash_flow": round(revenue * .01, 2), "capital_expenditure": round(capex, 2),
            "free_cash_flow": round(cash - capex, 2),
            "disclosure_complete": scenario != "incomplete_disclosure",
        }
        if scenario == "incomplete_disclosure":
            annual_record["cash"] = None
            annual_record["debt"] = None
            annual_record["current_liabilities"] = None
        annual.append(annual_record)
        # Each quarter is exactly one fourth of annual flow values; balance-sheet
        # stocks are period-end values and are intentionally not summed.
        flow_fields = ("revenue", "operating_expenses", "ebitda", "depreciation", "ebit",
                       "interest_expense", "profit_before_tax", "tax_expense", "net_profit",
                       "operating_cash_flow", "investing_cash_flow", "financing_cash_flow",
                       "capital_expenditure", "free_cash_flow")
        for q in range(1, 5):
            record = {"year": year, "quarter": q, "period_type": "quarterly",
                      "basis": "consolidated", "disclosure_complete": annual_record["disclosure_complete"]}
            for field in flow_fields:
                record[field] = round(annual_record[field] / 4, 2)
            record.update({k: annual_record[k] for k in ("total_assets", "current_assets",
                "non_current_assets", "total_liabilities", "current_liabilities",
                "non_current_liabilities", "equity", "cash", "debt")})
            record["eps"] = round(annual_record["eps"] / 4, 2)
            record["shares_outstanding"] = annual_record["shares_outstanding"]
            quarterly.append(record)
    return {"annual": annual, "quarterly": quarterly}


def calculate_ratios(financial: dict, market_price: float, previous_financial: dict | None = None) -> dict:
    def divide(numerator, denominator):
        return None if numerator is None or denominator is None or denominator == 0 else numerator / denominator
    revenue = financial.get("revenue")
    net_profit = financial.get("net_profit")
    equity = financial.get("equity")
    debt = financial.get("debt")
    current_assets = financial.get("current_assets")
    liabilities = financial.get("current_liabilities")
    ebit = financial.get("ebit")
    return {
        "pe": divide(market_price, financial.get("eps")) if financial.get("eps", 0) > 0 else None,
        "pb": divide(market_price, divide(equity, financial.get("shares_outstanding"))) if equity and equity > 0 and financial.get("shares_outstanding") else None,
        "roe": divide(net_profit, equity) if equity and equity > 0 else None,
        "roce": divide(ebit, equity + debt) if equity and equity > 0 and debt is not None else None,
        "debt_equity": divide(debt, equity) if equity and equity > 0 and debt is not None else None,
        "current_ratio": divide(current_assets, liabilities),
        "ebitda_margin": divide(financial.get("ebitda"), revenue),
        "net_profit_margin": divide(net_profit, revenue),
        "revenue_growth": divide(revenue - previous_financial.get("revenue"), previous_financial.get("revenue")) if previous_financial and previous_financial.get("revenue") else None,
        "earnings_growth": divide(net_profit - previous_financial.get("net_profit"), abs(previous_financial.get("net_profit"))) if previous_financial and previous_financial.get("net_profit") not in (None, 0) else None,
        "free_cash_flow_yield": divide(financial.get("free_cash_flow"), market_price * financial.get("shares_outstanding")) if financial.get("shares_outstanding") else None,
    }


@lru_cache(maxsize=8)
def generate_dataset(start: date, end: date, count: int = 20, seed: int = SEED) -> dict:
    companies = generate_companies(count, seed)
    result = {"seed": seed, "market": "IN-SIMULATED", "companies": [],
              "prices": {}, "financials": {}, "ratios": {}, "corporate_actions": []}
    for company in companies:
        prices = generate_prices(company, start, end, seed)
        actions = generate_corporate_actions(company, [date.fromisoformat(p["date"]) for p in prices])
        result["companies"].append({k: v for k, v in company.items() if k != "initial_price"})
        result["prices"][company["symbol"]] = prices
        statements = generate_statements(company)
        result["financials"][company["symbol"]] = statements
        latest = statements["annual"][-1]
        previous = statements["annual"][-2] if len(statements["annual"]) > 1 else None
        last_price = prices[-1]["close"] if prices else None
        result["ratios"][company["symbol"]] = calculate_ratios(latest, last_price, previous) if last_price else {}
        result["corporate_actions"].extend(actions)
    return result


def available_range(range_: str, end: date) -> date:
    days = {"1mo": 31, "3mo": 92, "6mo": 183, "1y": 366, "2y": 732,
            "5y": 1830, "max": 1830}.get(range_, 366)
    return end - timedelta(days=days)
