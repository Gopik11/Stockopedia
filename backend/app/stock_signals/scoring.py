"""Pure scoring functions — no DB, network, or clock access, so every rule here
is unit-testable against hand-built inputs.

All four component scores are 0-10 and cross-sectional: a stock is scored
relative to the rest of the universe on the same day, not against absolute
thresholds someone picked. A missing input never gets invented; it scores a
neutral 5.0 and is written into that stock's `assumptions`.
"""

from dataclasses import dataclass, field
from statistics import median

ENGINE_VERSION = "stock-signals-v1"

WEIGHTS = {"financial": 0.30, "trend": 0.25, "sector": 0.20, "sentiment": 0.25}
HORIZON_LOOKBACK_DAYS = {"day": 5, "week": 20, "month": 60}
LONG_TREND_DAYS = 120
NEUTRAL = 5.0

LIKELY_UP = "Likely Up"
NEUTRAL_LABEL = "Neutral / Uncertain"
LIKELY_DOWN = "Likely Down"

# (key, display name, higher_is_better, display format)
# "pct": a fraction shown as a percent (0.34 -> 34.0%). "de": Yahoo's
# percentage-style debt/equity (187.2 means 1.87x). "ratio": shown as-is.
FINANCIAL_METRICS = [
    ("roe", "ROE", True, "pct"),
    ("roa", "ROA", True, "pct"),
    ("profit_margin", "Profit margin", True, "pct"),
    ("debt_to_equity", "Debt/Equity", False, "de"),
    ("trailing_pe", "Trailing P/E", False, "ratio"),
    ("peg_ratio", "PEG", False, "ratio"),
]
# For these, a zero/negative value means losses or negative growth, which is
# worse than any positive multiple, not better — ranked last, not first.
NON_POSITIVE_IS_WORST = {"trailing_pe", "peg_ratio"}


@dataclass
class SymbolInputs:
    symbol: str
    name: str
    sector: str
    closes: list[float]
    fundamentals: dict | None = None
    company_sentiment: float | None = None
    sentiment_rationale: str | None = None
    assumptions: list[str] = field(default_factory=list)


@dataclass
class SymbolScore:
    symbol: str
    name: str
    sector: str
    financial_score: float
    trend_scores: dict[str, float]
    sector_score: float
    sentiment_score: float
    composites: dict[str, float]
    directions: dict[str, str]
    key_reasons: list[str]
    assumptions: list[str]
    inputs: dict


def trailing_return(closes: list[float], days: int) -> float | None:
    if len(closes) <= days or closes[-1 - days] == 0:
        return None
    return closes[-1] / closes[-1 - days] - 1.0


def percentile_ranks(values: dict[str, float | None], higher_is_better: bool = True) -> dict[str, float | None]:
    """Each non-None value's position in [0, 1] among the non-None values
    (1.0 = best). Ties share the average of their ranks; a single value gets
    0.5. None stays None."""
    present = {key: value for key, value in values.items() if value is not None}
    result: dict[str, float | None] = {key: None for key in values}
    if not present:
        return result
    if len(present) == 1:
        result[next(iter(present))] = 0.5
        return result

    ordered = sorted(present.items(), key=lambda item: item[1])
    n = len(ordered)
    i = 0
    while i < n:
        j = i
        while j + 1 < n and ordered[j + 1][1] == ordered[i][1]:
            j += 1
        average_rank = (i + j) / 2
        fraction = average_rank / (n - 1)
        for k in range(i, j + 1):
            result[ordered[k][0]] = fraction if higher_is_better else 1.0 - fraction
        i = j + 1
    return result


def direction_label(composite: float) -> str:
    if composite >= 70:
        return LIKELY_UP
    if composite >= 40:
        return NEUTRAL_LABEL
    return LIKELY_DOWN


def composite_score(financial: float, trend: float, sector: float, sentiment: float) -> float:
    return round(
        10
        * (
            WEIGHTS["financial"] * financial
            + WEIGHTS["trend"] * trend
            + WEIGHTS["sector"] * sector
            + WEIGHTS["sentiment"] * sentiment
        ),
        2,
    )


