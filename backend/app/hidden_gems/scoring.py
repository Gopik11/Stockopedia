"""Pure Hidden Gem scoring — no DB, network, or clock access.

Eight 0-10 sub-scores, each cross-sectional (relative to the rest of the scan,
or to the stock's own sector for valuation), fused with the requested weights
into a 0-100 Hidden Gem Score. A missing input is never invented: it scores a
neutral 5.0 and the fallback is written into that stock's `assumptions`.
`key_drivers` and `risk_notes` are templated from the actual numbers (or an
LLM headline flag, labeled as such) — nothing else is asserted.
"""

import math
from dataclasses import dataclass, field, replace
from statistics import median

from app.hidden_gems.flags import POSITIVE_FLAGS, RISK_FLAGS
from app.stock_signals.scoring import percentile_ranks, sentiment_to_score

ENGINE_VERSION = "hidden-gems-v1"
NEUTRAL = 5.0

WEIGHTS = {"F": 0.20, "G": 0.20, "V": 0.15, "M": 0.15, "S": 0.10, "N": 0.10, "I": 0.05, "R": 0.05}
COMPONENT_NAMES = {
    "F": "Fundamental strength",
    "G": "Growth potential",
    "V": "Valuation",
    "M": "Early momentum",
    "S": "Sector tailwind",
    "N": "Sentiment & news",
    "I": "Institutional positioning",
    "R": "Risk profile",
}

STRONG = "Strong hidden gem candidate"
MODERATE = "Moderate hidden gem candidate"
WATCHLIST = "Watchlist / emerging"
NOT_A_GEM = "Not a hidden gem"

SMALL_CAP_MAX = 2_000_000_000
MID_CAP_MAX = 10_000_000_000

# (key, display name, higher_is_better, display format). "pct" is a fraction
# shown as a percent; "de" is Yahoo's percentage-style debt/equity (150 = 1.5x).
FUNDAMENTAL_METRICS = [
    ("revenue_growth", "Revenue growth (YoY)", True, "pct"),
    ("earnings_growth", "EPS growth (YoY)", True, "pct"),
    ("roe", "ROE", True, "pct"),
    ("roce", "ROCE", True, "pct"),
    ("profit_margin", "Profit margin", True, "pct"),
    ("operating_margin", "Operating margin", True, "pct"),
    ("debt_to_equity", "Debt/Equity", False, "de"),
]
# All lower-is-better, ranked within the stock's sector.
VALUATION_METRICS = [
    ("peg_ratio", "PEG"),
    ("trailing_pe", "P/E"),
    ("price_to_sales", "P/S"),
    ("ev_to_ebitda", "EV/EBITDA"),
]
# Zero/negative means losses or shrinking earnings — worse than any positive
# multiple, so ranked last rather than first.
NON_POSITIVE_IS_WORST = {"peg_ratio", "trailing_pe", "ev_to_ebitda"}

MIN_FUNDAMENTAL_METRICS = 3
MIN_VALUATION_METRICS = 2
MOMENTUM_RAW_MAX = 8.5  # 3 x 1.5 (above MAs) + 1 (golden cross) + 2 (3M percentile) + 1 (volume)
PARABOLIC_ABOVE_MA200 = 1.4
PARABOLIC_ONE_MONTH = 0.30
PARABOLIC_PENALTY = 3.0
VOLUME_SURGE_RATIO = 1.2
HIGH_BETA = 1.5
HIGH_DEBT_TO_EQUITY = 200.0  # Yahoo percentage-style: 2.0x
CROWDED_INSTITUTIONAL = 0.80


@dataclass
class GemInputs:
    symbol: str
    name: str
    exchange: str
    sector: str
    industry: str
    market_cap: float | None
    price: float | None
    ma50: float | None = None
    ma200: float | None = None
    info: dict | None = None
    prices: dict | None = None
    statements: dict | None = None
    insider: dict | None = None
    company_sentiment: float | None = None
    sentiment_rationale: str | None = None
    headline_flags: list[str] = field(default_factory=list)
    is_finalist: bool = False
    assumptions: list[str] = field(default_factory=list)


@dataclass
class GemScore:
    symbol: str
    name: str
    exchange: str
    sector: str
    industry: str
    market_cap: float | None
    market_cap_category: str
    scores: dict[str, float]
    hidden_gem_score: float
    label: str
    company_sentiment: float | None
    key_drivers: list[str]
    risk_notes: list[str]
    assumptions: list[str]
    inputs: dict
    is_finalist: bool


