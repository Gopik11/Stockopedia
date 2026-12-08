"""Explainable per-holding signals, price ranges and an attention list.

Every badge is a plain computation over the holding's own stored daily prices
(app.db.models.price_history), with the thresholds below, and comes with a
one-line explanation quoting the numbers it used:

- Momentum: price vs its 20- and 50-session averages, and whether the 20-
  session rate of change is rising or falling versus 10 sessions earlier.
- Volatility band: EWMA (lambda 0.94) annualized volatility of daily returns
  (app.predictive.volatility_forecast): Calm < 15%, Moderate < 25%,
  Elevated < 40%, Turbulent otherwise.
- Trend regime: price above or below its 200-session average; market regime
  is the same test on the market's benchmark (NIFTY 50 / SPY).
- Valuation context: trailing P/E against the median P/E of the portfolio's
  own holdings (fundamentals cache; may be unavailable).
- Price range: 14-session ATR around the last close (1 and 5 sessions), and
  the 20-session low/high as recent support/resistance. Information, not a
  target.

Recommendations (Buy / Hold / Sell) are a transparent sum of those signals and
are only produced when the deployment enables them
(settings.ENABLE_RECOMMENDATIONS and the market allows research); they always carry their reasons and a
disclaimer.
"""

import logging
import math
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import date
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.models.instrument import Instrument
from app.db.models.price_history import PriceHistory
from app.markets.calendars import calendar_for
from app.markets.registry import get_market
from app.predictive.volatility_forecast import ewma_volatility

logger = logging.getLogger(__name__)

HISTORY_SESSIONS = 260  # ~1 year: enough for the 200-session average and 52-week high
VOL_BANDS = ((15.0, "Calm"), (25.0, "Moderate"), (40.0, "Elevated"))
CONCENTRATION_WARN, CONCENTRATION_HIGH = 0.25, 0.40
DRAWDOWN_WARN, DRAWDOWN_HIGH = -0.20, -0.35
VALUATION_IN_LINE = 0.10  # within +/-10% of the portfolio median P/E
VALUATION_FETCH_BUDGET_SECONDS = 8.0

POSITIVE_MOMENTUM = {"Strengthening", "Positive, slowing"}
NEGATIVE_MOMENTUM = {"Weakening", "Negative, easing"}
MOMENTUM_SCORE = {"Strengthening": 2, "Positive, slowing": 1, "Mixed": 0, "Negative, easing": -1, "Weakening": -2}

RECOMMENDATION_DISCLAIMER = (
    "Rule-based signal computed only from price trends, volatility and valuation shown here; "
    "not personalised investment advice. StockNova is not registered with SEBI as a Research Analyst "
    "or Investment Adviser. Consider your own goals and a registered adviser before acting."
)


# --- Pure computations ------------------------------------------------------------


def _sma(values: list[float], n: int) -> float | None:
    return sum(values[-n:]) / n if len(values) >= n else None


def _roc(closes: list[float], n: int, offset: int = 0) -> float | None:
    end = len(closes) - offset
    if end - n - 1 < 0:
        return None
    return closes[end - 1] / closes[end - 1 - n] - 1


def momentum(closes: list[float]) -> dict | None:
    if len(closes) < 60:
        return None
    close, sma20, sma50 = closes[-1], _sma(closes, 20), _sma(closes, 50)
    roc_now, roc_before = _roc(closes, 20), _roc(closes, 20, offset=10)
    rising = roc_now > roc_before
    if close > sma20 > sma50:
        state = "Strengthening" if rising else "Positive, slowing"
    elif close < sma20 < sma50:
        state = "Weakening" if not rising else "Negative, easing"
    else:
        state = "Mixed"
    detail = (
        f"Price {close:,.2f} vs 20-day avg {sma20:,.2f} and 50-day avg {sma50:,.2f}; "
        f"20-day change {roc_now * 100:+.1f}% (was {roc_before * 100:+.1f}% ten sessions ago)"
    )
    return {"state": state, "detail": detail}


