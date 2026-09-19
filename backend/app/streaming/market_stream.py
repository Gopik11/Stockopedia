import asyncio
import random
from collections import deque
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from app.streaming.ai_monitor import ai_monitor
from app.streaming.connection_manager import connection_manager
from app.streaming.risk_engine import RiskEngine

DEFAULT_SYMBOLS = ["AAPL", "MSFT", "GOOGL", "AMZN"]
WINDOW_SIZE = 60

# Every symbol this mock feed has ever carried is NASDAQ-listed; unrecognized
# symbols fall back to NASDAQ too rather than guessing NYSE.
EXCHANGE_BY_SYMBOL: dict[str, str] = {
    "AAPL": "NASDAQ",
    "MSFT": "NASDAQ",
    "GOOGL": "NASDAQ",
    "AMZN": "NASDAQ",
}
DEFAULT_EXCHANGE = "NASDAQ"

_EASTERN = ZoneInfo("America/New_York")
_MARKET_OPEN = time(9, 30)
_MARKET_CLOSE = time(16, 0)

# Regular-session volatility stays as before; outside regular hours the walk
# is dampened to roughly 1/10th, standing in for the much lower liquidity of
# pre/post-market trading (still real movement, just far smaller — a fully
# frozen line outside 9:30-4:00 ET would actually be less realistic, not more,
# since real tickers do keep moving a little in extended hours).
REGULAR_SESSION_VOLATILITY = 0.004
EXTENDED_SESSION_VOLATILITY = 0.0004


def is_us_equity_market_open(now: datetime | None = None) -> bool:
    """Regular-hours check only (9:30am-4:00pm ET, Mon-Fri). Does not account for
    US market holidays, so it will report "open" on a weekday holiday like
    Thanksgiving — good enough for a UI status indicator on a mock feed, not a
    substitute for a real trading-calendar holiday list."""
    now = (now or datetime.now(timezone.utc)).astimezone(_EASTERN)
    if now.weekday() >= 5:
        return False
    return _MARKET_OPEN <= now.time() < _MARKET_CLOSE


class MarketStream:
    """Mock live price generator standing in for a real vendor feed (Polygon,
    Alpha Vantage, ...). Swap `tick()`'s random-walk body for a real
    websocket/poll client later — the broadcast, risk-evaluation, and AI
    commentary pipeline downstream of it does not need to change."""

    def __init__(self, symbols: list[str] | None = None, seed: int = 7) -> None:
        self.symbols = symbols or DEFAULT_SYMBOLS
        self._rng = random.Random(seed)
        self.prices: dict[str, float] = {symbol: 100.0 + i * 10 for i, symbol in enumerate(self.symbols)}
        self.history: dict[str, deque[float]] = {symbol: deque(maxlen=WINDOW_SIZE) for symbol in self.symbols}
        for symbol, price in self.prices.items():
            self.history[symbol].append(price)
        self.risk_engine = RiskEngine(self.symbols)
        self._task: asyncio.Task | None = None

    def snapshot(self) -> dict[str, float]:
        return dict(self.prices)

    async def tick(self) -> list[dict]:
        timestamp = datetime.now(timezone.utc).isoformat()
        market_open = is_us_equity_market_open()
        volatility = REGULAR_SESSION_VOLATILITY if market_open else EXTENDED_SESSION_VOLATILITY
        ticks = []
        for symbol in self.symbols:
            change_pct = self._rng.gauss(0, volatility)
            new_price = max(0.01, self.prices[symbol] * (1 + change_pct))
            self.prices[symbol] = new_price
            self.history[symbol].append(new_price)
            tick = {
                "symbol": symbol,
                "price": round(new_price, 4),
                "timestamp": timestamp,
                "exchange": EXCHANGE_BY_SYMBOL.get(symbol, DEFAULT_EXCHANGE),
                "market_open": market_open,
            }
            ticks.append(tick)
            await connection_manager.broadcast("market", tick)

        events = self.risk_engine.evaluate(self.history)
        for event in events:
            await connection_manager.broadcast("alerts", event)

        commentary = ai_monitor.react_to_events(events)
        if events:
            await connection_manager.broadcast("ai", commentary)

        return ticks

    async def run_forever(self, interval_seconds: float = 1.0) -> None:
        while True:
            await self.tick()
            await asyncio.sleep(interval_seconds)

    def start(self, interval_seconds: float = 1.0) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self.run_forever(interval_seconds))

    def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._task = None


market_stream = MarketStream()