def sentiment_to_score(value: float) -> float:
    """-1..1 → 0..10."""
    clamped = max(-1.0, min(1.0, value))
    return (clamped + 1.0) / 2.0 * 10.0


def _format_metric(value: float, display: str) -> str:
    if display == "pct":
        return f"{value * 100:.1f}%"
    if display == "de":
        return f"{value / 100:.2f}x"
    return f"{value:.2f}"


def _standing(pct: float) -> str:
    """pct is the 0-1 position among the universe (1 = best)."""
    if pct >= 0.5:
        return f"top {max(1, round((1 - pct) * 100))}% of the universe"
    return f"bottom {max(1, round(pct * 100))}% of the universe"


def _format_return(value: float) -> str:
    return f"{value * 100:+.1f}%"


def score_universe(inputs: list[SymbolInputs], macro_sentiment: float | None) -> list[SymbolScore]:
    """Scores every symbol relative to the rest of `inputs`. Returns scores
    sorted by the week composite, highest first."""
    returns = {
        item.symbol: {
            **{horizon: trailing_return(item.closes, days) for horizon, days in HORIZON_LOOKBACK_DAYS.items()},
            "long": trailing_return(item.closes, LONG_TREND_DAYS),
        }
        for item in inputs
    }

    metric_percentiles: dict[str, dict[str, float | None]] = {}
    for key, _label, higher_is_better, _pct in FINANCIAL_METRICS:
        raw: dict[str, float | None] = {}
        for item in inputs:
            value = (item.fundamentals or {}).get(key)
            if value is not None and key in NON_POSITIVE_IS_WORST and value <= 0:
                value = float("inf")
            raw[item.symbol] = value
        metric_percentiles[key] = percentile_ranks(raw, higher_is_better=higher_is_better)

    horizon_percentiles = {
        horizon: percentile_ranks({item.symbol: returns[item.symbol][horizon] for item in inputs})
        for horizon in HORIZON_LOOKBACK_DAYS
    }

    sector_members: dict[str, list[float]] = {}
    for item in inputs:
        week_return = returns[item.symbol]["week"]
        if week_return is not None:
            sector_members.setdefault(item.sector, []).append(week_return)
    sector_medians = {sector: median(values) for sector, values in sector_members.items()}
    sector_percentiles = percentile_ranks(dict(sector_medians))
    sector_rank_order = sorted(sector_medians, key=lambda s: sector_medians[s], reverse=True)

    sector_sentiments: dict[str, list[float]] = {}
    for item in inputs:
        if item.company_sentiment is not None:
            sector_sentiments.setdefault(item.sector, []).append(item.company_sentiment)

    scores: list[SymbolScore] = []
    for item in inputs:
        assumptions = list(item.assumptions)
        symbol_returns = returns[item.symbol]

        # Financial strength
        available = [
            (key, label, pct_flag, metric_percentiles[key][item.symbol])
            for key, label, _hib, pct_flag in FINANCIAL_METRICS
            if metric_percentiles[key][item.symbol] is not None
        ]
        if len(available) >= 2:
            financial = sum(p for *_rest, p in available) / len(available) * 10
        else:
            financial = NEUTRAL
            assumptions.append("Fewer than 2 financial ratios available; financial strength set to neutral 5.0")

        # Trend strength per horizon
        long_return = symbol_returns["long"]
        if long_return is None:
            assumptions.append(f"Under {LONG_TREND_DAYS} days of price history; long-term trend alignment treated as neutral")
        trend_scores: dict[str, float] = {}
        for horizon, days in HORIZON_LOOKBACK_DAYS.items():
            pct = horizon_percentiles[horizon][item.symbol]
            if pct is None:
                trend_scores[horizon] = NEUTRAL
                assumptions.append(f"Under {days + 1} days of price history; {horizon} trend set to neutral 5.0")
                continue
            horizon_return = symbol_returns[horizon]
            if long_return is None:
                alignment = 1.5
            elif horizon_return > 0 and long_return > 0:
                alignment = 3.0
            elif horizon_return < 0 and long_return < 0:
                alignment = 0.0
            else:
                alignment = 1.5
            trend_scores[horizon] = round(pct * 7 + alignment, 4)

        # Sector momentum
        sector_pct = sector_percentiles.get(item.sector)
        if sector_pct is None:
            sector_score = NEUTRAL
            assumptions.append(f"No sector return data for {item.sector}; sector momentum set to neutral 5.0")
        else:
            sector_score = sector_pct * 10

        # News sentiment (LLM-scored headlines)
        if item.company_sentiment is None:
            company_component = NEUTRAL
            assumptions.append("No scored company headlines; company sentiment treated as neutral")
        else:
            company_component = sentiment_to_score(item.company_sentiment)
        peers = sector_sentiments.get(item.sector)
        sector_component = sentiment_to_score(sum(peers) / len(peers)) if peers else NEUTRAL
        if not peers:
            assumptions.append("No scored headlines in this sector; sector sentiment treated as neutral")
        if macro_sentiment is None:
            macro_component = NEUTRAL
            assumptions.append("Macro (SPY) headline sentiment unavailable; treated as neutral")
        else:
            macro_component = sentiment_to_score(macro_sentiment)
        sentiment = 0.5 * company_component + 0.25 * sector_component + 0.25 * macro_component

        composites = {
            horizon: composite_score(financial, trend_scores[horizon], sector_score, sentiment)
            for horizon in HORIZON_LOOKBACK_DAYS
        }
        directions = {horizon: direction_label(value) for horizon, value in composites.items()}

        # Key reasons: the three components that moved the week composite
        # furthest from neutral, each citing the real numbers behind it.
        candidates: list[tuple[float, str]] = []
        if available:
            key, label, display, pct = max(available, key=lambda entry: abs(entry[3] - 0.5))
            value = item.fundamentals[key]
            candidates.append(
                (WEIGHTS["financial"] * (financial - NEUTRAL), f"{label} {_format_metric(value, display)} — {_standing(pct)}")
            )
        week_return = symbol_returns["week"]
        if week_return is not None:
            sector_median = sector_medians.get(item.sector)
            versus = f" vs {item.sector} median {_format_return(sector_median)}" if sector_median is not None else ""
            candidates.append(
                (WEIGHTS["trend"] * (trend_scores["week"] - NEUTRAL), f"20-day return {_format_return(week_return)}{versus}")
            )
        if item.sector in sector_medians:
            rank = sector_rank_order.index(item.sector) + 1
            candidates.append(
                (
                    WEIGHTS["sector"] * (sector_score - NEUTRAL),
                    f"{item.sector} sector 20-day median {_format_return(sector_medians[item.sector])}, "
                    f"ranked {rank} of {len(sector_rank_order)} sectors",
                )
            )
        if item.company_sentiment is not None:
            tone = "positive" if item.company_sentiment > 0.15 else "negative" if item.company_sentiment < -0.15 else "mixed"
            detail = f": {item.sentiment_rationale}" if item.sentiment_rationale else ""
            candidates.append(
                (WEIGHTS["sentiment"] * (sentiment - NEUTRAL), f"Headline sentiment (LLM-scored) {tone}{detail}")
            )
        candidates.sort(key=lambda entry: abs(entry[0]), reverse=True)
        key_reasons = [text for _weight, text in candidates[:3]]

        scores.append(
            SymbolScore(
                symbol=item.symbol,
                name=item.name,
                sector=item.sector,
                financial_score=round(financial, 4),
                trend_scores=trend_scores,
                sector_score=round(sector_score, 4),
                sentiment_score=round(sentiment, 4),
                composites=composites,
                directions=directions,
                key_reasons=key_reasons,
                assumptions=assumptions,
                inputs={
                    "returns": symbol_returns,
                    "fundamentals": {key: (item.fundamentals or {}).get(key) for key, *_ in FINANCIAL_METRICS},
                    "company_sentiment": item.company_sentiment,
                    "macro_sentiment": macro_sentiment,
                    "price_points": len(item.closes),
                },
            )
        )

    scores.sort(key=lambda score: score.composites["week"], reverse=True)
    return scores
