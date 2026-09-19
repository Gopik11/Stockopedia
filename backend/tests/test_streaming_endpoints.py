import pytest
from starlette.websockets import WebSocketDisconnect

from app.streaming.market_stream import market_stream


def test_ws_market_sends_initial_snapshot(client):
    with client.websocket_connect(f"/ws/market?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"
        assert set(message["prices"].keys()) == set(market_stream.symbols)


def test_ws_alerts_sends_initial_snapshot(client):
    with client.websocket_connect(f"/ws/alerts?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"
        assert "events" in message


def test_ws_ai_sends_initial_snapshot(client):
    with client.websocket_connect(f"/ws/ai?token={client.auth_token}") as websocket:
        message = websocket.receive_json()
        assert message["type"] == "snapshot"
        assert "latest" in message


def test_ws_market_rejects_missing_token(client):
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws/market"):
            pass


def test_live_monitor_endpoint_with_no_events(client):
    response = client.get("/ai/live_monitor")
    assert response.status_code == 200
    body = response.json()
    assert body["latest_commentary"] is None
    assert body["recent_events"] == []