def volatility(closes: list[float]) -> dict | None:
    if len(closes) < 30:
        return None
    returns = [math.log(b / a) for a, b in zip(closes[-121:-1], closes[-120:]) if a > 0 and b > 0]
    series = ewma_volatility(returns)
    if not series:
        return None
    annual = series[-1] * 100
    band = next((label for limit, label in VOL_BANDS if annual < limit), "Turbulent")
    return {"band": band, "annualized_pct": round(annual, 1), "detail": f"Annualized volatility {annual:.1f}% (EWMA of daily returns)"}


def trend(closes: list[float]) -> dict | None:
    sma200 = _sma(closes, 200)
    if sma200 is None:
        return None
    above = closes[-1] > sma200
    return {
        "state": "Above 200-day average" if above else "Below 200-day average",
        "above": above,
        "detail": f"Price {closes[-1]:,.2f} vs 200-day average {sma200:,.2f} ({(closes[-1] / sma200 - 1) * 100:+.1f}%)",
    }


def price_range(rows: list[PriceHistory]) -> dict | None:
    if len(rows) < 15:
        return None
    true_ranges, estimated = [], False
    for prev, row in zip(rows[:-1], rows[1:]):
        if row.high_price is not None and row.low_price is not None:
            true_ranges.append(max(row.high_price - row.low_price, abs(row.high_price - prev.close_price), abs(row.low_price - prev.close_price)))
        else:
            true_ranges.append(abs(row.close_price - prev.close_price))
            estimated = True
    atr = sum(true_ranges[-14:]) / 14
    close = rows[-1].close_price
    window = rows[-20:]
    lows = [r.low_price if r.low_price is not None else r.close_price for r in window]
    highs = [r.high_price if r.high_price is not None else r.close_price for r in window]
    return {
        "atr": round(atr, 2),
        "atr_pct": round(atr / close * 100, 2) if close else None,
        "low_1d": round(close - atr, 2),
        "high_1d": round(close + atr, 2),
        "low_5d": round(close - atr * math.sqrt(5), 2),
        "high_5d": round(close + atr * math.sqrt(5), 2),
        "support_20d": round(min(lows), 2),
        "resistance_20d": round(max(highs), 2),
        "estimated": estimated,
        "detail": (
            f"Typical daily move (14-day ATR) {atr:,.2f}{' — estimated from closes' if estimated else ''}; "
            f"20-day range {min(lows):,.2f}–{max(highs):,.2f}. Information, not a target."
        ),
    }


def drawdown(closes: list[float]) -> float | None:
    if not closes:
        return None
    peak = max(closes[-252:])
    return closes[-1] / peak - 1 if peak else None


def valuation(pe: float | None, portfolio_median: float | None) -> dict | None:
    if pe is None:
        return None
    if pe <= 0:
        return {"state": "No meaningful P/E", "pe": round(pe, 2), "detail": "Trailing earnings are negative or zero"}
    if portfolio_median is None:
        return {"state": "P/E only", "pe": round(pe, 2), "detail": f"Trailing P/E {pe:.1f}"}
    diff = pe / portfolio_median - 1
    state = "In line" if abs(diff) <= VALUATION_IN_LINE else ("Above portfolio median" if diff > 0 else "Below portfolio median")
    return {
        "state": state,
        "pe": round(pe, 2),
        "relative_pct": round(diff * 100, 1),
        "detail": f"Trailing P/E {pe:.1f} vs portfolio median {portfolio_median:.1f} ({diff * 100:+.0f}%)",
    }


