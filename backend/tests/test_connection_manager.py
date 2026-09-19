import pytest

from app.streaming.connection_manager import ConnectionManager


class FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[str] = []
        self.accepted = False

    async def accept(self) -> None:
        self.accepted = True

    async def send_text(self, data: str) -> None:
        self.sent.append(data)


@pytest.mark.asyncio
async def test_connect_accepts_and_registers():
    manager = ConnectionManager()
    ws = FakeWebSocket()

    await manager.connect("market", ws)

    assert ws.accepted is True


@pytest.mark.asyncio
async def test_broadcast_sends_to_all_subscribers_on_channel():
    manager = ConnectionManager()
    ws1, ws2 = FakeWebSocket(), FakeWebSocket()
    await manager.connect("market", ws1)
    await manager.connect("market", ws2)

    await manager.broadcast("market", {"symbol": "AAPL", "price": 150.0})

    assert len(ws1.sent) == 1
    assert len(ws2.sent) == 1
    assert "AAPL" in ws1.sent[0]


@pytest.mark.asyncio
async def test_broadcast_does_not_cross_channels():
    manager = ConnectionManager()
    market_ws, alerts_ws = FakeWebSocket(), FakeWebSocket()
    await manager.connect("market", market_ws)
    await manager.connect("alerts", alerts_ws)

    await manager.broadcast("market", {"symbol": "AAPL"})

    assert len(market_ws.sent) == 1
    assert len(alerts_ws.sent) == 0


@pytest.mark.asyncio
async def test_disconnect_removes_subscriber():
    manager = ConnectionManager()
    ws = FakeWebSocket()
    await manager.connect("market", ws)
    await manager.disconnect("market", ws)

    await manager.broadcast("market", {"symbol": "AAPL"})

    assert ws.sent == []


@pytest.mark.asyncio
async def test_broadcast_drops_failing_subscriber():
    class FailingWebSocket(FakeWebSocket):
        async def send_text(self, data: str) -> None:
            raise ConnectionError("closed")

    manager = ConnectionManager()
    failing = FailingWebSocket()
    healthy = FakeWebSocket()
    await manager.connect("market", failing)
    await manager.connect("market", healthy)

    await manager.broadcast("market", {"symbol": "AAPL"})
    await manager.broadcast("market", {"symbol": "AAPL"})

    assert len(healthy.sent) == 2
