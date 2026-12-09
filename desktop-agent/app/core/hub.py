"""Event hub: sends agent events to every connected website tab."""
from __future__ import annotations

import asyncio
import json
import threading
from typing import Any


class Hub:
    def __init__(self) -> None:
        self._clients: set[Any] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._lock = threading.Lock()

    def bind(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def register(self, websocket) -> None:
        with self._lock:
            self._clients.add(websocket)

    async def unregister(self, websocket) -> None:
        with self._lock:
            self._clients.discard(websocket)

    @property
    def client_count(self) -> int:
        with self._lock:
            return len(self._clients)

    async def broadcast(self, payload: dict) -> None:
        message = json.dumps(payload, default=str)
        with self._lock:
            clients = list(self._clients)
        dead = []
        for websocket in clients:
            try:
                await websocket.send_text(message)
            except Exception:
                dead.append(websocket)
        if dead:
            with self._lock:
                for websocket in dead:
                    self._clients.discard(websocket)

    def publish(self, payload: dict) -> None:
        """Thread safe publish. Callable from voice threads."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(payload), loop)
        except Exception:
            pass


hub = Hub()
