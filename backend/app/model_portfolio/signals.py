"""Real, computed-on-demand trend/volatility/regime signals for one candidate
holding — the same regime classifier, ML direction model, and EWMA volatility
already used elsewhere in this app (Stock Detail's "Run Full Analysis", Regime
Detection, Volatility Forecast pages), run fresh here since a model-portfolio
candidate isn't necessarily anyone's held position and so has no persisted
`Signal` row to read. Deliberately does not attempt valuation or sentiment
signals — this app has no fundamentals or news/sentiment data source, and
inventing either would violate this codebase's "never fabricate data" rule.
Any signal that can't be computed (not enough history, degenerate direction
labels) is reported as unavailable rather than guessed at.
"""

from sqlalchemy.orm import Session

from app.core.exceptions import ExternalServiceError, ValidationAppError
from app.live_data.fetch_fundamentals import get_fundamentals
from app.market_data import price_history_service
from app.model_portfolio.fundamentals_classification import classify_cap_bucket, classify_dividend_growth
from app.predictive.ml_signals import train_and_predict_direction
from app.predictive.regime_detection import classify_regime
from app.predictive.utils import returns_from_prices
from app.predictive.volatility_forecast import ewma_volatility


def _momentum_label(probability_up: float) -> str:
    if probability_up >= 0.58:
        return "Momentum strengthening"
    if probability_up <= 0.42:
        return "Momentum weakening"
    return "Momentum neutral"


def _volatility_label(annualized_volatility: float) -> str:
    if annualized_volatility < 0.15:
        return "Volatility calm"
    if annualized_volatility < 0.30:
        return "Volatility moderate"
    if annualized_volatility < 0.50:
        return "Volatility elevated"
    return "Downside volatility elevated"


def compute_holding_signals(db: Session, symbol: str) -> dict:
    series = price_history_service.get_price_series(db, symbol)
    prices = [point.close_price for point in series.points]

    momentum_label = "Momentum unavailable"
    probability_up: float | None = None
    try:
        ml_result = train_and_predict_direction(prices)
        probability_up = ml_result["probability_up"]
        momentum_label = _momentum_label(probability_up)
    except ValidationAppError:
        pass

    regime_label: str | None = None
    try:
        regime_label = classify_regime(prices)["label"]
    except ValidationAppError:
        pass

    volatility_annualized: float | None = None
    volatility_label = "Volatility unavailable"
    if len(prices) >= 2:
        returns = returns_from_prices(prices).tolist()
        volatility_annualized = ewma_volatility(returns)[-1]
        volatility_label = _volatility_label(volatility_annualized)

    return {
        "momentum_label": momentum_label,
        "momentum_probability_up": probability_up,
        "volatility_label": volatility_label,
        "volatility_annualized": volatility_annualized,
        "regime_label": regime_label,
    }


def compute_holding_fundamentals(symbol: str) -> dict:
    """Real market-cap/dividend facts for one holding. Valuation is deliberately
    not computed here — it's judged relative to the *final portfolio's own*
    median P/E (see `fundamentals_classification.classify_valuation`), which
    only exists once every holding is known, so that step lives in
    `service.py` after all holdings are gathered."""
    try:
        fundamentals = get_fundamentals(symbol)
    except ExternalServiceError:
        return {
            "market_cap": None,
            "trailing_pe": None,
            "dividend_yield_pct": None,
            "cap_bucket": None,
            "dividend_label": None,
        }

    return {
        "market_cap": fundamentals["market_cap"],
        "trailing_pe": fundamentals["trailing_pe"],
        "dividend_yield_pct": fundamentals["dividend_yield_pct"],
        "cap_bucket": classify_cap_bucket(fundamentals["market_cap"]),
        "dividend_label": classify_dividend_growth(fundamentals["dividend_yield_pct"]),
    }
