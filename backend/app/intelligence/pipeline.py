import logging
import uuid
from datetime import date as date_type
from datetime import datetime, timezone

import numpy as np
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.db.models.account import Account
from app.db.models.signal import Signal
from app.intelligence.repository import SignalRepository
from app.market_data.portfolio_series import MIN_HISTORY_LENGTH, build_portfolio_return_series
from app.portfolio import crud
from app.predictive import factor_forecast, ml_signals, portfolio_risk_forecast, regime_detection, volatility_forecast
from app.predictive import stress_propagation as stress_propagation_module
from app.predictive.insights import generate_predictive_insights
from app.predictive.schemas import BetaDriftWarningInput, PredictiveInsightsRequest
from app.predictive.utils import returns_from_prices

logger = logging.getLogger(__name__)

ROLLING_WINDOW = 20
STRESS_SHOCK_PCT = -0.10


class DailyIntelligencePipeline:
    """Runs the full predictive stack (volatility, regime, factor drift, ML
    signals, stress, forward risk, insights) once per held asset per account,
    and persists the results via `SignalRepository`.

    Price history comes from `PriceHistory` — real, calendar-dated closing
    prices ingested via `app/live_data` (or a manual CSV upload) — not the
    Phase 3 mock market tick stream this pipeline originally read from. That
    mock stream still exists and still drives the live-ticker demo pages
    (`/live-market`, the `/ws/market`/`/ws/alerts` channels), which are a
    genuinely different feature (a real-time UI demo) — but generating
    predictive *signals* from a synthetic random walk was never something a
    real user could trust, so this pipeline no longer does it.

    A consequence of switching to real data: signals are now scoped to each
    account's own currently-held assets (with enough ingested history — see
    `MIN_HISTORY_LENGTH`), the same "reallocate/evaluate/report on what you
    actually hold" convention `performance`, `reports`, and `optimization`
    already use — rather than a fixed global symbol list every account got
    signals for regardless of what it held. An account with no positions, or
    whose held assets have no ingested price history yet, now correctly gets
    zero signals instead of a demo set for symbols it doesn't own.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = SignalRepository(db)

    def run(self, run_date: date_type | None = None, org_id: uuid.UUID | None = None) -> list[Signal]:
        """`org_id=None` (the scheduled/background default) runs for every
        workspace's accounts; passing a specific `org_id` (used by `POST
        /intelligence/run_now`) scopes the run to just that workspace's accounts."""
        run_date = run_date or datetime.now(timezone.utc).date()
        accounts = crud.list_accounts(self.db, org_id) if org_id is not None else crud.list_all_accounts(self.db)

        results: list[Signal] = []
        for account in accounts:
            results.extend(self._run_for_account(account, run_date))

        if not results:
            logger.warning(
                "Daily intelligence pipeline produced no signals: no account has at least "
                "%d days of ingested PriceHistory for a held asset yet (see app/live_data "
                "for how to ingest real price history)",
                MIN_HISTORY_LENGTH,
            )
        return results

    def _run_for_account(self, account: Account, run_date: date_type) -> list[Signal]:
        positions = crud.list_positions(self.db, account.id)
        held_symbols = [
            position.instrument.symbol for position in positions if position.quantity * position.avg_cost != 0
        ]
        if not held_symbols:
            return []

        series = build_portfolio_return_series(self.db, positions)
        tracked_symbols = series.symbols
        if not tracked_symbols:
            return []

        results: list[Signal] = []
        for symbol in tracked_symbols:
            try:
                fields = self._compute_asset_signals(
                    symbol, series.prices_by_symbol[symbol], series.returns_by_symbol, series.factor_returns, series.weights
                )
            except ValidationAppError as exc:
                # e.g. "GARCH fitting failed to converge": skip this symbol
                # today rather than lose every other symbol's signals.
                logger.warning("Daily intelligence: skipped %s for account %s (%s)", symbol, account.id, exc)
                continue
            signal = self.repository.upsert(
                portfolio_id=account.id, org_id=account.org_id, asset=symbol, date=run_date, user_id=account.user_id, **fields
            )
            results.append(signal)

        return results

    def _compute_asset_signals(
        self,
        symbol: str,
        prices: list[float],
        returns_by_symbol: dict[str, list[float]],
        factor_returns: dict[str, list[float]],
        weights: dict[str, float],
    ) -> dict:
        returns = returns_from_prices(prices).tolist()
        window = min(ROLLING_WINDOW, len(returns) - 1)

        garch_fit = volatility_forecast.fit_garch(returns)
        volatility_forecast_value = volatility_forecast.forecast_garch(returns, garch_fit, horizon=1)[0]

        regime = regime_detection.classify_regime(prices, window=min(ROLLING_WINDOW, len(prices) - 5))
        kalman = regime_detection.kalman_trend(prices)

        betas = factor_forecast.rolling_betas(returns_by_symbol[symbol], factor_returns["market"], window=window)
        drift = factor_forecast.forecast_beta_drift(betas, horizon=1)
        factor_drift = {"market": {"current_beta": drift["current_beta"], "drift_score": drift["drift_score"]}}

        correlation_signals = []
        for other_symbol, other_returns in returns_by_symbol.items():
            if other_symbol == symbol:
                continue
            pair_window = min(ROLLING_WINDOW, len(returns) - 1, len(other_returns) - 1)
            if pair_window < 5:
                continue
            rolling = stress_propagation_module.rolling_correlation(
                returns_by_symbol[symbol], other_returns, window=pair_window
            )
            spike = stress_propagation_module.predict_correlation_spike(rolling, horizon=1, spike_threshold=0.8)
            correlation_signals.append(1.0 if spike["will_spike"] else abs(spike["forecast"][0]))
        correlation_spike_prob = float(np.mean(correlation_signals)) if correlation_signals else 0.0

        stress_result = stress_propagation_module.stress_propagation(
            symbol, STRESS_SHOCK_PCT, returns_by_symbol, weights
        )

        ml_result = ml_signals.train_and_predict_direction(prices, "gradient_boosting")
        anomaly_result = ml_signals.detect_anomalies(prices)

        forward_cov = portfolio_risk_forecast.forward_covariance_matrix(returns_by_symbol)
        forward_volatility = forward_cov["forward_volatility"][symbol]
        drawdown_result = portfolio_risk_forecast.monte_carlo_expected_drawdown(
            forward_cov["forward_covariance"],
            forward_cov["symbols"],
            weights,
            horizon_days=20,
            num_simulations=500,
        )

        insights_payload = PredictiveInsightsRequest(
            regime_label=regime["label"],
            beta_drift_warnings=(
                [BetaDriftWarningInput(symbol=symbol, factor="market", drift_score=drift["drift_score"])]
                if drift["drift_warning"]
                else []
            ),
            probability_up=ml_result["probability_up"],
            probability_down=ml_result["probability_down"],
            expected_drawdown=drawdown_result["expected_drawdown"],
        )
        insights = generate_predictive_insights(insights_payload)

        return {
            "volatility_forecast": volatility_forecast_value,
            "regime": regime["label"],
            "trend_direction": kalman["current_trend"],
            "factor_drift": factor_drift,
            "correlation_spike_prob": correlation_spike_prob,
            "stress_impact": stress_result,
            "ml_prob_up": ml_result["probability_up"],
            "ml_prob_down": ml_result["probability_down"],
            "anomaly_score": float(anomaly_result["anomaly_scores"][-1]),
            "forward_volatility": forward_volatility,
            "expected_drawdown": drawdown_result["expected_drawdown"],
            "actionable_insights": insights["insights"],
        }
