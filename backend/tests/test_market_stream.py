from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import app.streaming.market_stream as market_stream_module
from app.streaming.market_stream import (
    DEFAULT_EXCHANGE,
    EXTENDED_SESSION_VOLATILITY,
    REGULAR_SESSION_VOLATILITY,
    MarketStream,
    is_market_open,
)

_EASTERN = ZoneInfo("America/New_York")


def _eastern(year, month, day, hour, minute=0):
    return datetime(year, month, day, hour, minute, tzinfo=_EASTERN)


def test_market_open_during_regular_weekday_hours():
    # Tuesday, 2024-01-02, 10:00 ET
    assert is_market_open(_eastern(2024, 1, 2, 10, 0)) is True


def test_market_closed_before_open():
    assert is_market_open(_eastern(2024, 1, 2, 9, 0)) is False


def test_market_closed_after_close():
    assert is_market_open(_eastern(2024, 1, 2, 16, 30)) is False


def test_market_closed_on_weekend():
    # Saturday, 2024-01-06, mid-day ET
    assert is_market_open(_eastern(2024, 1, 6, 12, 0)) is False


@pytest.fixture(autouse=True)
def _isolate_shared_ai_monitor(monkeypatch):
    # `tick()` calls the module-global `ai_monitor` singleton (shared with the
    # real streaming pipeline) even when there are no risk events, which would
    # otherwise leak "commentary seen" state into unrelated tests elsewhere in
    # the suite (e.g. test_streaming_endpoints.test_live_monitor_endpoint_with_no_events)
    # that assert on ai_monitor starting out empty.
    monkeypatch.setattr(market_stream_module, "ai_monitor", market_stream_module.ai_monitor.__class__())


@pytest.mark.asyncio
async def test_tick_includes_exchange_and_market_open_fields():
    stream = MarketStream(symbols=["AAPL"])
    ticks = await stream.tick()
    assert len(ticks) == 1
    tick = ticks[0]
    assert tick["exchange"] == "NASDAQ"
    assert isinstance(tick["market_open"], bool)


@pytest.mark.asyncio
async def test_tick_uses_default_exchange_for_unrecognized_symbol():
    stream = MarketStream(symbols=["ZZZZ"])
    ticks = await stream.tick()
    assert ticks[0]["exchange"] == DEFAULT_EXCHANGE


class _RecordingRng:
    """Stands in for `random.Random` to capture the (mu, sigma) `tick()` actually
    requests, without depending on real randomness to assert on volatility."""

    def __init__(self) -> None:
        self.calls: list[tuple[float, float]] = []

    def gauss(self, mu: float, sigma: float) -> float:
        self.calls.append((mu, sigma))
        return 0.0


@pytest.mark.asyncio
async def test_tick_dampens_volatility_when_market_closed(monkeypatch):
    monkeypatch.setattr(market_stream_module, "is_market_open", lambda: False)
    stream = MarketStream(symbols=["AAPL"])
    recorder = _RecordingRng()
    stream._rng = recorder

    await stream.tick()

    assert recorder.calls == [(0, EXTENDED_SESSION_VOLATILITY)]


@pytest.mark.asyncio
async def test_tick_uses_regular_volatility_when_market_open(monkeypatch):
    monkeypatch.setattr(market_stream_module, "is_market_open", lambda: True)
    stream = MarketStream(symbols=["AAPL"])
    recorder = _RecordingRng()
    stream._rng = recorder

    await stream.tick()

    assert recorder.calls == [(0, REGULAR_SESSION_VOLATILITY)]


def test_us_market_hours_now_respect_nyse_holidays(market):
    market("US")
    assert is_market_open(_eastern(2026, 11, 26, 11, 0)) is False  # Thanksgiving, mid-session


def test_india_streams_an_nse_basket_on_indian_hours(market):
    market("IN")
    stream = MarketStream()
    assert stream.symbols == ["NSE:RELIANCE", "NSE:TCS", "NSE:HDFCBANK", "NSE:INFY"]
    ist = ZoneInfo("Asia/Kolkata")
    assert is_market_open(datetime(2026, 11, 5, 9, 15, tzinfo=ist)) is True  # NSE open
    assert is_market_open(datetime(2026, 11, 5, 15, 30, tzinfo=ist)) is False  # NSE close
    assert is_market_open(datetime(2026, 11, 5, 10, 0, tzinfo=ZoneInfo("America/New_York"))) is False  # 20:30 IST
    assert is_market_open(datetime(2026, 1, 26, 11, 0, tzinfo=ist)) is False  # Republic Day


@pytest.mark.asyncio
async def test_india_ticks_carry_the_nse_exchange(market, monkeypatch):
    market("IN")
    monkeypatch.setattr(market_stream_module, "is_market_open", lambda: True)
    ticks = await MarketStream().tick()
    assert {t["symbol"]: t["exchange"] for t in ticks} == {
        "NSE:RELIANCE": "NSE", "NSE:TCS": "NSE", "NSE:HDFCBANK": "NSE", "NSE:INFY": "NSE",
    }


def test_us_basket_is_unchanged(market):
    market("US")
    assert MarketStream().symbols == ["AAPL", "MSFT", "GOOGL", "AMZN"]