def recommendation(signals: dict, market_regime: dict | None) -> dict:
    """A transparent score: each signal's contribution is listed."""
    score, reasons, confidence = 0.0, [], "normal"
    mom = signals.get("momentum")
    if mom:
        points = MOMENTUM_SCORE[mom["state"]]
        score += points
        reasons.append(f"Momentum {mom['state'].lower()} ({points:+d})")
    tr = signals.get("trend")
    if tr:
        score += 1 if tr["above"] else -1
        reasons.append(f"{tr['state']} ({'+1' if tr['above'] else '-1'})")
    if market_regime:
        score += 0.5 if market_regime["risk_on"] else -0.5
        reasons.append(f"Market {market_regime['state'].lower()} ({'+0.5' if market_regime['risk_on'] else '-0.5'})")
    val = signals.get("valuation")
    if val and val.get("relative_pct") is not None and abs(val["relative_pct"]) > 30:
        adj = -0.5 if val["relative_pct"] > 0 else 0.5
        score += adj
        reasons.append(f"Valuation {val['relative_pct']:+.0f}% vs portfolio median ({adj:+.1f})")
    vol = signals.get("volatility")
    if vol and vol["band"] == "Turbulent":
        confidence = "low"
        reasons.append("Turbulent volatility lowers confidence")
    if not mom and not tr:
        return {"label": "Insufficient data", "score": None, "confidence": "none", "reasons": ["Not enough price history yet"], "disclaimer": RECOMMENDATION_DISCLAIMER}
    label = "Buy" if score >= 2 else "Sell" if score <= -2 else "Hold"
    return {"label": label, "score": round(score, 1), "confidence": confidence, "reasons": reasons, "disclaimer": RECOMMENDATION_DISCLAIMER}


# --- Data access ------------------------------------------------------------------


def _rows(db: Session, symbol: str) -> list[PriceHistory]:
    rows = list(
        db.scalars(
            select(PriceHistory)
            .join(Instrument, PriceHistory.instrument_id == Instrument.id)
            .where(Instrument.symbol == symbol)
            .order_by(PriceHistory.price_date.desc())
            .limit(HISTORY_SESSIONS)
        )
    )
    rows.reverse()
    return rows


def _fundamentals_symbol(symbol: str) -> str:
    if get_market().code == "IN":
        from app.markets.data.yahoo_india import to_yahoo_symbol

        return to_yahoo_symbol(symbol)
    return symbol


def fetch_trailing_pe(symbol: str) -> float | None:
    """Trailing P/E from the fundamentals service (cached 6h). Network on a
    cache miss; any failure means 'unavailable', never an error."""
    from app.live_data.fetch_fundamentals import get_fundamentals

    pe = get_fundamentals(_fundamentals_symbol(symbol)).get("trailing_pe")
    try:
        return float(pe) if pe is not None and math.isfinite(float(pe)) else None
    except (TypeError, ValueError):
        return None


def _pe_lookup(symbols: list[str]) -> dict[str, float | None]:
    """P/E for each symbol, fetched in parallel within a time budget; anything
    slower is reported unavailable this time (and is cached for next time)."""
    results: dict[str, float | None] = {symbol: None for symbol in symbols}
    if not symbols:
        return results
    pool = ThreadPoolExecutor(max_workers=min(8, len(symbols)))
    futures = {pool.submit(fetch_trailing_pe, symbol): symbol for symbol in symbols}
    done, _pending = wait(futures, timeout=VALUATION_FETCH_BUDGET_SECONDS)
    for future in done:
        try:
            results[futures[future]] = future.result()
        except Exception as exc:  # noqa: BLE001 - valuation is optional context
            logger.info("No fundamentals for %s: %s", futures[future], exc)
    pool.shutdown(wait=False, cancel_futures=True)
    return results


def market_regime(db: Session) -> dict | None:
    benchmark = get_market().benchmark
    closes = [row.close_price for row in _rows(db, benchmark.symbol)]
    tr = trend(closes)
    if tr is None:
        return None
    return {
        "benchmark": benchmark.label,
        "state": "Risk-on" if tr["above"] else "Risk-off",
        "risk_on": tr["above"],
        "detail": f"{benchmark.label}: {tr['detail']}",
    }


# --- Portfolio view -----------------------------------------------------------------


