"""ConnectomeClient — Python port of @connectome/web-sdk's ConnectomeWebClient.

Same protocol, same surface, same semantics. Sync action methods are
fire-and-forget (scheduled onto the running event loop, just like the
JS SDK's WebSocket.send). Event listeners may be sync `def` or async
`async def`; async listeners are scheduled as tasks.
"""

from __future__ import annotations

import asyncio
import inspect
import json
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Set, Union

import websockets

from .protocol import (
    AgentInfo,
    EVENT_NAMES,
)

DEFAULT_CONNECTOME_WS = "ws://localhost:8085"


Listener = Callable[[Dict[str, Any]], Union[None, "asyncio.Future"]]


class ConnectomeClient:
    """Lightweight WebSocket client for the connectome web-axon.

    Mirrors @connectome/web-sdk's ConnectomeWebClient. Construct with
    `(url, user_id, user_name, client_app=...)`, register listeners via
    `on(event, listener)`, call actions like `join_stream(sid)`.

    Args:
        url:                  WebSocket URL of the web-axon
        user_id:              unique user identifier
        user_name:            display name
        client_app:           namespacing tag (matches JS `clientApp`)
        reconnect:            auto-reconnect on disconnect (default True)
        reconnect_interval:   base reconnect interval, seconds (default 2.0)
        max_reconnect_attempts: -1 for infinite, default -1
        max_size:             WS frame size limit (default 16 MB; raise if
                              your connectome backend sends bigger payloads)
    """

    def __init__(
        self,
        url: str,
        user_id: str,
        user_name: str,
        client_app: str = "web",
        reconnect: bool = True,
        reconnect_interval: float = 2.0,
        max_reconnect_attempts: int = -1,
        max_size: int = 16 * 1024 * 1024,
    ):
        self.url = url
        self.user_id = user_id
        self.user_name = user_name
        self.client_app = client_app
        self.reconnect = reconnect
        self.reconnect_interval = reconnect_interval
        self.max_reconnect_attempts = max_reconnect_attempts
        self.max_size = max_size

        self._ws: Optional["websockets.WebSocketClientProtocol"] = None
        self._session_id: Optional[str] = None
        self._agents: List[AgentInfo] = []
        self._listeners: Dict[str, Set[Listener]] = defaultdict(set)
        self._reconnect_attempt = 0
        self._intentional_close = False
        self._run_task: Optional[asyncio.Task] = None

    # ─── Connection ──────────────────────────────────────────────────

    async def connect(self) -> None:
        """Start (or restart) the background connection task.

        Returns immediately once the task is spawned; use the `connected`
        event listener to know when the WS is open and welcome received.
        """
        if self._run_task and not self._run_task.done():
            return
        self._intentional_close = False
        self._run_task = asyncio.create_task(self._run())

    async def disconnect(self) -> None:
        """Close the WS and stop reconnect attempts."""
        self._intentional_close = True
        if self._ws is not None:
            try:
                await self._ws.close()
            except Exception:
                pass
            self._ws = None
        if self._run_task and not self._run_task.done():
            self._run_task.cancel()
            try:
                await self._run_task
            except (asyncio.CancelledError, Exception):
                pass
            self._run_task = None

    def is_connected(self) -> bool:
        ws = self._ws
        if ws is None:
            return False
        # `websockets` lib v12+ exposes `.state`; older has `.closed`.
        state = getattr(ws, "state", None)
        if state is not None:
            # State.OPEN == 1 in websockets.protocol.State
            return getattr(state, "name", "") == "OPEN" or int(state) == 1
        return not getattr(ws, "closed", True)

    @property
    def session_id(self) -> Optional[str]:
        return self._session_id

    @property
    def agents(self) -> List[AgentInfo]:
        return list(self._agents)

    # ─── Actions (mirror of JS SDK methods, fire-and-forget) ─────────

    def create_stream(self, name: Optional[str] = None) -> None:
        self._send_async({"type": "create_stream", "name": name})

    def join_stream(self, stream_id: str) -> None:
        self._send_async({"type": "join", "streamId": stream_id})

    def leave_stream(self, stream_id: str) -> None:
        self._send_async({"type": "leave", "streamId": stream_id})

    def send_message(
        self,
        stream_id: str,
        content: str,
        mentions: Optional[List[str]] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "message",
            "streamId": stream_id,
            "content": content,
        }
        if mentions is not None:
            payload["mentions"] = mentions
        self._send_async(payload)

    def send_typing(self, stream_id: str) -> None:
        self._send_async({"type": "typing", "streamId": stream_id})

    def get_history(self, stream_id: str, limit: Optional[int] = None) -> None:
        payload: Dict[str, Any] = {"type": "get_history", "streamId": stream_id}
        if limit is not None:
            payload["limit"] = limit
        self._send_async(payload)

    def list_streams(self) -> None:
        self._send_async({"type": "list_streams"})

    def set_ambient(
        self,
        stream_id: str,
        content: str,
        target_agent_id: Optional[str] = None,
    ) -> None:
        payload: Dict[str, Any] = {
            "type": "set_ambient",
            "streamId": stream_id,
            "content": content,
        }
        if target_agent_id is not None:
            payload["targetAgentId"] = target_agent_id
        self._send_async(payload)

    # ─── Events ──────────────────────────────────────────────────────

    def on(self, event: str, listener: Listener) -> Callable[[], None]:
        """Register a listener for `event`. Returns an unsubscribe callable.

        `listener` may be sync `def` or async `async def`. Async
        listeners are scheduled as tasks on the running loop.
        """
        if event not in EVENT_NAMES:
            # Allow custom events; just warn
            print(f"[connectome] warning: unknown event {event!r}")
        self._listeners[event].add(listener)
        def unsubscribe():
            self._listeners[event].discard(listener)
        return unsubscribe

    def off(self, event: str, listener: Listener) -> None:
        self._listeners[event].discard(listener)

    # ─── Internals ────────────────────────────────────────────────────

    def _send_async(self, payload: Dict[str, Any]) -> None:
        """Schedule a send; matches JS SDK's fire-and-forget semantics.

        Requires a running asyncio loop. Caller doesn't await — failures
        (no ws, send error) are swallowed silently; check `is_connected()`
        before calling if you need confirmation.
        """
        ws = self._ws
        if ws is None:
            return
        try:
            loop = asyncio.get_running_loop()
        except RuntimeError:
            print("[connectome] _send_async called without running loop")
            return
        loop.create_task(self._send(payload))

    async def _send(self, payload: Dict[str, Any]) -> None:
        ws = self._ws
        if ws is None:
            return
        try:
            await ws.send(json.dumps(payload))
        except Exception:
            pass

    def _emit(self, event: str, data: Any) -> None:
        # Iterate over a snapshot — listeners may unsubscribe themselves.
        for fn in list(self._listeners.get(event, ())):
            try:
                result = fn(data)
                if inspect.iscoroutine(result):
                    asyncio.create_task(result)
            except Exception as e:
                print(f"[connectome] listener error on {event!r}: {e!r}")

    def _handle_message(self, msg: Dict[str, Any]) -> None:
        t = msg.get("type")
        if t == "welcome":
            self._session_id = msg.get("sessionId")
            self._agents = msg.get("agents", []) or []
        elif t == "agents":
            self._agents = msg.get("agents", []) or []
        # Forward by type (matches JS handleMessage's switch).
        if t in {
            "welcome", "agents", "stream_created", "stream_joined",
            "speech", "user_message", "typing", "typing_stop",
            "error", "message_ack", "history", "stream_list",
        }:
            self._emit(t, msg)

    async def _run(self) -> None:
        """Background connection loop with reconnect/backoff."""
        while not self._intentional_close:
            try:
                async with websockets.connect(
                    self.url, max_size=self.max_size,
                ) as ws:
                    self._ws = ws
                    self._reconnect_attempt = 0
                    await ws.send(json.dumps({
                        "type": "connect",
                        "userId": self.user_id,
                        "userName": self.user_name,
                        "clientApp": self.client_app,
                    }))
                    self._emit("connected", None)

                    async for raw in ws:
                        try:
                            data = (
                                raw if isinstance(raw, str)
                                else raw.decode("utf-8")
                            )
                            msg = json.loads(data)
                        except Exception:
                            continue
                        self._handle_message(msg)

            except asyncio.CancelledError:
                return
            except Exception as e:
                self._emit("disconnected", {"code": 0, "reason": str(e)})
            else:
                self._emit("disconnected", {"code": 1000, "reason": "closed"})
            finally:
                self._ws = None

            if self._intentional_close or not self.reconnect:
                return
            if (
                self.max_reconnect_attempts >= 0
                and self._reconnect_attempt >= self.max_reconnect_attempts
            ):
                return
            self._reconnect_attempt += 1
            delay = min(
                self.reconnect_interval * (1.5 ** (self._reconnect_attempt - 1)),
                30.0,
            )
            self._emit("reconnecting", {"attempt": self._reconnect_attempt})
            try:
                await asyncio.sleep(delay)
            except asyncio.CancelledError:
                return
