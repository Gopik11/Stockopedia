from collections import deque

import pytest

from app.streaming.risk_engine import RiskEngine, _returns_from_prices


def test_returns_from_prices():
    returns = _returns_from_prices([100, 110, 99])
    assert returns[0] == pytest.approx(0.10)
    assert returns[1] == pytest.approx((99 - 110) / 110)


def test_returns_from_prices_too_short():
    assert _returns_from_prices([100]) == []


def test_evaluate_flags_high_volatility():
    engine = RiskEngine(symbols=["AAPL"], volatility_threshold=0.01)
    prices = [100 * (1 + 0.05 * ((-1) ** i)) for i in range(15)]
    history = {"AAPL": deque(prices, maxlen=60)}

    events = engine.evaluate(history)

    assert any(e["type"] == "volatility" for e in events)
    assert all("timestamp" in e for e in events)


def test_evaluate_flags_drawdown():
    engine = RiskEngine(symbols=["AAPL"], drawdown_threshold=-0.1)
    prices = [100, 120, 90, 95, 100, 105, 100, 98, 97, 96]
    history = {"AAPL": deque(prices, maxlen=60)}

    events = engine.evaluate(history)

    assert any(e["type"] == "drawdown" for e in events)


def test_evaluate_flags_correlation_spike():
    engine = RiskEngine(symbols=["AAPL", "MSFT"], correlation_threshold=0.5)
    base = [100 + i + ((-1) ** i) for i in range(15)]
    history = {"AAPL": deque(base, maxlen=60), "MSFT": deque(base, maxlen=60)}

    events = engine.evaluate(history)

    assert any(e["type"] == "correlation_spike" for e in events)


def test_compute_betas_sets_baseline_on_first_call():
    engine = RiskEngine(symbols=["AAPL", "MSFT"])
    prices_a = [100 + i * 0.5 for i in range(15)]
    prices_b = [200 - i * 0.3 for i in range(15)]
    history = {"AAPL": deque(prices_a, maxlen=60), "MSFT": deque(prices_b, maxlen=60)}

    engine.evaluate(history)

    assert engine.baseline_betas is not None
    assert set(engine.baseline_betas.keys()) == {"AAPL", "MSFT"}
    assert all(isinstance(v, float) for v in engine.baseline_betas.values())


def test_event_log_caps_at_100():
    engine = RiskEngine(symbols=["AAPL"], volatility_threshold=0.0)
    prices = list(range(100, 115))
    history = {"AAPL": deque(prices, maxlen=60)}
    for _ in range(60):
        engine.evaluate(history)
    assert len(engine.event_log) <= 100


def test_beta_drift_self_resolves_as_sustained_regime_settles_into_the_baseline():
    """A single frozen baseline would flag the same "exposure drifted" alert on
    every tick forever once a sustained regime shift crosses the threshold —
    this is the bug behind a live feed spamming identical warnings. The
    baseline should instead decay toward a persistent new level so the alert
    fires when the shift is new and clears once it's absorbed as normal."""
    engine = RiskEngine(symbols=["AAPL", "MSFT"], beta_drift_threshold=0.1, baseline_decay=0.05)
    prices_a = [100 + i * 0.5 for i in range(30)]
    baseline_history = {
        "AAPL": deque(prices_a, maxlen=60),
        "MSFT": deque([200 - i * 0.3 for i in range(30)], maxlen=60),
    }
    engine.evaluate(baseline_history)
    assert engine.baseline_betas is not None

    shifted_history = {
        "AAPL": deque(prices_a, maxlen=60),
        "MSFT": deque([200 + i * 5.0 for i in range(30)], maxlen=60),
    }
    first_events = engine.evaluate(shifted_history)
    assert any(e["type"] == "beta_drift" for e in first_events)

    later_events: list[dict] = []
    for _ in range(200):
        later_events = engine.evaluate(shifted_history)
    assert not any(e["type"] == "beta_drift" for e in later_events)
