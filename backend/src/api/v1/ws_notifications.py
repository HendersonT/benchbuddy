"""WebSocket endpoint for real-time notification push.

Authentication — single-use ticket flow
----------------------------------------
1.  Client POSTs  Bearer-JWT → POST /api/v1/auth/ws-ticket
2.  Server returns {"ticket": "<opaque>", "expires_in": 60}
3.  Client connects  WS /api/v1/ws/notifications?ticket=<opaque>
4.  Server consumes the ticket (single-use) and upgrades the connection.

The ticket scheme keeps the JWT off the query string and therefore out of
reverse-proxy access logs, browser history, and Referer headers.

The legacy ?token=<jwt> path is intentionally NOT supported.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query

from src.api.ws_tickets import ticket_store

router = APIRouter()

# ---------------------------------------------------------------------------
# Connection manager — maps user_id → set of active WebSocket connections
# ---------------------------------------------------------------------------

class ConnectionManager:
    """Manages active WebSocket connections per user."""

    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def connect(self, user_id: UUID, ws: WebSocket) -> None:
        await ws.accept()
        async with self._lock:
            self._connections[user_id].add(ws)

    async def disconnect(self, user_id: UUID, ws: WebSocket) -> None:
        async with self._lock:
            self._connections[user_id].discard(ws)
            if not self._connections[user_id]:
                del self._connections[user_id]

    async def broadcast_to_user(self, user_id: UUID, data: dict) -> None:
        """Send a JSON message to all connections for the given user."""
        async with self._lock:
            sockets = list(self._connections.get(user_id, set()))
        for ws in sockets:
            try:
                await ws.send_json(data)
            except Exception:
                # Connection went stale; clean up on next disconnect
                await self.disconnect(user_id, ws)

    def connected_user_ids(self) -> list[UUID]:
        """Return list of currently connected user IDs."""
        return list(self._connections.keys())


# Singleton — imported by notification service to push messages
ws_manager = ConnectionManager()


# ---------------------------------------------------------------------------
# WebSocket route
# ---------------------------------------------------------------------------

@router.websocket("/api/v1/ws/notifications")
async def notifications_ws(
    websocket: WebSocket,
    ticket: str = Query(...),
) -> None:
    """Open a notification WebSocket using a single-use ticket.

    Obtain a ticket first:
        POST /api/v1/auth/ws-ticket   (Bearer <jwt>)
        → {"data": {"ticket": "...", "expires_in": 60}}

    Then connect:
        WS /api/v1/ws/notifications?ticket=<...>

    The connection is rejected with close-code 4001 if the ticket is unknown,
    already consumed, or expired.
    """
    user_id = ticket_store.consume(ticket)
    if user_id is None:
        await websocket.close(code=4001, reason="Invalid, expired, or already-used ticket")
        return

    await ws_manager.connect(user_id, websocket)
    try:
        # Keep connection alive; listen for pings / client messages
        while True:
            # We don't expect client messages, but we need to read to detect disconnect
            data = await websocket.receive_text()
            # Handle ping/pong keepalive
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        pass
    finally:
        await ws_manager.disconnect(user_id, websocket)
