from app.alerts import service
from app.alerts.schemas import HealthCheckRequest


def test_check_concentration_flags_over_threshold():
    alerts = service.check_concentration({"AAPL": 0.4, "MSFT": 0.1}, threshold=0.25)
    assert len(alerts) == 1
    assert alerts[0]["type"] == "concentration"


def test_check_drawdown_flags_severe_drawdown():
    prices = [100, 120, 60, 65, 70]
    alerts = service.check_drawdown(prices, threshold=-0.15)
    assert len(alerts) == 1
    assert alerts[0]["severity"] == "critical"


def test_check_drawdown_silent_when_within_threshold():
    prices = [100, 101, 99, 100]
    alerts = service.check_drawdown(prices, threshold=-0.15)
    assert alerts == []


def test_check_correlation_spike_flags_high_correlation():
    symbols = ["AAPL", "MSFT"]
    matrix = [[1.0, 0.9], [0.9, 1.0]]
    alerts = service.check_correlation_spike(matrix, symbols, threshold=0.85)
    assert len(alerts) == 1


def test_check_factor_drift_flags_large_moves():
    current = {"market": 0.5, "size": 0.1}
    baseline = {"market": 0.2, "size": 0.1}
    alerts = service.check_factor_drift(current, baseline, threshold=0.15)
    assert len(alerts) == 1
    assert "market" in alerts[0]["message"]


def test_compute_health_score_bounds():
    assert service.compute_health_score([]) == 100
    many_criticals = [{"type": "drawdown", "severity": "critical", "message": "x"}] * 10
    assert service.compute_health_score(many_criticals) == 0


def test_evaluate_combines_all_checks():
    payload = HealthCheckRequest(
        weights={"AAPL": 0.4},
        prices=[100, 120, 60],
        concentration_threshold=0.25,
        drawdown_threshold=-0.15,
    )
    result = service.evaluate(payload)
    assert result.health_score < 100
    assert len(result.alerts) >= 2
