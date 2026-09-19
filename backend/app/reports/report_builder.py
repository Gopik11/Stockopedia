import logging
from datetime import date as date_type
from datetime import datetime, timedelta, timezone
from typing import Any

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.analytics.attribution import compute_contributions, compute_portfolio_return, compute_position_returns
from app.db.models.account import Account
from app.db.models.signal import Signal
from app.db.models.signal_performance import SignalPerformance
from app.market_data import price_history_service
from app.performance import alpha_engine
from app.performance.metrics import directional_hit_rate
from app.portfolio import crud
from app.reports.ai_weekly_analyst import generate_weekly_analysis

logger = logging.getLogger(__name__)

STRESS_IMPACT_THRESHOLD = 0.05
CORRELATION_SPIKE_THRESHOLD = 0.5

Row = tuple[SignalPerformance, Signal]


def week_bounds(reference: date_type | None = None) -> tuple[date_type, date_type]:
    """Monday-through-Sunday week containing (or most recently completed before)
    `reference`. If `reference` is itself a Sunday, that same day is `week_end` —
    matching what `WeeklyReportScheduler` wants when it fires at Sunday 23:00 UTC."""
    reference = reference or datetime.now(timezone.utc).date()
    days_since_sunday = (reference.weekday() - 6) % 7  # Monday=0 ... Sunday=6
    week_end = reference - timedelta(days=days_since_sunday)
    week_start = week_end - timedelta(days=6)
    return week_start, week_end


