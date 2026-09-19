import asyncio
import json
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Unified event dispatcher: fans out a channel's messages to every
    WebSocket currently subscribed to it."""

    def __init__(self) -> None:
        self._channels: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._channels.setdefault(channel, set()).add(websocket)

    async def disconnect(self, channel: str, websocket: WebSocket) -> None:
        async with self._lock:
            subscribers = self._channels.get(channel)
            if subscribers is not None:
                subscribers.discard(websocket)

    async def broadcast(self, channel: str, message: dict[str, Any]) -> None:
        async with self._lock:
            subscribers = list(self._channels.get(channel, set()))

        payload = json.dumps(message, default=str)
        for websocket in subscribers:
            try:
                await websocket.send_text(payload)
            except Exception:
                await self.disconnect(channel, websocket)


connection_manager = ConnectionManager()
