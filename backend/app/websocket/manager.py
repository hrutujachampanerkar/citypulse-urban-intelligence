import asyncio
import json
from typing import Any, List
from fastapi import WebSocket
from app.core.utils import setup_logging, to_iso_utc, utc_now

logger = setup_logging()


class ConnectionManager:
    def __init__(self) -> None:
        self.active_connections: List[WebSocket] = []
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self.active_connections.append(websocket)
        logger.info("WebSocket connected. Active clients: %d", len(self.active_connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            if websocket in self.active_connections:
                self.active_connections.remove(websocket)
        logger.info("WebSocket disconnected. Active clients: %d", len(self.active_connections))

    async def broadcast(self, event_type: str, payload: Any) -> None:
        message = json.dumps({
            "event": event_type,
            "timestamp_utc": to_iso_utc(utc_now()),
            "data": payload,
        }, default=str)
        dead: List[WebSocket] = []
        async with self._lock:
            targets = list(self.active_connections)
        for ws in targets:
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    if ws in self.active_connections:
                        self.active_connections.remove(ws)

    @property
    def client_count(self) -> int:
        return len(self.active_connections)


ws_manager = ConnectionManager()
