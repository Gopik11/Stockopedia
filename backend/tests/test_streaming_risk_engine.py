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
