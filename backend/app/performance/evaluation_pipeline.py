import logging
import uuid
from datetime import date as date_type
from datetime import datetime, timezone

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models.signal import Signal
from app.db.models.signal_performance import SignalPerformance
from app.performance import metrics as metrics_module
from app.performance.realized_data import get_realized_outcomes
from app.performance.repository import PerformanceRepository

logger = logging.getLogger(__name__)


class EvaluationPipeline:
    """Evaluates previously-generated `Signal` rows against what actually happened,
    once real, calendar-dated price history exists for the days that follow. See
    `realized_data.get_realized_outcomes` for why this reads from `PriceHistory`
    rather than the mock market tick stream that generated the signals themselves.
    """

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = PerformanceRepository(db)

    def run(
        self, evaluation_date: date_type | None = None, org_id: uuid.UUID | None = None
    ) -> list[SignalPerformance]:
        """`org_id=None` (the scheduled/background default) evaluates every
        workspace's pending signals; passing a specific `org_id` (used by
        `POST /performance/run_now`) scopes the run to just that workspace's."""
        evaluation_date = evaluation_date or datetime.now(timezone.utc).date()

        pending = self._pending_signals(evaluation_date, org_id)
        if not pending:
            logger.info("Evaluation pipeline: no pending signals to evaluate")
            return []

        outcomes_by_signal: dict[uuid.UUID, dict] = {}
        for signal in pending:
            outcome = get_realized_outcomes(self.db, signal.asset, signal.date)
            if outcome is not None:
                outcomes_by_signal[signal.id] = outcome

        if not outcomes_by_signal:
            logger.info("Evaluation pipeline: no realized price history yet for pending signals")
            return []

        # Cross-sectional equal-weighted benchmark: the average realized 1-day return
        # across every signal evaluated in this same run. This codebase has no real
        # market-index endpoint, so this is a documented stand-in for one — the same
        # role `streaming.risk_engine.compute_market_proxy` plays for the "market"
        # factor elsewhere in the predictive stack.
        one_day_returns = [
            outcome["horizon_return_1d"] for outcome in outcomes_by_signal.values() if outcome["horizon_return_1d"] is not None
        ]
        benchmark_return = float(np.mean(one_day_returns)) if one_day_returns else 0.0

        results: list[SignalPerformance] = []
        touched: set[tuple[uuid.UUID, uuid.UUID, int, str]] = set()

        for signal in pending:
            outcome = outcomes_by_signal.get(signal.id)
            if outcome is None:
                continue

            hit_rate, error, alpha_contribution = self._score_signal(signal, outcome, benchmark_return)

            performance = self.repository.upsert_performance(
                signal_id=signal.id,
                user_id=signal.user_id,
                org_id=signal.org_id,
                portfolio_id=signal.portfolio_id,
                asset=signal.asset,
                date=evaluation_date,
                horizon_return_1d=outcome["horizon_return_1d"],
                horizon_return_3d=outcome["horizon_return_3d"],
                horizon_return_7d=outcome["horizon_return_7d"],
                realized_vol=outcome["realized_vol"],
                realized_regime=outcome["realized_regime"],
                hit_rate=hit_rate,
                error=error,
                alpha_contribution=alpha_contribution,
            )
            results.append(performance)
            touched.add((signal.user_id, signal.org_id, signal.portfolio_id, signal.asset))

        for touched_user_id, touched_org_id, touched_portfolio_id, touched_asset in touched:
            metrics_module.compute_and_store_metrics(
                self.db, touched_user_id, touched_org_id, touched_portfolio_id, touched_asset, evaluation_date
            )

        return results

    def _pending_signals(self, evaluation_date: date_type, org_id: uuid.UUID | None) -> list[Signal]:
        already_evaluated = select(SignalPerformance.signal_id)
        stmt = select(Signal).where(Signal.date < evaluation_date, Signal.id.not_in(already_evaluated))
        if org_id is not None:
            stmt = stmt.where(Signal.org_id == org_id)
        return list(self.db.scalars(stmt.order_by(Signal.date)))

    @staticmethod
    def _score_signal(
        signal: Signal, outcome: dict, benchmark_return: float
    ) -> tuple[float | None, float | None, float | None]:
        """hit_rate/alpha_contribution are scored on the 1-day horizon against the
        signal's own ML directional call (`ml_prob_up`); `error` is the volatility
        forecast's absolute error against realized volatility. `alpha_contribution`
        rewards the signal for correctly calling outperformance/underperformance
        relative to the cross-sectional benchmark, and penalizes it for calling the
        wrong direction — `(realized - benchmark) * predicted_direction_sign`."""
        realized_1d = outcome["horizon_return_1d"]

        hit_rate = None
        alpha_contribution = None
        if realized_1d is not None and signal.ml_prob_up is not None and signal.ml_prob_up != 0.5:
            predicted_up = signal.ml_prob_up > 0.5
            actual_up = realized_1d > 0
            hit_rate = 1.0 if predicted_up == actual_up else 0.0
            direction_sign = 1.0 if predicted_up else -1.0
            alpha_contribution = (realized_1d - benchmark_return) * direction_sign

        error = None
        if signal.volatility_forecast is not None and outcome["realized_vol"] is not None:
            error = abs(signal.volatility_forecast - outcome["realized_vol"])

        return hit_rate, error, alpha_contribution
