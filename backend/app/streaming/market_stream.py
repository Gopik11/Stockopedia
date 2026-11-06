import asyncio
import random
from collections import deque
from datetime import datetime, timezone

from app.markets.calendars import calendar_for
from app.markets.listings import split_listing
from app.markets.registry import get_market
from app.streaming.ai_monitor import ai_monitor
from app.streaming.connection_manager import connection_manager
from app.streaming.risk_engine import RiskEngine

# The simulated reference basket per market (the Live Risk Monitor page names
# the same symbols): large, liquid names on each market's main exchange.
STREAM_BASKETS: dict[str, list[str]] = {
    "US": ["AAPL", "MSFT", "GOOGL", "AMZN"],
    "IN": ["NSE:RELIANCE", "NSE:TCS", "NSE:HDFCBANK", "NSE:INFY"],
}
WINDOW_SIZE = 60

# The US basket is NASDAQ-listed; unrecognized bare symbols fall back to
# NASDAQ too rather than guessing NYSE. NSE:/BSE: listings name their own.
EXCHANGE_BY_SYMBOL: dict[str, str] = {
    "AAPL": "NASDAQ",
    "MSFT": "NASDAQ",
    "GOOGL": "NASDAQ",
    "AMZN": "NASDAQ",
}
DEFAULT_EXCHANGE = "NASDAQ"

# Regular-session volatility stays as before; outside regular hours the walk
# is dampened to roughly 1/10th, standing in for the much lower liquidity of
# pre/post-market trading (still real movement, just far smaller — a fully
# frozen line outside regular hours would actually be less realistic, not more,
# since real tickers do keep moving a little in extended hours).
REGULAR_SESSION_VOLATILITY = 0.004
EXTENDED_SESSION_VOLATILITY = 0.0004


def default_symbols() -> list[str]:
    """The deployment market's simulated basket."""
    return list(STREAM_BASKETS.get(get_market().code, STREAM_BASKETS["US"]))


def exchange_of(symbol: str) -> str:
    exchange, _code = split_listing(symbol)
    return exchange or EXCHANGE_BY_SYMBOL.get(symbol, DEFAULT_EXCHANGE)


def is_market_open(now: datetime | None = None) -> bool:
    """The deployment market's regular session (NYSE 9:30-16:00 ET, NSE
    9:15-15:30 IST), holidays included (app.markets.calendars)."""
    return calendar_for().is_open(now)


class MarketStream:
    """Mock live price generator standing in for a real vendor feed (Polygon,
    Alpha Vantage, ...). Swap `tick()`'s random-walk body for a real
    websocket/poll client later — the broadcast, risk-evaluation, and AI
    commentary pipeline downstream of it does not need to change."""

    def __init__(self, symbols: list[str] | None = None, seed: int = 7) -> None:
        self.symbols = symbols or default_symbols()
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
        market_open = is_market_open()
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
                "exchange": exchange_of(symbol),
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
