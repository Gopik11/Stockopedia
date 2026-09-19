from app.streaming.ai_monitor import AIMonitor


def test_react_to_events_with_no_events():
    monitor = AIMonitor()
    message = monitor.react_to_events([])
    assert "No material" in message["commentary"]
    assert message["key_insights"] == []
    assert message["triggered_by"] is None


def test_react_to_events_reports_critical_headline():
    monitor = AIMonitor()
    events = [{"type": "drawdown", "severity": "critical", "message": "AAPL drawdown -20%"}]
    message = monitor.react_to_events(events)
    assert "Critical" in message["commentary"]
    assert message["key_insights"] == ["AAPL drawdown -20%"]
    assert message["triggered_by"] == "drawdown"


def test_latest_and_recent_track_history():
    monitor = AIMonitor()
    for i in range(5):
        monitor.react_to_events([{"type": "volatility", "severity": "warning", "message": f"event {i}"}])
    assert monitor.latest()["key_insights"] == ["event 4"]
    assert len(monitor.recent(3)) == 3