def portfolio_signals(db: Session, summary, today: date | None = None) -> dict:
    """Signals for each position in a PortfolioMarketSummary, plus the
    attention list. `summary.positions` carry weights via current_value."""
    today = today or date.today()
    # Market research flag is the hard SEBI/compliance gate; env alone is not enough.
    enable_recs = bool(settings.ENABLE_RECOMMENDATIONS) and bool(get_market().features.get("research", False))
    regime = market_regime(db)
    positions = summary.positions
    total_value = sum(p.current_value for p in positions) or 0.0

    pe_by_symbol = _pe_lookup([p.symbol for p in positions if p.has_price_data])
    positive_pes = [pe for pe in pe_by_symbol.values() if pe is not None and pe > 0]
    pe_median = median(positive_pes) if len(positive_pes) >= 2 else None

    calendar = calendar_for()
    stale_before = calendar.previous_session(calendar.last_complete_session())

    out, attention = [], []
    for p in positions:
        rows = _rows(db, p.symbol)
        closes = [row.close_price for row in rows]
        signals = {
            "momentum": momentum(closes),
            "volatility": volatility(closes),
            "trend": trend(closes),
            "range": price_range(rows),
            "valuation": valuation(pe_by_symbol.get(p.symbol), pe_median),
        }
        dd = drawdown(closes)
        weight = p.current_value / total_value if total_value else 0.0
        entry = {
            "symbol": p.symbol,
            "name": p.name,
            "weight_pct": round(weight * 100, 1),
            "drawdown_pct": round(dd * 100, 1) if dd is not None else None,
            "sessions": len(closes),
            **signals,
        }
        if enable_recs:
            entry["recommendation"] = recommendation(signals, regime)
        out.append(entry)

        # Attention items, each with its reason in numbers.
        if not rows:
            attention.append(_item("high", p.symbol, "No price data", "Fetch prices on Holdings to include this position in risk and signals"))
            continue
        if rows[-1].price_date < stale_before:
            attention.append(_item("warn", p.symbol, "Stale prices", f"Latest close is {rows[-1].price_date}; fetch prices to refresh"))
        if weight >= CONCENTRATION_WARN:
            attention.append(_item("high" if weight >= CONCENTRATION_HIGH else "warn", p.symbol, "High concentration", f"{weight * 100:.0f}% of portfolio value in one position"))
        if dd is not None and dd <= DRAWDOWN_WARN:
            attention.append(_item("high" if dd <= DRAWDOWN_HIGH else "warn", p.symbol, "Large drawdown", f"{dd * 100:.0f}% below its 52-week high"))
        if p.unrealized_pnl_pct is not None and p.unrealized_pnl_pct <= -0.20:
            attention.append(_item("warn", p.symbol, "Deep unrealized loss", f"{p.unrealized_pnl_pct * 100:.0f}% below average cost"))
        earlier = momentum(closes[:-10]) if len(closes) >= 70 else None
        now = signals["momentum"]
        if now and earlier and _side(now["state"]) != _side(earlier["state"]) and _side(now["state"]) != "neutral":
            attention.append(_item("info", p.symbol, "Momentum shift", f"Momentum moved from {earlier['state'].lower()} to {now['state'].lower()} over the last 10 sessions"))
        if signals["volatility"] and signals["volatility"]["band"] == "Turbulent":
            attention.append(_item("warn", p.symbol, "Volatility spike", signals["volatility"]["detail"]))

    order = {"high": 0, "warn": 1, "info": 2}
    attention.sort(key=lambda item: (order[item["severity"]], item["symbol"]))
    return {
        "as_of": today,
        "market_regime": regime,
        "recommendations_enabled": enable_recs,
        "disclaimer": RECOMMENDATION_DISCLAIMER if enable_recs else "Signals describe recent price behaviour; they are information, not investment advice.",
        "positions": out,
        "attention": attention,
    }


def _side(state: str) -> str:
    return "positive" if state in POSITIVE_MOMENTUM else "negative" if state in NEGATIVE_MOMENTUM else "neutral"


def _item(severity: str, symbol: str, title: str, detail: str) -> dict:
    return {"severity": severity, "symbol": symbol, "title": title, "detail": detail}