class WeeklyReportBuilder:
    """Assembles one structured weekly investor report for one (user, portfolio),
    reading only data this codebase already persists: `PriceHistory` for weekly
    returns (same reasoning as Phase 5's evaluation pipeline — real, calendar-dated
    prices, not the mock tick stream), `Signal` rows for regime/volatility/factor
    drift, and `SignalPerformance` for signal accuracy. Never fabricates a number —
    every field is `None`/empty when there isn't enough persisted data to compute it.
    """

    def __init__(self, db: Session) -> None:
        self.db = db

    def build(self, account: Account, reference: date_type | None = None) -> dict[str, Any]:
        week_start, week_end = week_bounds(reference)
        prev_start, prev_end = week_start - timedelta(days=7), week_start - timedelta(days=1)

        positions = crud.list_positions(self.db, account.id)
        weights = {
            position.instrument.symbol: position.quantity * position.avg_cost
            for position in positions
            if position.quantity * position.avg_cost != 0
        }
        if not weights:
            logger.info("Weekly report for account %s: no open positions to compute returns from", account.id)

        current_returns = self._weekly_returns(weights.keys(), week_start, week_end)
        previous_returns = self._weekly_returns(weights.keys(), prev_start, prev_end)

        current_signals = self._signals_in_range(account, week_start, week_end)
        previous_signals = self._signals_in_range(account, prev_start, prev_end)
        current_perf_rows = self._performance_rows_in_range(account, week_start, week_end)
        previous_perf_rows = self._performance_rows_in_range(account, prev_start, prev_end)

        summary = self._build_summary(
            weights, current_returns, previous_returns, current_signals, previous_signals,
            current_perf_rows, previous_perf_rows,
        )
        contributors = self._build_contributors(weights, current_returns)
        signal_performance = self._build_signal_performance(current_perf_rows)
        risk_and_regime = self._build_risk_and_regime(current_signals, previous_signals)
        factor_drift = self._build_factor_drift(current_signals)
        alpha_rankings = alpha_engine.rank_signals(self.db, account.user_id, account.id)

        report: dict[str, Any] = {
            "portfolio_id": account.id,
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "holdings": [
                {"asset": symbol, "weight": weight, "weekly_return": current_returns.get(symbol)}
                for symbol, weight in weights.items()
            ],
            "summary": summary,
            "contributors": contributors,
            "signal_performance": signal_performance,
            "risk_and_regime": risk_and_regime,
            "factor_drift": factor_drift,
            "alpha_rankings": alpha_rankings,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }
        report["ai_analysis"] = generate_weekly_analysis(report)
        return report

    def _weekly_returns(self, symbols, start: date_type, end: date_type) -> dict[str, float]:
        start_prices: dict[str, float] = {}
        end_prices: dict[str, float] = {}
        for symbol in symbols:
            series = price_history_service.get_price_series(self.db, symbol, start=start, end=end)
            if len(series.points) < 2:
                continue
            start_prices[symbol] = series.points[0].close_price
            end_prices[symbol] = series.points[-1].close_price
        return compute_position_returns(start_prices, end_prices)

    def _signals_in_range(self, account: Account, start: date_type, end: date_type) -> list[Signal]:
        return list(
            self.db.scalars(
                select(Signal)
                .where(
                    Signal.portfolio_id == account.id,
                    Signal.user_id == account.user_id,
                    Signal.date.between(start, end),
                )
                .order_by(Signal.date)
            )
        )

    def _performance_rows_in_range(self, account: Account, start: date_type, end: date_type) -> list[Row]:
        stmt = (
            select(SignalPerformance, Signal)
            .join(Signal, Signal.id == SignalPerformance.signal_id)
            .where(
                SignalPerformance.portfolio_id == account.id,
                SignalPerformance.user_id == account.user_id,
                SignalPerformance.date.between(start, end),
            )
            .order_by(SignalPerformance.date)
        )
        return [(row[0], row[1]) for row in self.db.execute(stmt).all()]

    def _build_summary(
        self, weights, current_returns, previous_returns, current_signals, previous_signals,
        current_perf_rows, previous_perf_rows,
    ) -> dict[str, Any]:
        total_return = None
        if weights and current_returns:
            total_return = compute_portfolio_return(compute_contributions(weights, current_returns))

        previous_week_return = None
        if weights and previous_returns:
            previous_week_return = compute_portfolio_return(compute_contributions(weights, previous_returns))

        current_vol = self._average(signal.volatility_forecast for signal in current_signals)
        previous_vol = self._average(signal.volatility_forecast for signal in previous_signals)
        volatility_change = (
            current_vol - previous_vol if current_vol is not None and previous_vol is not None else None
        )

        regime_counts: dict[str, int] = {}
        for signal in current_signals:
            if signal.regime:
                regime_counts[signal.regime] = regime_counts.get(signal.regime, 0) + 1
        dominant_regime = max(regime_counts, key=regime_counts.get) if regime_counts else None

        # Deliberately week-scoped, not the Signal Intelligence dashboard's 90-day
        # rolling alpha (`alpha_engine.compute_alpha_score`) — a weekly report should
        # score against what actually happened *this specific week*.
        current_alpha_score = self._weekly_alpha_score(current_perf_rows)
        previous_alpha_score = self._weekly_alpha_score(previous_perf_rows)
        alpha_score_change = (
            current_alpha_score - previous_alpha_score
            if current_alpha_score is not None and previous_alpha_score is not None
            else None
        )

        return {
            "total_return": total_return,
            "previous_week_return": previous_week_return,
            "volatility_forecast_avg": current_vol,
            "volatility_change": volatility_change,
            "dominant_regime": dominant_regime,
            "alpha_score_avg": current_alpha_score,
            "alpha_score_change": alpha_score_change,
        }

    def _build_contributors(self, weights, current_returns) -> dict[str, Any]:
        if not weights or not current_returns:
            return {"top": [], "bottom": []}

        contributions = compute_contributions(weights, current_returns)
        ranked = sorted(contributions.items(), key=lambda item: item[1], reverse=True)
        top = [{"asset": symbol, "contribution": value} for symbol, value in ranked[:3]]
        bottom = (
            [{"asset": symbol, "contribution": value} for symbol, value in reversed(ranked[-3:])]
            if len(ranked) > 3
            else []
        )
        return {"top": top, "bottom": bottom}

    def _build_signal_performance(self, rows: list[Row]) -> dict[str, Any]:
        hit_rate = directional_hit_rate(rows, "horizon_return_1d", "ml_prob_up")
        alpha_series = [perf.alpha_contribution for perf, _ in rows if perf.alpha_contribution is not None]
        alpha = float(np.mean(alpha_series)) if alpha_series else None

        ml_calls = [
            (signal.ml_prob_up > 0.5, perf.horizon_return_1d > 0)
            for perf, signal in rows
            if signal.ml_prob_up is not None and perf.horizon_return_1d is not None
        ]
        true_positives = sum(1 for predicted, actual in ml_calls if predicted and actual)
        false_positives = sum(1 for predicted, actual in ml_calls if predicted and not actual)
        false_negatives = sum(1 for predicted, actual in ml_calls if not predicted and actual)
        ml_precision = (
            true_positives / (true_positives + false_positives) if (true_positives + false_positives) > 0 else None
        )
        ml_recall = (
            true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) > 0 else None
        )

        return {
            "hit_rate": hit_rate,
            "alpha": alpha,
            "ml_precision": ml_precision,
            "ml_recall": ml_recall,
            "sample_size": len(rows),
        }

    def _build_risk_and_regime(self, current_signals: list[Signal], previous_signals: list[Signal]) -> dict[str, Any]:
        regime_history = [
            {"date": signal.date.isoformat(), "regime": signal.regime} for signal in current_signals if signal.regime
        ]

        by_date: dict[date_type, list[str]] = {}
        for signal in current_signals:
            if signal.regime:
                by_date.setdefault(signal.date, []).append(signal.regime)

        daily_dominant: dict[date_type, str] = {}
        for day, regimes in by_date.items():
            counts: dict[str, int] = {}
            for regime in regimes:
                counts[regime] = counts.get(regime, 0) + 1
            daily_dominant[day] = max(counts, key=counts.get)

        transitions = []
        ordered_days = sorted(daily_dominant)
        for previous_day, day in zip(ordered_days, ordered_days[1:]):
            if daily_dominant[previous_day] != daily_dominant[day]:
                transitions.append(
                    {"date": day.isoformat(), "from": daily_dominant[previous_day], "to": daily_dominant[day]}
                )

        stress_events = sum(
            1
            for signal in current_signals
            if signal.stress_impact and abs(signal.stress_impact.get("portfolio_impact_pct", 0.0)) > STRESS_IMPACT_THRESHOLD
        )
        correlation_spike_events = sum(
            1
            for signal in current_signals
            if signal.correlation_spike_prob is not None and signal.correlation_spike_prob > CORRELATION_SPIKE_THRESHOLD
        )

        current_drawdown = self._average(signal.expected_drawdown for signal in current_signals)
        previous_drawdown = self._average(signal.expected_drawdown for signal in previous_signals)
        drawdown_change = (
            current_drawdown - previous_drawdown
            if current_drawdown is not None and previous_drawdown is not None
            else None
        )

        return {
            "regime_history": regime_history,
            "regime_transitions": transitions,
            "stress_events": stress_events,
            "correlation_spike_events": correlation_spike_events,
            "expected_drawdown_avg": current_drawdown,
            "expected_drawdown_change": drawdown_change,
        }

    def _build_factor_drift(self, current_signals: list[Signal]) -> dict[str, Any]:
        drift_by_asset: dict[str, list[float]] = {}
        for signal in current_signals:
            if signal.factor_drift:
                score = signal.factor_drift.get("market", {}).get("drift_score")
                if score is not None:
                    drift_by_asset.setdefault(signal.asset, []).append(abs(score))

        averaged = {asset: float(np.mean(scores)) for asset, scores in drift_by_asset.items()}
        overall_average = float(np.mean(list(averaged.values()))) if averaged else None

        return {"average_drift_score": overall_average, "drift_by_asset": averaged}

    @staticmethod
    def _average(values) -> float | None:
        values = [value for value in values if value is not None]
        return float(np.mean(values)) if values else None

    @staticmethod
    def _weekly_alpha_score(rows: list[Row]) -> float | None:
        hit_rate = directional_hit_rate(rows, "horizon_return_1d", "ml_prob_up")
        directional_accuracy = directional_hit_rate(rows, "horizon_return_1d", "trend_direction")
        alpha_series = [perf.alpha_contribution for perf, _ in rows if perf.alpha_contribution is not None]
        if hit_rate is None or directional_accuracy is None or not alpha_series:
            return None
        if len(alpha_series) > 1:
            sharpe = float(np.mean(alpha_series) / (np.std(alpha_series, ddof=1) + 1e-9))
        else:
            sharpe = float(np.sign(alpha_series[0]))
        return hit_rate * directional_accuracy * max(sharpe, 0.0)