TEXT_FIELDS = {"sector", "industry"}


def _finite(value):
    """A finite int/float, else None — bools, strings, NaN and infinities
    are treated as missing rather than compared or formatted as numbers."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
        return None
    return value


def _sanitized(item: GemInputs) -> GemInputs:
    """A copy of `item` whose numeric inputs are all finite numbers or None.
    One malformed upstream value must never abort a multi-hour scan."""

    def clean(values: dict | None) -> dict | None:
        if not values:
            return values
        return {key: (value if key in TEXT_FIELDS else _finite(value)) for key, value in values.items()}

    return replace(
        item,
        info=clean(item.info),
        statements=clean(item.statements),
        prices=clean(item.prices),
        insider=clean(item.insider),
        market_cap=_finite(item.market_cap),
        price=_finite(item.price),
        ma50=_finite(item.ma50),
        ma200=_finite(item.ma200),
        company_sentiment=_finite(item.company_sentiment),
    )


def hidden_gem_score(scores: dict[str, float]) -> float:
    return round(10 * sum(WEIGHTS[key] * scores[key] for key in WEIGHTS), 2)


def label_for(score: float) -> str:
    if score >= 80:
        return STRONG
    if score >= 60:
        return MODERATE
    if score >= 40:
        return WATCHLIST
    return NOT_A_GEM


def market_cap_category(market_cap: float | None) -> str:
    if market_cap is None:
        return "small"
    if market_cap < SMALL_CAP_MAX:
        return "small"
    if market_cap < MID_CAP_MAX:
        return "mid"
    return "large"


def institutional_score(held_pct: float | None) -> float | None:
    """Less crowded scores higher: the "not yet heavily owned" criterion."""
    if held_pct is None:
        return None
    if held_pct < 0.30:
        return 10.0
    if held_pct < 0.60:
        return 7.0
    if held_pct < CROWDED_INSTITUTIONAL:
        return 4.0
    return 1.0


def _pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def _signed_pct(value: float) -> str:
    return f"{value * 100:+.1f}%"


def _format(value: float, display: str) -> str:
    if display == "pct":
        return _pct(value)
    if display == "de":
        return f"{value / 100:.2f}x"
    return f"{value:.2f}"


def _standing(pct: float) -> str:
    """pct is the 0-1 position among scanned stocks (1 = best)."""
    if pct >= 0.5:
        return f"top {max(1, round((1 - pct) * 100))}% of scanned stocks"
    return f"bottom {max(1, round(pct * 100))}% of scanned stocks"


def _metric(item: GemInputs, key: str) -> float | None:
    for source in (item.statements, item.info):
        if source and source.get(key) is not None:
            return source[key]
    return None


def _clamp(value: float, low: float = 0.0, high: float = 10.0) -> float:
    return max(low, min(high, value))


def score_universe(inputs: list[GemInputs], macro_sentiment: float | None) -> list[GemScore]:
    """Scores every symbol relative to the rest of `inputs`. Returns scores
    sorted by Hidden Gem Score, highest first."""
    inputs = [_sanitized(item) for item in inputs]
    symbols = [item.symbol for item in inputs]
    by_symbol = {item.symbol: item for item in inputs}

    # --- Cross-sectional percentiles -------------------------------------
    fundamental_pct = {
        key: percentile_ranks({item.symbol: _metric(item, key) for item in inputs}, higher_is_better=hib)
        for key, _label, hib, _display in FUNDAMENTAL_METRICS
    }

    valuation_pct: dict[str, dict[str, float | None]] = {key: {} for key, _ in VALUATION_METRICS}
    sectors: dict[str, list[str]] = {}
    for item in inputs:
        sectors.setdefault(item.sector, []).append(item.symbol)
    sector_medians_valuation: dict[str, dict[str, float]] = {key: {} for key, _ in VALUATION_METRICS}
    for key, _label in VALUATION_METRICS:
        for sector, members in sectors.items():
            raw: dict[str, float | None] = {}
            positives: list[float] = []
            for symbol in members:
                value = _metric(by_symbol[symbol], key)
                if value is not None and key in NON_POSITIVE_IS_WORST and value <= 0:
                    value = float("inf")
                elif value is not None:
                    positives.append(value)
                raw[symbol] = value
            valuation_pct[key].update(percentile_ranks(raw, higher_is_better=False))
            if positives:
                sector_medians_valuation[key][sector] = median(positives)

    return_3m_pct = percentile_ranks({item.symbol: (item.prices or {}).get("return_3m") for item in inputs})
    cagr_pct = percentile_ranks({item.symbol: (item.statements or {}).get("revenue_cagr_3y") for item in inputs})
    yoy_growth_pct = fundamental_pct["revenue_growth"]
    fcf_growth_pct = percentile_ranks({item.symbol: (item.statements or {}).get("fcf_growth") for item in inputs})

    sector_returns: dict[str, list[float]] = {}
    for item in inputs:
        value = (item.prices or {}).get("return_3m")
        if value is not None:
            sector_returns.setdefault(item.sector, []).append(value)
    sector_median_return = {sector: median(values) for sector, values in sector_returns.items()}
    sector_return_pct = percentile_ranks(dict(sector_median_return))
    sector_rank_order = sorted(sector_median_return, key=lambda s: sector_median_return[s], reverse=True)

    sector_sentiments: dict[str, list[float]] = {}
    for item in inputs:
        if item.company_sentiment is not None:
            sector_sentiments.setdefault(item.sector, []).append(item.company_sentiment)
    sector_sentiment = {sector: sum(values) / len(values) for sector, values in sector_sentiments.items()}

    atr_values = sorted(v for v in ((item.prices or {}).get("atr_pct") for item in inputs) if v is not None)
    atr_top_decile = atr_values[int(len(atr_values) * 0.9)] if len(atr_values) >= 10 else None

    results: list[GemScore] = []
    for symbol in symbols:
        item = by_symbol[symbol]
        assumptions = list(item.assumptions)
        info = item.info or {}
        prices = item.prices or {}
        statements = item.statements or {}
        drivers: list[tuple[float, str]] = []
        risk_notes: list[str] = []

        # F — fundamental strength
        available = [
            (key, label, display, fundamental_pct[key][symbol])
            for key, label, _hib, display in FUNDAMENTAL_METRICS
            if fundamental_pct[key][symbol] is not None
        ]
        if len(available) >= MIN_FUNDAMENTAL_METRICS:
            f_score = sum(entry[3] for entry in available) / len(available) * 10
            key, label, display, pct = max(available, key=lambda entry: entry[3])
            drivers.append(
                (WEIGHTS["F"] * (f_score - NEUTRAL), f"{label} {_format(_metric(item, key), display)} — {_standing(pct)}")
            )
        else:
            f_score = NEUTRAL
            assumptions.append(
                f"Fewer than {MIN_FUNDAMENTAL_METRICS} fundamental metrics available; fundamental strength set to neutral 5.0"
            )

        # G — growth potential (reported growth + LLM headline flags; no TAM data)
        cagr = statements.get("revenue_cagr_3y")
        if cagr is not None:
            growth_pct = cagr_pct[symbol]
            growth_text = f"Revenue 3Y CAGR {_pct(cagr)}"
        elif yoy_growth_pct[symbol] is not None:
            growth_pct = yoy_growth_pct[symbol]
            growth_text = f"Revenue growth (YoY) {_pct(info['revenue_growth'])}"
            if item.is_finalist:
                assumptions.append("3-year revenue CAGR unavailable; growth potential uses YoY revenue growth")
        else:
            growth_pct = None
            growth_text = None
        fcf_pct = fcf_growth_pct[symbol]
        positive_flags = [flag for flag in item.headline_flags if flag in POSITIVE_FLAGS]
        flag_component = min(1.0, 0.5 + 0.25 * len(positive_flags))
        if growth_pct is None:
            g_score = NEUTRAL
            assumptions.append("No revenue growth data; growth potential set to neutral 5.0")
        else:
            g_score = 10 * (0.6 * growth_pct + 0.2 * (fcf_pct if fcf_pct is not None else 0.5) + 0.2 * flag_component)
            detail = f" — {_standing(growth_pct)}"
            if positive_flags:
                detail += f"; headline flags (LLM-scored): {', '.join(f.replace('_', ' ') for f in positive_flags)}"
            drivers.append((WEIGHTS["G"] * (g_score - NEUTRAL), f"{growth_text}{detail}"))

        # V — valuation vs the stock's own sector
        valuation = [
            (key, label, valuation_pct[key].get(symbol))
            for key, label in VALUATION_METRICS
            if valuation_pct[key].get(symbol) is not None
        ]
        if len(valuation) >= MIN_VALUATION_METRICS:
            v_score = sum(entry[2] for entry in valuation) / len(valuation) * 10
            key, label, _pct_value = max(valuation, key=lambda entry: entry[2])
            value = _metric(item, key)
            sector_median = sector_medians_valuation[key].get(item.sector)
            if value is not None and value > 0 and sector_median is not None:
                drivers.append(
                    (WEIGHTS["V"] * (v_score - NEUTRAL), f"{label} {value:.2f} vs {item.sector} median {sector_median:.2f}")
                )
        else:
            v_score = NEUTRAL
            assumptions.append(
                f"Fewer than {MIN_VALUATION_METRICS} valuation multiples available; valuation set to neutral 5.0"
            )

        # M — early momentum, penalized when already parabolic
        price = item.price if item.price is not None else prices.get("last_close")
        averages = {"20-day": prices.get("ma20"), "50-day": item.ma50, "200-day": item.ma200}
        present = {name: value for name, value in averages.items() if value}
        parabolic = False
        if price is None or not present:
            m_score = NEUTRAL
            assumptions.append("No price or moving-average data; early momentum set to neutral 5.0")
        else:
            above = [name for name, value in present.items() if price > value]
            raw = 1.5 * len(above)
            if item.ma50 and item.ma200 and item.ma50 > item.ma200:
                raw += 1.0
            if return_3m_pct[symbol] is not None:
                raw += 2.0 * return_3m_pct[symbol]
            else:
                raw += 1.0
                assumptions.append("Under 3 months of price history; 3-month momentum treated as neutral")
            volume_ratio = prices.get("volume_ratio")
            if volume_ratio is not None and volume_ratio > VOLUME_SURGE_RATIO:
                raw += 1.0
            m_score = raw / MOMENTUM_RAW_MAX * 10
            one_month = prices.get("return_1m")
            extended_ma = bool(item.ma200) and price > PARABOLIC_ABOVE_MA200 * item.ma200
            extended_month = one_month is not None and one_month > PARABOLIC_ONE_MONTH
            if extended_ma or extended_month:
                parabolic = True
                m_score -= PARABOLIC_PENALTY
                if extended_ma:
                    risk_notes.append(f"Extended move: price {_pct(price / item.ma200 - 1)} above its 200-day average")
                else:
                    risk_notes.append(f"Extended move: 1-month return {_signed_pct(one_month)}")
            m_score = _clamp(m_score)
            if above and not parabolic:
                text = f"Price above its {', '.join(above)} average{'s' if len(above) > 1 else ''}"
                if prices.get("return_3m") is not None:
                    text += f"; 3-month return {_signed_pct(prices['return_3m'])}"
                if volume_ratio is not None and volume_ratio > VOLUME_SURGE_RATIO:
                    text += f"; volume {volume_ratio:.1f}x its 3-month average"
                drivers.append((WEIGHTS["M"] * (m_score - NEUTRAL), text))

        # S — sector tailwind: sector's median 3M return vs other sectors, plus sector headline tone
        sector_pct = sector_return_pct.get(item.sector)
        sector_tone = sector_sentiment.get(item.sector)
        tone_score = sentiment_to_score(sector_tone) if sector_tone is not None else NEUTRAL
        if sector_pct is None:
            s_score = NEUTRAL
            assumptions.append(f"No sector return data for {item.sector}; sector tailwind set to neutral 5.0")
        else:
            s_score = 0.7 * sector_pct * 10 + 0.3 * tone_score
            rank = sector_rank_order.index(item.sector) + 1
            drivers.append(
                (
                    WEIGHTS["S"] * (s_score - NEUTRAL),
                    f"{item.sector} sector 3-month median return {_signed_pct(sector_median_return[item.sector])}, "
                    f"ranked {rank} of {len(sector_rank_order)} sectors",
                )
            )

        # N — sentiment & news (LLM-scored headlines)
        if item.company_sentiment is None:
            company_component = NEUTRAL
            if item.is_finalist:
                assumptions.append("No scored company headlines; company sentiment treated as neutral")
            else:
                assumptions.append("Not a finalist this scan; company headlines not scored (neutral)")
        else:
            company_component = sentiment_to_score(item.company_sentiment)
        if macro_sentiment is None:
            macro_component = NEUTRAL
            assumptions.append("Macro (SPY) headline sentiment unavailable; treated as neutral")
        else:
            macro_component = sentiment_to_score(macro_sentiment)
        n_score = 0.5 * company_component + 0.25 * tone_score + 0.25 * macro_component
        if item.company_sentiment is not None:
            tone = (
                "positive"
                if item.company_sentiment > 0.15
                else "negative" if item.company_sentiment < -0.15 else "mixed"
            )
            detail = f": {item.sentiment_rationale}" if item.sentiment_rationale else ""
            drivers.append((WEIGHTS["N"] * (n_score - NEUTRAL), f"Headline sentiment (LLM-scored) {tone}{detail}"))

        # I — institutional positioning (less crowded is better) + insider buying
        held = info.get("institutional_pct")
        base = institutional_score(held)
        insider = item.insider or {}
        net_buying = insider.get("insider_buys_6m", 0) > insider.get("insider_sells_6m", 0)
        if base is None:
            i_score = NEUTRAL
            assumptions.append("Institutional ownership unavailable; institutional positioning set to neutral 5.0")
        else:
            i_score = _clamp(base + (1.0 if net_buying else 0.0))
            # Yahoo's figure can exceed 100% (share lending / double counting).
            held_text = "over 100% (as reported)" if held > 1 else _pct(held)
            text = f"Institutional ownership {held_text}"
            if net_buying:
                text += (
                    f"; insiders bought {insider['insider_buys_6m']}x vs sold "
                    f"{insider.get('insider_sells_6m', 0)}x in 6 months"
                )
            drivers.append((WEIGHTS["I"] * (i_score - NEUTRAL), text))
            if held >= CROWDED_INSTITUTIONAL:
                risk_notes.append(f"Institutional ownership {held_text} (already crowded)")

        # R — risk profile (higher = safer)
        beta = info.get("beta")
        atr = prices.get("atr_pct")
        debt = info.get("debt_to_equity")
        fcf = info.get("free_cash_flow")
        risk_flags = [flag for flag in item.headline_flags if flag in RISK_FLAGS]
        if all(value is None for value in (beta, atr, debt, fcf)) and not risk_flags:
            r_score = NEUTRAL
            assumptions.append("No volatility, leverage or cash-flow data; risk profile set to neutral 5.0")
        else:
            r_score = 10.0
            if beta is not None and beta > HIGH_BETA:
                r_score -= 2
                risk_notes.append(f"Beta {beta:.2f} (high volatility)")
            if atr is not None and atr_top_decile is not None and atr >= atr_top_decile:
                r_score -= 2
                risk_notes.append(f"Average true range {_pct(atr)} of price (top 10% volatility)")
            if debt is not None and debt > HIGH_DEBT_TO_EQUITY:
                r_score -= 2
                risk_notes.append(f"Debt/Equity {debt / 100:.2f}x")
            if fcf is not None and fcf < 0:
                r_score -= 2
                risk_notes.append("Negative free cash flow (trailing twelve months)")
            for flag in risk_flags:
                r_score -= 1
                risk_notes.append(f"Headline flag (LLM-scored): {flag.replace('_', ' ')}")
            r_score = _clamp(r_score)

        scores = {
            "F": round(f_score, 2),
            "G": round(g_score, 2),
            "V": round(v_score, 2),
            "M": round(m_score, 2),
            "S": round(s_score, 2),
            "N": round(n_score, 2),
            "I": round(i_score, 2),
            "R": round(r_score, 2),
        }
        total = hidden_gem_score(scores)
        positive = sorted((entry for entry in drivers if entry[0] > 0), key=lambda entry: entry[0], reverse=True)

        results.append(
            GemScore(
                symbol=symbol,
                name=item.name,
                exchange=item.exchange,
                sector=item.sector,
                industry=item.industry,
                market_cap=item.market_cap,
                market_cap_category=market_cap_category(item.market_cap),
                scores=scores,
                hidden_gem_score=total,
                label=label_for(total),
                company_sentiment=item.company_sentiment,
                key_drivers=[text for _weight, text in positive[:3]],
                risk_notes=risk_notes,
                assumptions=assumptions,
                inputs={
                    "price": price,
                    "ma50": item.ma50,
                    "ma200": item.ma200,
                    "info": {key: value for key, value in info.items() if key not in ("sector", "industry")},
                    "prices": prices,
                    "statements": statements,
                    "insider": insider,
                    "headline_flags": item.headline_flags,
                    "company_sentiment": item.company_sentiment,
                    "macro_sentiment": macro_sentiment,
                    "parabolic": parabolic,
                },
                is_finalist=item.is_finalist,
            )
        )

    results.sort(key=lambda score: score.hidden_gem_score, reverse=True)
    return results

