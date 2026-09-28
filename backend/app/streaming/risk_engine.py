from collections import deque
from datetime import datetime, timezone

import numpy as np

from app.alerts.service import check_correlation_spike, check_drawdown, check_factor_drift
from app.analytics.service import calculate_correlation_matrix, calculate_volatility


def _returns_from_prices(prices: list[float]) -> list[float]:
    array = np.asarray(prices, dtype=float)
    if len(array) < 2:
        return []
    return (array[1:] / array[:-1] - 1.0).tolist()


class RiskEngine:
    """Applies the same volatility/drawdown/correlation/drift primitives used
    by the batch `analytics` and `alerts` modules to a rolling window of
    streamed prices, evaluated on every tick."""

    def __init__(
        self,
        symbols: list[str],
        volatility_threshold: float = 0.35,
        beta_drift_threshold: float = 0.5,
        correlation_threshold: float = 0.9,
        drawdown_threshold: float = -0.1,
        baseline_decay: float = 0.02,
    ) -> None:
        self.symbols = symbols
        self.volatility_threshold = volatility_threshold
        self.beta_drift_threshold = beta_drift_threshold
        self.correlation_threshold = correlation_threshold
        self.drawdown_threshold = drawdown_threshold
        # Each tick nudges the baseline this fraction of the way toward the
        # current beta, so a sustained new level is absorbed as the normal
        # within a few minutes instead of being measured against a value
        # pinned at server boot forever.
        self.baseline_decay = baseline_decay
        self.baseline_betas: dict[str, float] | None = None
        # Betas are recomputed from a 60-sample *sliding* window every tick,
        # not a one-time snapshot, so the estimate itself stays noisy
        # indefinitely - decaying the baseline alone isn't enough, because it
        # keeps chasing a target that keeps wobbling. Tracking which factors
        # are *currently* past the threshold and only emitting an event on
        # the tick a factor newly crosses into drift (not on every tick it
        # remains there) is what actually stops the same "exposure drifted"
        # alert from repeating every second for as long as the condition
        # holds.
        self._drifting_factors: set[str] = set()
        self.event_log: list[dict] = []

    def compute_market_proxy(self, history: dict[str, "deque[float]"]) -> list[float]:
        returns_by_symbol = {
            symbol: _returns_from_prices(list(prices))
            for symbol, prices in history.items()
            if len(prices) >= 2
        }
        lengths = {len(r) for r in returns_by_symbol.values()}
        if not lengths or len(lengths) != 1:
            return []
        length = lengths.pop()
        return [
            float(np.mean([returns_by_symbol[symbol][i] for symbol in returns_by_symbol]))
            for i in range(length)
        ]

    def compute_betas(self, history: dict[str, "deque[float]"]) -> dict[str, float]:
        market = self.compute_market_proxy(history)
        if len(market) < 5:
            return {}

        market_array = np.asarray(market)
        market_variance = float(np.var(market_array, ddof=1))
        if market_variance == 0:
            return {}

        betas: dict[str, float] = {}
        for symbol, prices in history.items():
            returns = _returns_from_prices(list(prices))
            if len(returns) != len(market):
                continue
            covariance = float(np.cov(returns, market_array)[0, 1])
            betas[symbol] = covariance / market_variance
        return betas

    def evaluate(self, history: dict[str, "deque[float]"]) -> list[dict]:
        events: list[dict] = []

        for symbol, prices in history.items():
            price_list = list(prices)
            if len(price_list) < 10:
                continue

            volatility = calculate_volatility(price_list, annualize=True)
            if volatility > self.volatility_threshold:
                events.append(
                    {
                        "type": "volatility",
                        "severity": "warning",
                        "symbol": symbol,
                        "message": (
                            f"{symbol} annualized volatility {volatility:.1%} exceeds "
                            f"{self.volatility_threshold:.0%}"
                        ),
                    }
                )

            for alert in check_drawdown(price_list, self.drawdown_threshold):
                events.append({**alert, "symbol": symbol})

        betas = self.compute_betas(history)
        if betas:
            if self.baseline_betas is None:
                self.baseline_betas = dict(betas)
            else:
                drift_alerts = check_factor_drift(betas, self.baseline_betas, self.beta_drift_threshold)
                currently_drifting = {alert["factor"] for alert in drift_alerts}
                for alert in drift_alerts:
                    if alert["factor"] not in self._drifting_factors:
                        events.append({**alert, "type": "beta_drift"})
                self._drifting_factors = currently_drifting

                for symbol, beta in betas.items():
                    previous = self.baseline_betas.get(symbol, beta)
                    self.baseline_betas[symbol] = previous + self.baseline_decay * (beta - previous)

        returns_by_symbol = {
            symbol: _returns_from_prices(list(prices))
            for symbol, prices in history.items()
            if len(prices) >= 10
        }
        lengths = {len(r) for r in returns_by_symbol.values()}
        if len(returns_by_symbol) >= 2 and len(lengths) == 1:
            correlation = calculate_correlation_matrix(returns_by_symbol)
            events.extend(
                check_correlation_spike(correlation["matrix"], correlation["symbols"], self.correlation_threshold)
            )

        timestamp = datetime.now(timezone.utc).isoformat()
        for event in events:
            event["timestamp"] = timestamp
        self.event_log.extend(events)
        self.event_log = self.event_log[-100:]

        return events
